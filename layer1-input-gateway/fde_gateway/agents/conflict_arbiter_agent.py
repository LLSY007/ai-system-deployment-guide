"""Agent 4: SSOT Conflict Arbiter Agent (Mode B Step 3 + A7 Permission Lock)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List, Optional

from ..core.guardrails import AlignmentOutcome, SSOTController
from ..core.models import ChangeProposal
from ..providers.base import LLMProvider, ReasoningPhase, extract_json_payload
from ..runtime.telemetry import TraceLogger


ARBITER_REASONING_PROMPT = (
    "ROLE: SSOT CONFLICT ARBITER AGENT (Mode B Step 3 — A4 Step 1 Free Reasoning).\n"
    "Compare the cleaned incremental input EXCLUSIVELY against the latest Versioned SSOT.\n"
    "The rule 'latest wins' is ABOLISHED. Analyze tradeoffs for keeping old vs adopting new vs compromise."
)

ARBITER_SERIALIZE_PROMPT = (
    "ROLE: SSOT CONFLICT ARBITER AGENT (A4 Step 2 — Serialization).\n"
    "Output JSON {\"proposals\": [{\"target_field\", \"new_value\", \"source\", \"verbatim_quote\", "
    "\"is_explicit_override\", \"llm_suggested_level\", \"impacted_modules\"}]}."
)


@dataclass
class ArbitrationOutcome:
    tradeoff_analysis: str
    proposals: List[ChangeProposal]
    alignment: AlignmentOutcome


class SSOTConflictArbiterAgent:
    def __init__(self, provider: LLMProvider, trace: Optional[TraceLogger] = None) -> None:
        self.provider = provider
        self.trace = trace

    def run(self, cleaned_increment: str, controller: SSOTController) -> ArbitrationOutcome:
        ssot_json = json.dumps(controller.ssot.to_dict(), ensure_ascii=False, indent=2)

        r_resp = self.provider.complete(
            system_prompt=ARBITER_REASONING_PROMPT,
            user_prompt=(
                f"<VERSIONED_SSOT>\n{ssot_json}\n</VERSIONED_SSOT>\n\n"
                f"<CLEANED_INCREMENT>\n{cleaned_increment}\n</CLEANED_INCREMENT>"
            ),
            phase=ReasoningPhase.FREE_REASONING,
            temperature=0.1,
            require_json=False,
        )

        s_resp = self.provider.complete(
            system_prompt=ARBITER_SERIALIZE_PROMPT,
            user_prompt=(
                f"<VERSIONED_SSOT>\n{ssot_json}\n</VERSIONED_SSOT>\n\n"
                f"<CLEANED_INCREMENT>\n{cleaned_increment}\n</CLEANED_INCREMENT>\n\n"
                f"<TRADEOFF_NOTES>\n{r_resp.content}\n</TRADEOFF_NOTES>"
            ),
            phase=ReasoningPhase.TERMINAL_SERIALIZATION,
            temperature=0.0,
            require_json=True,
        )

        raw_props = extract_json_payload(s_resp.content).get("proposals", [])
        if not isinstance(raw_props, list):
            raise ValueError("`proposals` must be a list.")
        proposals = [ChangeProposal.from_dict(p, default_source="Mode B 增量输入") for p in raw_props]
        for prop in proposals:
            if not prop.verbatim_quote:
                prop.verbatim_quote = cleaned_increment

        alignment = controller.evaluate_incremental_changes(proposals)

        if self.trace:
            self.trace.record(
                agent_name="SSOTConflictArbiterAgent",
                step="a7_ssot_alignment",
                status=alignment.decision,
                latency_ms=round(r_resp.latency_ms + s_resp.latency_ms, 3),
                provider_family=self.provider.model_family,
                prompt_tokens=r_resp.prompt_tokens + s_resp.prompt_tokens,
                completion_tokens=r_resp.completion_tokens + s_resp.completion_tokens,
                details={
                    "ssot_version": alignment.ssot_version,
                    "l2_conflicts": len(alignment.conflict_diffs),
                    "permission_lock_overrides": alignment.permission_lock_overrides,
                    "escalation_reasons": alignment.escalation_reasons,
                },
            )

        return ArbitrationOutcome(
            tradeoff_analysis=r_resp.content,
            proposals=proposals,
            alignment=alignment,
        )
