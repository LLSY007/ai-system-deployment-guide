"""Crash-safe atomic persistence & cross-process mutex for SSOT & Host Session State."""

from __future__ import annotations

import contextlib
import hashlib
import threading
import json
import os
import re
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

try:
    import fcntl
except ImportError:
    fcntl = None  # type: ignore[assignment]

from ..core.models import ChangeProposal, ConflictDiff, ModeAStep, VersionedSSOT


VALID_PROJECT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$")


def validate_project_id(project_id: str) -> str:
    if not isinstance(project_id, str) or not project_id.strip():
        raise ValueError("`project_id` cannot be empty or whitespace.")
    if ".." in project_id or "/" in project_id or "\\" in project_id:
        raise ValueError(f"Invalid `project_id` {project_id!r}: path separators and `..` are forbidden.")
    if not VALID_PROJECT_ID_RE.fullmatch(project_id):
        raise ValueError(
            f"Invalid `project_id` {project_id!r}: must match ^[A-Za-z0-9][A-Za-z0-9_.-]{{0,63}}$."
        )
    return project_id


@dataclass
class HostSessionState:
    project_id: str
    mode_a_step: str = ModeAStep.INIT.value
    sandbox_turn_count: int = 0
    blind_reinspection_rounds: int = 0
    blind_routine_batches: int = 0
    staged_implicit_concerns: List[str] = field(default_factory=list)
    draft_package: Optional[Dict[str, Any]] = None
    conflict_seq: int = 0
    escalation_lock_active: bool = False
    pending_conflicts: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # Authority of one approved snapshot + at most one active candidate.
    candidate_id: str = ""
    draft_base_id: str = ""
    draft_kind: str = ""
    candidate_ssot: Optional[Dict[str, Any]] = None
    clean_receipt: str = ""
    blind_pass_for: str = ""
    pending_gaps: List[Dict[str, Any]] = field(default_factory=list)
    reviewer: str = ""
    resolution_log: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HostSessionState":
        return cls(
            project_id=data["project_id"],
            mode_a_step=data.get("mode_a_step", ModeAStep.INIT.value),
            sandbox_turn_count=int(data.get("sandbox_turn_count", 0)),
            blind_reinspection_rounds=int(data.get("blind_reinspection_rounds", 0)),
            blind_routine_batches=int(data.get("blind_routine_batches", 0)),
            staged_implicit_concerns=list(data.get("staged_implicit_concerns", [])),
            draft_package=data.get("draft_package"),
            conflict_seq=int(data.get("conflict_seq", 0)),
            escalation_lock_active=bool(data.get("escalation_lock_active", False)),
            pending_conflicts=dict(data.get("pending_conflicts", {})),
            candidate_id=data.get("candidate_id", ""),
            draft_base_id=data.get("draft_base_id", ""),
            draft_kind=data.get("draft_kind", ""),
            candidate_ssot=data.get("candidate_ssot"),
            clean_receipt=data.get("clean_receipt", ""),
            blind_pass_for=data.get("blind_pass_for", ""),
            pending_gaps=list(data.get("pending_gaps", [])),
            reviewer=data.get("reviewer", ""),
            resolution_log=list(data.get("resolution_log", [])),
        )


def identity(payload: Any) -> str:
    """Stable content identifier for report binding, not authentication."""
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True,
                                    separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def ssot_id(ssot: Optional[VersionedSSOT]) -> str:
    return identity(ssot.to_dict()) if ssot is not None else ""


def release_blocker(state: HostSessionState, ssot: Optional[VersionedSSOT]) -> Optional[str]:
    if ssot is None:
        return "NO_SSOT"
    if state.pending_conflicts or state.escalation_lock_active:
        return "FROZEN_OR_ESCALATED"
    if state.candidate_id or state.clean_receipt or state.pending_gaps or state.draft_package:
        return "PENDING_CANDIDATE"
    if state.mode_a_step != ModeAStep.BLIND_TESTED_AND_DISPATCHED.value:
        return "BLIND_REVIEW_REQUIRED"
    if state.blind_pass_for != ssot_id(ssot):
        return "BLIND_REVIEW_REQUIRED"
    return None


class ProjectStore:
    """Single atomic authority; historical JSON exports are derivative.
    A pre-RC2 workspace must be explicitly migrated/reviewed elsewhere.
    All stateful access runs under the same per-project process lock.
    """
    def __init__(self, workspace_dir: Path) -> None:
        self.workspace_dir = workspace_dir
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self._held = threading.local()

    def project_dir(self, project_id: str) -> Path:
        pid = validate_project_id(project_id)
        d = self.workspace_dir / pid
        d.mkdir(parents=True, exist_ok=True)
        return d

    def audit_log_path(self, project_id: str) -> Path:
        return self.project_dir(project_id) / "audit_trace.jsonl"

    @contextlib.contextmanager
    def project_lock(self, project_id: str) -> Iterator[None]:
        pid = validate_project_id(project_id)
        active = getattr(self._held, "projects", set())
        if pid in active:
            yield
            return
        # No silent no-op concurrency fallback.
        if fcntl is None:
            raise RuntimeError("persistent workspace requires POSIX file locking")
        self._held.projects = active
        pdir = self.project_dir(pid)
        with (pdir / ".project.lock").open("a+", encoding="utf-8") as lock_fh:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
            active.add(pid)
            try:
                if (pdir / "project_commit.json").exists():
                    # Read and validate the authority outside the cache error boundary.
                    self._try_export(pid, pdir, self._read(pid))
                else:
                    self._note_cache(pid, "NOT_CREATED")
                yield
            finally:
                active.remove(pid)
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _atomic_write(target: Path, text: str) -> None:
        fd, tmp_name = tempfile.mkstemp(dir=target.parent, prefix=".tmp_", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text); fh.flush(); os.fsync(fh.fileno())
            os.replace(tmp_name, target)
            dir_fd = os.open(target.parent, os.O_RDONLY)
            try:
                os.fsync(dir_fd)
            finally:
                os.close(dir_fd)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)

    @staticmethod
    def _dump(data: Any) -> str:
        return json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)

    def _read(self, project_id: str) -> Dict[str, Any]:
        pdir = self.project_dir(project_id)
        path = pdir / "project_commit.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["session"]["project_id"] != project_id:
                raise ValueError("project commit identity mismatch")
            return data
        if (pdir / "session_state.json").exists() or list(pdir.glob("project_spec_*.json")):
            raise ValueError("legacy workspace is not an RC2 approved baseline; use a new workspace for re-approval")
        return {"session": HostSessionState(project_id).to_dict(), "approved": None, "history": {}}

    def _export(self, pdir: Path, data: Dict[str, Any]) -> None:
        # Cache only. Recover a crash between authority and export writes.
        def same(path: Path, value: Any) -> bool:
            try:
                return json.loads(path.read_text(encoding="utf-8")) == value
            except (OSError, ValueError):
                return False
        for ver, record in data["history"].items():
            path = pdir / f"project_spec_{ver}.json"
            if not same(path, record):
                self._atomic_write(path, self._dump(record))
        if data["approved"] is not None:
            path = pdir / "project_spec_latest.json"
            if not same(path, data["approved"]):
                self._atomic_write(path, self._dump(data["approved"]))
        path = pdir / "session_state.json"
        if not same(path, data["session"]):
            self._atomic_write(path, self._dump(data["session"]))

    def _note_cache(self, project_id: str, status: str, error: Optional[str] = None) -> None:
        receipts = getattr(self._held, "cache_receipts", {})
        receipts[project_id] = {"cache_status": status, "cache_error": error}
        self._held.cache_receipts = receipts

    def _try_export(self, project_id: str, pdir: Path, data: Dict[str, Any]) -> bool:
        # Once the authoritative commit succeeds, an OS error in the derived
        # cache must not turn that committed operation into a reported failure.
        # The next top-level store operation retries this repair under the lock.
        try:
            self._export(pdir, data)
        except OSError as exc:
            self._note_cache(project_id, "REPAIR_PENDING", type(exc).__name__)
            return False
        self._note_cache(project_id, "SYNCED")
        return True

    def cache_receipt(self, project_id: str) -> Dict[str, Any]:
        """Receipt for the last cache synchronization attempt in this thread.

        Valid for the current transaction; use a top-level load/status to retry.
        The JSON mirrors are never authoritative even when marked SYNCED.
        """
        pid = validate_project_id(project_id)
        receipt = dict(getattr(self._held, "cache_receipts", {}).get(
            pid, {"cache_status": "NOT_CHECKED", "cache_error": None}))
        authority = self.project_dir(pid) / "project_commit.json"
        receipt["authoritative_commit_path"] = str(authority) if authority.exists() else None
        return receipt

    def commit(self, state: HostSessionState, ssot: Optional[VersionedSSOT] = None) -> Optional[Path]:
        with self.project_lock(state.project_id):
            data = self._read(state.project_id)
            snap = None
            if ssot is not None:
                if ssot.project_id != state.project_id or not re.fullmatch(r"v[0-9]+(?:\.[0-9]+)+", ssot.version):
                    raise ValueError("invalid snapshot identity")
                record = ssot.to_dict()
                existing = data["history"].get(ssot.version)
                if existing is not None and existing != record:
                    raise ValueError("approved snapshot version is immutable")
                if data["approved"] and tuple(map(int, ssot.version[1:].split("."))) < tuple(map(int, data["approved"]["version"][1:].split("."))):
                    raise ValueError("cannot roll approved project version backwards")
                data["history"][ssot.version] = record
                data["approved"] = record
                snap = self.project_dir(state.project_id) / f"project_spec_{ssot.version}.json"
            data["session"] = state.to_dict()
            pdir = self.project_dir(state.project_id)
            self._atomic_write(pdir / "project_commit.json", self._dump(data))
            return snap if self._try_export(state.project_id, pdir, data) else None

    def save_ssot(self, ssot: VersionedSSOT) -> Optional[Path]:
        with self.project_lock(ssot.project_id):
            state = self.load_session(ssot.project_id)
            return self.commit(state, ssot)

    def has_ssot(self, project_id: str) -> bool:
        with self.project_lock(project_id):
            return self._read(project_id)["approved"] is not None

    def load_latest(self, project_id: str) -> VersionedSSOT:
        with self.project_lock(project_id):
            data = self._read(project_id)["approved"]
            if data is None:
                raise ValueError("no approved SSOT")
            return VersionedSSOT.from_dict(data)

    def load_version(self, project_id: str, version: str) -> VersionedSSOT:
        with self.project_lock(project_id):
            return VersionedSSOT.from_dict(self._read(project_id)["history"][version])

    def list_versions(self, project_id: str) -> List[str]:
        with self.project_lock(project_id):
            return sorted(self._read(project_id)["history"], key=lambda ver: tuple(map(int, ver[1:].split("."))))

    def load_session(self, project_id: str) -> HostSessionState:
        with self.project_lock(project_id):
            return HostSessionState.from_dict(self._read(project_id)["session"])

    def save_session(self, state: HostSessionState) -> Optional[Path]:
        self.commit(state)
        if self.cache_receipt(state.project_id)["cache_status"] != "SYNCED":
            return None
        return self.project_dir(state.project_id) / "session_state.json"

    @staticmethod
    def serialize_pending_conflicts(pending: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        out: Dict[str, Dict[str, Any]] = {}
        for cid, (prop, diff) in pending.items():
            out[cid] = {"proposal": asdict(prop), "diff": asdict(diff)}
        return out

    @staticmethod
    def deserialize_pending_conflicts(raw: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for cid, entry in raw.items():
            out[cid] = (ChangeProposal.from_dict(entry["proposal"]), ConflictDiff(**entry["diff"]))
        return out

def stage_candidate(state: HostSessionState, ssot: VersionedSSOT, kind: str, base: Optional[VersionedSSOT]) -> str:
    state.draft_base_id = ssot_id(base)
    state.draft_kind = kind
    state.candidate_ssot = ssot.to_dict()
    state.candidate_id = identity({"kind": kind, "base_id": state.draft_base_id,
                                  "candidate": state.candidate_ssot, "clean_receipt": state.clean_receipt})
    return state.candidate_id


def clear_candidate(state: HostSessionState) -> None:
    state.candidate_id = ""
    state.draft_base_id = ""
    state.draft_kind = ""
    state.candidate_ssot = None
    state.clean_receipt = ""
    state.draft_package = None
    state.pending_gaps = []
    state.blind_reinspection_rounds = 0
    state.blind_routine_batches = 0
    state.staged_implicit_concerns = []


def evaluate_review(state: HostSessionState, gaps: List[Any], *, reviewer: str,
                    resolved_gap_ids: Optional[List[str]] = None, approver: str = "",
                    resolution_note: str = "", reinspection: bool = False,
                    routine_next_batch: bool = False) -> Any:
    from ..core.models import parse_blind_gaps, GapSeverity
    from ..core.guardrails import BlindTestOrchestrator, HardGateBlockedError

    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("reviewer declaration required")
    prior = {g["gap_id"]: g for g in state.pending_gaps}
    resolved = resolved_gap_ids if resolved_gap_ids is not None else []
    if not isinstance(resolved, list) or not all(isinstance(g, str) for g in resolved):
        raise ValueError("resolved_gap_ids must be a list of IDs")
    if (resolved or reinspection) and (
        not isinstance(approver, str) or not approver.strip()
        or not isinstance(resolution_note, str) or not resolution_note.strip()
    ):
        raise ValueError("human approver and resolution_note required for reinspection/resolution")
    if reinspection and routine_next_batch:
        raise ValueError("choose reinspection or routine_next_batch, not both")
    if any(g not in prior for g in resolved):
        raise ValueError("unknown resolved gap ID")
    current = {g.gap_id: asdict(g) for g in gaps if g.severity == GapSeverity.P0_BLOCKING}
    if prior and state.blind_reinspection_rounds >= 2:
        raise HardGateBlockedError("reinspection circuit breaker locked; initiate a separate reviewed scope")
    for gid, gap in prior.items():
        if gid not in resolved and gid not in current:
            current[gid] = gap
    all_gaps = parse_blind_gaps({"gaps": list(current.values()) + [
        asdict(g) for g in gaps if g.severity == GapSeverity.P1_ASSUMPTION_OK and g.gap_id not in current
    ]})
    orch = BlindTestOrchestrator()
    orch.reinspection_rounds_used = state.blind_reinspection_rounds
    orch.routine_batches_served = state.blind_routine_batches
    verdict = orch.evaluate(all_gaps, is_reinspection_after_human_answer=reinspection or bool(resolved),
                            is_routine_next_batch=routine_next_batch)
    state.pending_gaps = list(current.values())
    state.blind_reinspection_rounds = orch.reinspection_rounds_used
    state.blind_routine_batches = orch.routine_batches_served
    state.reviewer = reviewer
    if verdict.status == "CIRCUIT_BREAKER_TRIPPED":
        state.escalation_lock_active = True
    if resolved:
        state.resolution_log.append({"candidate_id": state.candidate_id, "approver": approver,
                                     "resolved_gap_ids": resolved, "note": resolution_note})
    return verdict


def merge_assumptions(candidate: VersionedSSOT, table: List[Dict[str, str]]) -> None:
    existing = {r["gap_id"]: r for r in candidate.mutable_details.p1_default_assumptions_table}
    for row in table:
        if row["gap_id"] in existing and existing[row["gap_id"]] != row:
            raise ValueError("review changes an earlier approved assumption; new explicit review scope required")
        existing[row["gap_id"]] = row
    candidate.mutable_details.p1_default_assumptions_table = list(existing.values())
