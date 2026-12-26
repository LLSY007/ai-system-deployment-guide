"""Agent 3: Zero-Context Heterogeneous Blind Tester Agent (Contract 3)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import List, Optional

from ..core.guardrails import BlindTestOrchestrator, BlindTestVerdict
from ..core.models import BlindGap, ExitType, FiveSlotPackage, GapSeverity, parse_blind_gaps
from ..providers.base import LLMProvider, ReasoningPhase, extract_json_payload
from ..runtime.telemetry import TraceLogger


BLIND_REASONING_PROMPT = (
    "ROLE: ZERO-CONTEXT BLIND TESTER (Contract 3 Isolated Quality Gatekeeper).\n"
    "You have ZERO prior context about this project. Evaluate ONLY the 5-Slot Input Package below.\n"
    "Step 1 (Reverse Risk Check): List top 2 implicit assumptions most likely to cause rework.\n"
    "Step 2 (P0/P1 Triage): Separate P0 blocking gaps from P1 non-blocking defaults.\n"
    "Step 3 (Contradiction & Noise): Flag internal conflicts or noise.\n"
    "Output free natural language audit ONLY."
)

BLIND_SERIALIZE_PROMPT = (
    "ROLE: ZERO-CONTEXT BLIND TESTER (A4 Step 2 — Serialization).\n"
    "Convert the blind audit into strict JSON: {\"gaps\": [{\"gap_id\", \"severity\" (P0|P1), "
    "\"dimension\", \"description\", \"exit_type\" (EXIT_A_INTERNAL|EXIT_B_STAKEHOLDER), "
    "\"default_assumption\", \"stakeholder_forward_copy\" (<=3 sentences if Exit B)}]}."
)


@dataclass
class BlindAuditReport:
    heterogeneous_models: bool
    reverse_risk_notes: str
    gaps: List[BlindGap]
    verdict: BlindTestVerdict


class ZeroContextBlindTesterAgent:
    """Enforces zero chat history, zero main-agent CoT leakage, temperature <= 0.2,
    heterogeneous model tracking, and decoupled 2-round re-inspection circuit breaker.
    """

    def __init__(
        self,
        tester_provider: LLMProvider,
        primary_model_family: str,
        orchestrator: Optional[BlindTestOrchestrator] = None,
        trace: Optional[TraceLogger] = None,
    ) -> None:
        self.tester_provider = tester_provider
        self.primary_model_family = primary_model_family
        self.orchestrator = orchestrator or BlindTestOrchestrator()
        self.trace = trace

    @property
    def is_heterogeneous(self) -> bool:
        return self.tester_provider.model_family != self.primary_model_family

    def run(
        self,
        package: FiveSlotPackage,
        *,
        is_reinspection_after_human_answer: bool = False,
        is_routine_next_batch: bool = False,
    ) -> BlindAuditReport:
        # HARD ISOLATION: pass ONLY the serialized 5-Slot Package (zero chat history, zero CoT)
        isolated_input = json.dumps(package.to_dict(), ensure_ascii=False, indent=2)

        r_resp = self.tester_provider.complete(
            system_prompt=BLIND_REASONING_PROMPT,
            user_prompt=f"<FIVE_SLOT_PACKAGE>\n{isolated_input}\n</FIVE_SLOT_PACKAGE>",
            phase=ReasoningPhase.FREE_REASONING,
            temperature=0.1,
            require_json=False,
            zero_context_isolated=True,
        )

        s_resp = self.tester_provider.complete(
            system_prompt=BLIND_SERIALIZE_PROMPT,
            user_prompt=(
                f"<FIVE_SLOT_PACKAGE>\n{isolated_input}\n</FIVE_SLOT_PACKAGE>\n\n"
                f"<AUDIT_NOTES>\n{r_resp.content}\n</AUDIT_NOTES>"
            ),
            phase=ReasoningPhase.TERMINAL_SERIALIZATION,
            temperature=0.0,
            require_json=True,
            zero_context_isolated=True,
        )

        gaps = parse_blind_gaps(extract_json_payload(s_resp.content))

        verdict = self.orchestrator.evaluate(
            gaps=gaps,
            is_reinspection_after_human_answer=is_reinspection_after_human_answer,
            is_routine_next_batch=is_routine_next_batch,
        )

        if self.trace:
            self.trace.record(
                agent_name="ZeroContextBlindTesterAgent",
                step="contract3_blind_test",
                status=verdict.status,
                latency_ms=round(r_resp.latency_ms + s_resp.latency_ms, 3),
                provider_family=self.tester_provider.model_family,
                prompt_tokens=r_resp.prompt_tokens + s_resp.prompt_tokens,
                completion_tokens=r_resp.completion_tokens + s_resp.completion_tokens,
                details={
                    "is_heterogeneous": self.is_heterogeneous,
                    "p0_cards_batch": len(verdict.current_batch_cards),
                    "queued_cards": verdict.queued_cards_count,
                    "reinspection_rounds_used": verdict.reinspection_rounds_used,
                    "exit_b_violations": verdict.exit_b_violations,
                },
            )

        return BlindAuditReport(
            heterogeneous_models=self.is_heterogeneous,
            reverse_risk_notes=r_resp.content,
            gaps=gaps,
            verdict=verdict,
        )
