"""Zero-dependency Google Gemini REST API adapter (Header Auth `x-goog-api-key` + Safety Block Handling)."""

from __future__ import annotations

import json
import os
import time
import urllib.request
from typing import Optional

from .base import LLMProvider, LLMResponse, NonRetryableProviderError, ReasoningPhase


class GeminiRestProvider(LLMProvider):
    def __init__(
        self,
        model_name: str = "gemini-2.5-pro",
        api_key: Optional[str] = None,
        timeout_sec: float = 60.0,
        max_retries: int = 2,
    ) -> None:
        super().__init__(model_name=model_name, model_family="gemini", max_retries=max_retries)
        self.api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self.timeout_sec = timeout_sec

    def _invoke(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        phase: ReasoningPhase,
        temperature: float,
        require_json: bool,
    ) -> LLMResponse:
        if not self.api_key:
            raise NonRetryableProviderError("Missing API key: set `api_key` or `GEMINI_API_KEY`.")

        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent"
        gen_cfg = {"temperature": temperature}
        if require_json and phase == ReasoningPhase.TERMINAL_SERIALIZATION:
            gen_cfg["responseMimeType"] = "application/json"

        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": gen_cfg,
        }
        req = urllib.request.Request(
            url=url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
            method="POST",
        )
        t0 = time.perf_counter()
        with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        candidates = body.get("candidates") or []
        if not isinstance(candidates, list) or not candidates or not isinstance(candidates[0], dict):
            raise NonRetryableProviderError("Gemini returned no usable candidate.")
        first = candidates[0]
        finish = first.get("finishReason")
        if finish not in (None, "STOP"):
            # Only recognized labels are safe diagnostic data.
            label = finish if finish in ("SAFETY", "MAX_TOKENS", "RECITATION", "BLOCKLIST", "PROHIBITED_CONTENT") else "OTHER"
            raise NonRetryableProviderError(f"Gemini did not return a complete text response ({label}).")
        parts = (first.get("content") or {}).get("parts") or []
        if not isinstance(parts, list):
            raise NonRetryableProviderError("Gemini returned malformed content parts.")
        fragments = [
            part["text"] for part in parts
            if isinstance(part, dict) and not part.get("thought") and isinstance(part.get("text"), str)
        ]
        content = "".join(fragments)
        if not content.strip():
            raise NonRetryableProviderError("Gemini returned no deliverable text.")
        usage = body.get("usageMetadata") or {}
        return LLMResponse(
            content=content,
            model_name=self.model_name,
            model_family=self.model_family,
            latency_ms=latency_ms,
            prompt_tokens=int(usage.get("promptTokenCount") or 0),
            completion_tokens=int(usage.get("candidatesTokenCount") or 0),
            raw=body,
        )
