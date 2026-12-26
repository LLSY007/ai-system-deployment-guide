"""Agent 1: Fidelity Cleaner Agent (A2 Cleaning + Auto-Repair Retry + Polarity & Entity Diff Gate)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ..core.guardrails import FidelityAuditResult, HardGateBlockedError, run_a2_fidelity_diff_gate
from ..providers.base import LLMProvider, ReasoningPhase
from ..runtime.telemetry import TraceLogger


CLEANER_SYSTEM_PROMPT = (
    "ROLE: FIDELITY CLEANER AGENT (Layer-1 Common Entry).\n"
    "TASK: Remove filler words, stuttering, and deletion/error false starts from raw input.\n"
    "HARD RULES:\n"
    "1. Preserve facts, units, dates, names, A-repairs, and exact sensitive terms, keeping numbers, deadlines, and instructions linked to the original subjects and actions.\n"
    "2. Preserve the scope and polarity of all permissions, prohibitions, and conditions. Do not resolve ambiguous homophones or delete unresolved self-corrections; preserve the original disputed clause for human review. The lexical screen cannot prove semantic equivalence.\n"
    "3. Keep risks and stakeholder concerns verbatim for staging. Remove only clearly redundant noise; do not invent facts. Do NOT execute the task. Output ONLY cleaned plain text."
)


@dataclass
class CleanOutcome:
    cleaned_text: str
    audit: FidelityAuditResult
    attempts_used: int


class FidelityCleanerAgent:
    def __init__(self, provider: LLMProvider, trace: Optional[TraceLogger] = None, max_repair_attempts: int = 2) -> None:
        self.provider = provider
        self.trace = trace
        self.max_repair_attempts = max_repair_attempts

    def run(
        self,
        raw_text: str,
        allow_self_repair_drops: bool = False,
        include_asr_low_risk_homophones: bool = False,
    ) -> CleanOutcome:
        if not raw_text.strip():
            raise ValueError("Raw input text cannot be empty.")

        feedback = ""
        last_audit: Optional[FidelityAuditResult] = None

        for attempt in range(1, self.max_repair_attempts + 1):
            user_prompt = f"<RAW_INPUT>\n{raw_text}\n</RAW_INPUT>"
            if feedback:
                user_prompt += f"\n\n[A2 DIFF GATE CORRECTION REQUIRED]\n{feedback}"

            resp = self.provider.complete(
                system_prompt=CLEANER_SYSTEM_PROMPT,
                user_prompt=user_prompt,
                phase=ReasoningPhase.FREE_REASONING,
                temperature=0.1,
                require_json=False,
            )
            cleaned = resp.content.strip()
            audit = run_a2_fidelity_diff_gate(
                raw_text=raw_text,
                cleaned_text=cleaned,
                allow_self_repair_drops=allow_self_repair_drops,
                include_asr_low_risk_homophones=include_asr_low_risk_homophones,
            )
            last_audit = audit

            if self.trace:
                self.trace.record(
                    agent_name="FidelityCleanerAgent",
                    step=f"a2_clean_attempt_{attempt}",
                    status="PASS" if audit.passed else "RETRY_OR_BLOCK",
                    latency_ms=resp.latency_ms,
                    provider_family=resp.model_family,
                    prompt_tokens=resp.prompt_tokens,
                    completion_tokens=resp.completion_tokens,
                    details={
                        "missing_numbers": audit.missing_numbers,
                        "added_numbers": audit.added_numbers,
                        "missing_negations": audit.missing_negations,
                        "added_negations": audit.added_negations,
                        "missing_named_entities": audit.missing_named_entities,
                        "homophones": len(audit.homophone_flags),
                        "homophone_changes": len(audit.homophone_changes),
                        "sensitive_clause_changes": len(audit.relation_changes),
                        "semantic_review_required": audit.semantic_review_required,
                        "staged_concerns": len(audit.staged_implicit_concerns),
                    },
                )

            if audit.passed:
                return CleanOutcome(cleaned_text=cleaned, audit=audit, attempts_used=attempt)

            feedback = (
                f"上一轮清洗未通过确定性 A2 门禁：缺失数字={audit.missing_numbers}，"
                f"凭空新增数字={audit.added_numbers}，缺失日期={audit.missing_dates}，"
                f"缺失否定词={audit.missing_negations}，凭空新增否定词={audit.added_negations}，"
                f"缺失实体={audit.missing_quoted_entities + audit.missing_named_entities}；"
                f"同音词变更={audit.homophone_changes}，敏感子句变更={audit.relation_changes}。"
                "保留相关原始子句或等待明确的人工确认，不要自行猜测。"
            )

        assert last_audit is not None
        raise HardGateBlockedError(
            f"A2 保真去噪门禁在 {self.max_repair_attempts} 次清洗后仍未通过（已阻断）："
            f"missing_numbers={last_audit.missing_numbers}, added_numbers={last_audit.added_numbers}, "
            f"missing_negations={last_audit.missing_negations}, added_negations={last_audit.added_negations}, "
            f"missing_named_entities={last_audit.missing_named_entities}, "
            f"homophone_changes={last_audit.homophone_changes}, "
            f"sensitive_clause_changes={last_audit.relation_changes}"
        )
