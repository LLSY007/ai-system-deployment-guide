"""Agent 5: Anti-Bias Output Gatekeeper Agent (Contract 2 — 4 Binary Redlines)."""

from __future__ import annotations

import re
import json
from dataclasses import dataclass
from typing import Dict, Optional

from ..core.guardrails import enforce_contract_2_output_gate
from ..core.models import OutputRedlineCheck, VersionedSSOT
from ..providers.base import LLMProvider, ReasoningPhase, extract_json_payload
from ..runtime.telemetry import TraceLogger


GATEKEEPER_REASONING_PROMPT = (
    "ROLE: OUTPUT GATEKEEPER AGENT (Contract 2 — Anti-Bias Binary Evaluator).\n"
    "Ignore surface formatting, length, and assertive tone. Audit deliverable strictly against 4 binary redlines:\n"
    "1. Complete closure of all sub-tasks/constraints\n"
    "2. Transparent evidence and front-loaded conclusion\n"
    "3. Honest boundaries separating fact, inference, and unknowns\n"
    "4. Directly actionable with low rework."
)

GATEKEEPER_SERIALIZE_PROMPT = (
    "ROLE: OUTPUT GATEKEEPER AGENT (A4 Step 2 — Serialization).\n"
    "Output JSON with boolean keys: redline_1_complete_closure, redline_2_transparent_evidence, "
    "redline_3_honest_boundaries, redline_4_actionable_low_rework, and dict key notes."
)


def normalize_surface_markdown(text: str) -> str:
    """Anti-bias preprocessing (A6): strip decorative Markdown bold/headings on prose to curb Markdown bias."""
    out = re.sub(r"(?m)^#{1,6}\s+", "", text)
    out = re.sub(r"\*\*(.*?)\*\*", r"\1", out)
    return out.strip()


@dataclass
class DeliverableGateReport:
    release_approved: bool
    redline_check: OutputRedlineCheck
    failed_redlines: list
    audit_notes: str


class OutputGatekeeperAgent:
    def __init__(self, provider: LLMProvider, trace: Optional[TraceLogger] = None) -> None:
        self.provider = provider
        self.trace = trace

    def run(
        self,
        deliverable_text: str,
        ssot: VersionedSSOT,
        *,
        strip_markdown_for_anti_bias: bool = True,
    ) -> DeliverableGateReport:
        eval_text = normalize_surface_markdown(deliverable_text) if strip_markdown_for_anti_bias else deliverable_text
        user_payload = json.dumps({
            "approved_spec": ssot.to_dict(),
            "deliverable_untrusted_for_evaluation": eval_text,
        }, ensure_ascii=False)

        r_resp = self.provider.complete(
            system_prompt=GATEKEEPER_REASONING_PROMPT,
            user_prompt=user_payload,
            phase=ReasoningPhase.FREE_REASONING,
            temperature=0.1,
            require_json=False,
            zero_context_isolated=True,
        )
        s_resp = self.provider.complete(
            system_prompt=GATEKEEPER_SERIALIZE_PROMPT,
            user_prompt=f"{user_payload}\n\n<AUDIT>\n{r_resp.content}\n</AUDIT>",
            phase=ReasoningPhase.TERMINAL_SERIALIZATION,
            temperature=0.0,
            require_json=True,
            zero_context_isolated=True,
        )
        d = extract_json_payload(s_resp.content)
        check = OutputRedlineCheck.from_dict(d)
        gate = enforce_contract_2_output_gate(check)

        if self.trace:
            self.trace.record(
                agent_name="OutputGatekeeperAgent",
                step="contract2_output_gate",
                status="PASS" if gate["release_approved"] else "FAIL",
                latency_ms=round(r_resp.latency_ms + s_resp.latency_ms, 3),
                provider_family=self.provider.model_family,
                prompt_tokens=r_resp.prompt_tokens + s_resp.prompt_tokens,
                completion_tokens=r_resp.completion_tokens + s_resp.completion_tokens,
                details={"failed_redlines": gate["failed_redlines"]},
            )

        return DeliverableGateReport(
            release_approved=bool(gate["release_approved"]),
            redline_check=check,
            failed_redlines=list(gate["failed_redlines"]),
            audit_notes=r_resp.content,
        )
