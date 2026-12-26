"""Ordinary offline release checks. No real network calls or credentials."""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from fde_gateway.providers.base import NonRetryableProviderError, ReasoningPhase, redact_secrets
from fde_gateway.providers.gemini_rest import GeminiRestProvider
from fde_gateway.providers.openai_compat import OpenAICompatibleProvider


ROOT = Path(__file__).resolve().parent.parent


def invoke(provider):
    return provider.complete("test system", "test request", phase=ReasoningPhase.FREE_REASONING)


def response(data):
    return io.BytesIO(json.dumps(data).encode("utf-8"))


class TestReleaseCandidate(unittest.TestCase):
    def test_provider_safe_diagnostics(self):
        marker = "fixture-only-credential"
        provider = OpenAICompatibleProvider(api_key=marker, max_retries=2)
        self.assertNotIn(marker, redact_secrets("Authorization: Bearer " + marker))
        self.assertNotIn(marker, redact_secrets("diagnostic " + marker, marker))
        with patch("urllib.request.urlopen", side_effect=HTTPError(
            "https://example.invalid", 401, "diagnostic " + marker, None, None
        )) as network:
            with self.assertRaises(NonRetryableProviderError) as err:
                invoke(provider)
        self.assertEqual(network.call_count, 1)
        self.assertNotIn(marker, str(err.exception))
        self.assertIn("401", str(err.exception))

    def test_transport_timeout_retries_without_remote_diagnostics(self):
        marker = "fixture-only-credential"
        provider = GeminiRestProvider(api_key=marker, max_retries=1)
        with patch("time.sleep"), patch("urllib.request.urlopen", side_effect=URLError(marker)) as network:
            with self.assertRaises(RuntimeError) as err:
                invoke(provider)
        self.assertEqual(network.call_count, 2)
        self.assertNotIn(marker, str(err.exception))

    def test_gemini_combines_visible_text_parts(self):
        provider = GeminiRestProvider(api_key="fixture-only")
        body = {"candidates": [{"finishReason": "STOP", "content": {"parts": [
            {"text": "internal", "thought": True},
            {"text": "First "}, {"text": "second."}
        ]}}], "usageMetadata": {"promptTokenCount": 5, "candidatesTokenCount": 2}}
        with patch("urllib.request.urlopen", return_value=response(body)) as network:
            result = invoke(provider)
        self.assertEqual(network.call_count, 1)
        self.assertEqual(result.content, "First second.")
        self.assertEqual(result.prompt_tokens, 5)

    def test_incomplete_response_does_not_retry(self):
        provider = GeminiRestProvider(api_key="fixture-only", max_retries=2)
        body = {"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": [{"text": "Incomplete"}]}}]}
        with patch("urllib.request.urlopen", return_value=response(body)) as network:
            with self.assertRaises(NonRetryableProviderError):
                invoke(provider)
        self.assertEqual(network.call_count, 1)

    def test_openai_compatible_normal_reply(self):
        provider = OpenAICompatibleProvider(api_key="fixture-only")
        body = {"choices": [{"message": {"content": "Complete."}, "finish_reason": "stop"}], "usage": None}
        with patch("urllib.request.urlopen", return_value=response(body)):
            self.assertEqual(invoke(provider).content, "Complete.")

    def test_host_install_is_idempotent_and_preserves_edited_file(self):
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "my-host-kit"
            cmd = [sys.executable, "-m", "fde_gateway", "init-host", "--target", str(target)]
            def invoke_cli():
                return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
            first = invoke_cli()
            self.assertEqual(first.returncode, 0, first.stderr)
            self.assertEqual(len(json.loads(first.stdout)["files_installed"]), 7)
            second = invoke_cli()
            self.assertEqual(second.returncode, 0)
            self.assertEqual(len(json.loads(second.stdout)["files_unchanged"]), 7)
            note = target / "SKILL.md"
            old_text = "My local customization\n"
            note.write_text(old_text, encoding="utf-8")
            third = invoke_cli()
            self.assertNotEqual(third.returncode, 0)
            self.assertFalse(json.loads(third.stdout)["ok"])
            self.assertEqual(note.read_text(encoding="utf-8"), old_text)


if __name__ == "__main__":
    unittest.main()
