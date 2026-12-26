"""Abstract LLMProvider enforcing A4 2-step decoupling, transient-only retries, secret redaction & robust JSON extraction."""

from __future__ import annotations

import json
import re
import time
import urllib.error
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class ReasoningPhase(str, Enum):
    FREE_REASONING = "FREE_REASONING"
    TERMINAL_SERIALIZATION = "TERMINAL_SERIALIZATION"


class NonRetryableProviderError(RuntimeError):
    """Raised on 4xx client/auth errors, safety blocks, or malformed schema responses (no retries)."""


TRANSIENT_HTTP_CODES = {408, 429, 500, 502, 503, 504}
# Defense in depth for known labels; provider exceptions below never include raw
# URLs, bodies, headers, HTTP reasons, or transport exception text.
SECRET_REDACT_RE = re.compile(
    r"""(?i)(\b(?:authorization\s*[:=]\s*)?bearer\s+|\b(?:x-goog-api-key|api[-_]key|key)\s*[:=]\s*["']?)([^\s,;\&"'<>]+)"""
)
TOKEN_RE = re.compile(r"\b(?:AIza[0-9A-Za-z_-]{10,}|sk-[0-9A-Za-z_-]{8,})")


def redact_secrets(text: str, *known_secrets: str) -> str:
    for secret in known_secrets:
        if secret:
            text = text.replace(secret, "[REDACTED]")
    text = SECRET_REDACT_RE.sub(lambda m: m.group(1) + "[REDACTED]", text)
    return TOKEN_RE.sub("[REDACTED]", text)


@dataclass
class LLMResponse:
    content: str
    model_name: str
    model_family: str
    latency_ms: float
    prompt_tokens: int = 0
    completion_tokens: int = 0
    raw: Dict[str, Any] = field(default_factory=dict)


def _scan_balanced_json_objects(text: str) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    n = len(text)
    i = 0
    while i < n:
        if text[i] != "{":
            i += 1
            continue
        depth = 0
        in_str = False
        esc = False
        j = i
        while j < n:
            ch = text[j]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        candidate = text[i : j + 1]
                        try:
                            obj = json.loads(candidate)
                            if isinstance(obj, dict):
                                found.append(obj)
                                i = j
                        except json.JSONDecodeError:
                            pass
                        break
            j += 1
        i += 1
    return found


def extract_json_payload(text: str) -> Dict[str, Any]:
    cleaned = text.strip()
    fences = re.findall(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    for block in reversed(fences):
        blk = block.strip()
        try:
            obj = json.loads(blk)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            objs = _scan_balanced_json_objects(blk)
            if objs:
                return objs[-1]

    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass

    objs = _scan_balanced_json_objects(cleaned)
    if objs:
        return objs[-1]
    raise json.JSONDecodeError("No valid JSON object found in model output.", cleaned, 0)


class LLMProvider(ABC):
    def __init__(self, model_name: str, model_family: str, max_retries: int = 2) -> None:
        self.model_name = model_name
        self.model_family = model_family
        if type(max_retries) is not int or max_retries < 0:
            raise ValueError("max_retries must be a nonnegative integer.")
        self.max_retries = max_retries

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        phase: ReasoningPhase,
        temperature: float = 0.2,
        require_json: bool = False,
        zero_context_isolated: bool = False,
    ) -> LLMResponse:
        if phase == ReasoningPhase.FREE_REASONING and require_json:
            raise ValueError(
                "A4 违例拦截：FREE_REASONING 推理步严禁施加刚性 JSON Schema 约束！请将结构化封装推迟到 TERMINAL_SERIALIZATION 步。"
            )
        if zero_context_isolated and temperature > 0.2:
            raise ValueError(
                f"契约 3 违例拦截：零前情隔离盲测要求 temperature <= 0.2，当前收到 {temperature}。"
            )

        last_failure = "unknown"
        for attempt in range(self.max_retries + 1):
            t0 = time.perf_counter()
            try:
                resp = self._invoke(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    phase=phase,
                    temperature=temperature,
                    require_json=require_json,
                )
                if resp.latency_ms <= 0:
                    resp.latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)
                return resp
            except NonRetryableProviderError as exc:
                # Adapter messages are intentionally controlled. Do not propagate
                # original exception chains or unredacted configured credentials.
                secret = getattr(self, "api_key", "") or ""
                raise NonRetryableProviderError(redact_secrets(str(exc), secret)) from None
            except urllib.error.HTTPError as exc:
                # HTTP reason/body/URL/header values may contain credentials or
                # private input. Diagnostics use numeric status only.
                last_failure = f"HTTP {exc.code}"
                if exc.code not in TRANSIENT_HTTP_CODES:
                    raise NonRetryableProviderError(
                        f"Provider rejected the request ({last_failure})."
                    ) from None
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                last_failure = "transport error"
            except Exception:
                # A malformed response or adapter programming error is not
                # evidence of a transient failure and must not burn API quota.
                raise NonRetryableProviderError(
                    "Provider returned an invalid response or the adapter failed."
                ) from None

            if attempt < self.max_retries:
                time.sleep(0.25 * (2**attempt))

        raise RuntimeError(f"Provider failed after retries ({last_failure}).") from None

    @abstractmethod
    def _invoke(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        phase: ReasoningPhase,
        temperature: float,
        require_json: bool,
    ) -> LLMResponse:
        raise NotImplementedError
