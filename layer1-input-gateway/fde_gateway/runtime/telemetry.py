"""Tamper-evident SHA-256 hash-chained audit logger with cross-process file locking."""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

try:
    import fcntl
except ImportError:
    fcntl = None  # type: ignore[assignment]

from ..core.models import AgentTraceEvent


class TraceLogger:
    def __init__(self, log_path: Optional[Path] = None) -> None:
        self.events: List[AgentTraceEvent] = []
        self.log_path = log_path
        self._last_hash = "GENESIS"
        if self.log_path is not None and self.log_path.exists():
            self._last_hash = self._read_tail_hash(self.log_path)

    @staticmethod
    def _read_tail_hash(log_path: Path) -> str:
        if not log_path.exists():
            return "GENESIS"
        lines = [ln.strip() for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if not lines:
            return "GENESIS"
        return str(json.loads(lines[-1]).get("event_hash", "GENESIS"))

    def record(
        self,
        *,
        agent_name: str,
        step: str,
        status: str,
        latency_ms: float,
        provider_family: str = "deterministic",
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        details: Optional[Dict[str, Any]] = None,
    ) -> AgentTraceEvent:
        ts = datetime.now(timezone.utc).isoformat()
        if self.log_path is not None:
            if fcntl is None:
                raise RuntimeError("persistent audit log requires POSIX file locking")
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            lock_path = self.log_path.parent / ".audit.lock"
            with lock_path.open("a+", encoding="utf-8") as lfh:
                if fcntl is not None:
                    fcntl.flock(lfh.fileno(), fcntl.LOCK_EX)
                try:
                    prev_hash = self._read_tail_hash(self.log_path)
                    event = self._build_event(
                        ts=ts, agent_name=agent_name, step=step, status=status,
                        latency_ms=latency_ms, provider_family=provider_family,
                        prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
                        details=details or {}, prev_hash=prev_hash,
                    )
                    with self.log_path.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")
                        fh.flush()
                        os.fsync(fh.fileno())
                    self._last_hash = event.event_hash
                    self.events.append(event)
                    return event
                finally:
                    if fcntl is not None:
                        fcntl.flock(lfh.fileno(), fcntl.LOCK_UN)

        event = self._build_event(
            ts=ts, agent_name=agent_name, step=step, status=status,
            latency_ms=latency_ms, provider_family=provider_family,
            prompt_tokens=prompt_tokens, completion_tokens=completion_tokens,
            details=details or {}, prev_hash=self._last_hash,
        )
        self._last_hash = event.event_hash
        self.events.append(event)
        return event

    @staticmethod
    def _build_event(
        *, ts: str, agent_name: str, step: str, status: str, latency_ms: float,
        provider_family: str, prompt_tokens: int, completion_tokens: int,
        details: Dict[str, Any], prev_hash: str,
    ) -> AgentTraceEvent:
        payload = {
            "timestamp": ts,
            "agent_name": agent_name,
            "step": step,
            "status": status,
            "latency_ms": round(latency_ms, 3),
            "provider_family": provider_family,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "details": details,
            "prev_hash": prev_hash,
        }
        digest = hashlib.sha256(
            json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
        ).hexdigest()
        return AgentTraceEvent(**payload, event_hash=digest)

    def verify_integrity(self) -> bool:
        if self.events:
            expected = self.events[0].prev_hash
            for event in self.events:
                # Concurrent sessions need not be contiguous; independently validate each event.
                payload = asdict(event)
                stored = payload.pop("event_hash")
                if hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest() != stored:
                    return False
        if self.log_path is not None:
            return self.verify_jsonl_file(self.log_path)[0]
        return self._verify_event_dicts([asdict(e) for e in self.events])[0]

    @staticmethod
    def _verify_event_dicts(records: List[Dict[str, Any]]) -> Tuple[bool, int, Optional[str]]:
        expected_prev = "GENESIS"
        for idx, rec in enumerate(records):
            d = dict(rec)
            if d.get("prev_hash") != expected_prev:
                return (False, idx, f"Broken prev_hash link at event index {idx}")
            stored_hash = d.pop("event_hash", None)
            computed = hashlib.sha256(
                json.dumps(d, ensure_ascii=False, sort_keys=True).encode("utf-8")
            ).hexdigest()
            if computed != stored_hash:
                return (False, idx, f"Hash mismatch (tampered payload) at event index {idx}")
            expected_prev = str(stored_hash)
        return (True, len(records), None)

    @classmethod
    def verify_jsonl_file(cls, log_path: Path) -> Tuple[bool, int, Optional[str]]:
        if not log_path.exists():
            return (True, 0, None)
        try:
            records = [json.loads(ln) for ln in log_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
            if not all(isinstance(r, dict) for r in records):
                return False, 0, "non-object audit record"
            return cls._verify_event_dicts(records)
        except (OSError, ValueError, TypeError):
            return False, 0, "malformed audit log"

    def summary(self) -> Dict[str, Any]:
        return {
            "total_events": len(self.events),
            "total_latency_ms": round(sum(e.latency_ms for e in self.events), 3),
            "total_prompt_tokens": sum(e.prompt_tokens for e in self.events),
            "total_completion_tokens": sum(e.completion_tokens for e in self.events),
            "hash_chain_valid": self.verify_integrity(),
        }
