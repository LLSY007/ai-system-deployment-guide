"""Zero-dependency OpenAI-compatible REST adapter (OpenAI / DeepSeek / MiniMax / Qwen / Ollama)."""

from __future__ import annotations

import json
import os
import time
import urllib.request
from urllib.parse import urlsplit
from typing import Optional

from .base import LLMProvider, LLMResponse, NonRetryableProviderError, ReasoningPhase


class OpenAICompatibleProvider(LLMProvider):
    def __init__(
        self,
        model_name: str = "gpt-4o",
        model_family: str = "openai",
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        timeout_sec: float = 60.0,
        max_retries: int = 2,
    ) -> None:
        super().__init__(model_name=model_name, model_family=model_family, max_retries=max_retries)
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
        self.api_key = api_key if api_key is not None else os.getenv("OPENAI_API_KEY", "")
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
        endpoint = urlsplit(self.base_url)
        local = endpoint.hostname in ("localhost", "127.0.0.1", "::1")
        if not endpoint.hostname or endpoint.scheme not in ("http", "https") or endpoint.username or endpoint.password:
            raise NonRetryableProviderError("Invalid provider base URL.")
        if endpoint.scheme != "https" and not local:
            raise NonRetryableProviderError("Remote provider endpoints require HTTPS.")
        if not self.api_key and not local:
            raise NonRetryableProviderError("Missing API key: set `api_key` or `OPENAI_API_KEY`.")

        payload = {
            "model": self.model_name,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        if require_json and phase == ReasoningPhase.TERMINAL_SERIALIZATION:
            payload["response_format"] = {"type": "json_object"}

        req = urllib.request.Request(
            url=f"{self.base_url}/chat/completions",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                **({"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}),
            },
            method="POST",
        )
        t0 = time.perf_counter()
        with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        choices = body.get("choices") or []
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            raise NonRetryableProviderError("OpenAI-compatible endpoint returned no usable choices.")
        first = choices[0]
        if first.get("finish_reason") not in (None, "stop"):
            raise NonRetryableProviderError("OpenAI-compatible endpoint did not return a complete text response.")
        message = first.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise NonRetryableProviderError("OpenAI-compatible endpoint returned no deliverable text.")

        usage = body.get("usage") or {}
        return LLMResponse(
            content=content,
            model_name=self.model_name,
            model_family=self.model_family,
            latency_ms=latency_ms,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
            raw=body,
        )
