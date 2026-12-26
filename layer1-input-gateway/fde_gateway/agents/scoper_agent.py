"""Agent 2: Requirement Scoper & Compiler Agent (Enforces A4 2-Step Decoupling)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional

from ..core.guardrails import (
    HardGateBlockedError,
    compile_privileged_instructions_only,
    lint_prompt_a5,
    validate_five_slot_package,
)
from ..core.models import FiveSlotPackage, MaterialItem
from ..providers.base import LLMProvider, ReasoningPhase, extract_json_payload
from ..runtime.telemetry import TraceLogger


SCOPER_REASONING_PROMPT = (
    "ROLE: REQUIREMENT SCOPER AGENT (Mode A Step 3 — A4 Step 1 Free Reasoning).\n"
    "TASK: Excavate real usage scenario, end audience, core deliverable, hard constraints, "
    "stop-loss limits, and acceptance criteria from cleaned input.\n"
    "HARD RULES:\n"
    "1. Use neutral, direct engineering language (no decorative personas or emotional fluff).\n"
    "2. Never fabricate unstated facts; explicitly note gaps as [未说明].\n"
    "3. Output free natural language analysis ONLY (no rigid JSON in this step)."
)

SCOPER_SERIALIZE_PROMPT = (
    "ROLE: REQUIREMENT SCOPER AGENT (A4 Step 2 — Terminal Serialization Adapter).\n"
    "TASK: Serialize the finalized requirement analysis into strict 5-Slot JSON schema.\n"
    "Output ONLY valid JSON matching keys: input_package_version, slot_1_goal_and_deliverable, "
    "slot_2_audience_and_purpose, slot_3_facts_and_materials, slot_4_constraints_and_redlines, "
    "slot_5_acceptance_and_unknowns."
)


@dataclass
class ScopeOutcome:
    reasoning_notes: str
    package: FiveSlotPackage


class RequirementScoperAgent:
    def __init__(self, provider: LLMProvider, trace: Optional[TraceLogger] = None) -> None:
        self.provider = provider
        self.trace = trace

    def run(
        self,
        cleaned_text: str,
        staged_concerns: List[str],
        extra_materials: Optional[List[MaterialItem]] = None,
    ) -> ScopeOutcome:
        # A4 Step 1: Free Reasoning (strictly no JSON schema constraint)
        r_prompt = f"<CLEANED_INPUT>\n{cleaned_text}\n</CLEANED_INPUT>"
        if staged_concerns:
            r_prompt += "\n\n<STAGED_IMPLICIT_CONCERNS>\n" + "\n".join(f"- {c}" for c in staged_concerns) + "\n</STAGED_IMPLICIT_CONCERNS>"

        r_resp = self.provider.complete(
            system_prompt=SCOPER_REASONING_PROMPT,
            user_prompt=r_prompt,
            phase=ReasoningPhase.FREE_REASONING,
            temperature=0.2,
            require_json=False,
        )
        if self.trace:
            self.trace.record(
                agent_name="RequirementScoperAgent",
                step="a4_step1_free_reasoning",
                status="PASS",
                latency_ms=r_resp.latency_ms,
                provider_family=r_resp.model_family,
                prompt_tokens=r_resp.prompt_tokens,
                completion_tokens=r_resp.completion_tokens,
            )

        # A4 Step 2: Separate Terminal Serialization Adapter
        s_prompt = (
            f"<CLEANED_INPUT>\n{cleaned_text}\n</CLEANED_INPUT>\n\n"
            f"<FREE_REASONING_ANALYSIS>\n{r_resp.content}\n</FREE_REASONING_ANALYSIS>"
        )
        s_resp = self.provider.complete(
            system_prompt=SCOPER_SERIALIZE_PROMPT,
            user_prompt=s_prompt,
            phase=ReasoningPhase.TERMINAL_SERIALIZATION,
            temperature=0.0,
            require_json=True,
        )
        data = extract_json_payload(s_resp.content)
        pkg = FiveSlotPackage.from_dict(data)

        # Deterministically merge staged implicit concerns & extra read-only materials
        for c in staged_concerns:
            if c not in pkg.staged_implicit_concerns:
                pkg.staged_implicit_concerns.append(c)
        for mat in extra_materials or []:
            if not any(m.source_id == mat.source_id for m in pkg.materials):
                pkg.materials.append(mat)

        # Contract 1 slot completeness check
        slot_errors = validate_five_slot_package(pkg)
        if slot_errors:
            raise HardGateBlockedError(f"契约 1 五槽位完整性校验失败：{slot_errors}")

        # A5 Lint strictly on privileged instructions ONLY (zero false positives on Slot 3 quotes!)
        lint = lint_prompt_a5(compile_privileged_instructions_only(pkg))
        if not lint.passed:
            raise HardGateBlockedError(
                f"A5 提示词卫生门禁拦截（检测到违禁词）：{[(v.category, v.matched_text) for v in lint.violations]}"
            )

        if self.trace:
            self.trace.record(
                agent_name="RequirementScoperAgent",
                step="a4_step2_terminal_serialization",
                status="PASS",
                latency_ms=s_resp.latency_ms,
                provider_family=s_resp.model_family,
                prompt_tokens=s_resp.prompt_tokens,
                completion_tokens=s_resp.completion_tokens,
                details={"a5_lint_passed": True, "materials_count": len(pkg.materials)},
            )

        return ScopeOutcome(reasoning_notes=r_resp.content, package=pkg)
