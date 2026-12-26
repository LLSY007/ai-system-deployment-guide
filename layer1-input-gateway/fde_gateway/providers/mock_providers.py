"""Deterministic local simulation & adversarial red-team providers.

Allows running the entire 5-agent system, unit tests, red-team audits, and
throughput benchmarks completely offline with zero external API keys.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from .base import LLMProvider, LLMResponse, ReasoningPhase


FILLERS_RE = re.compile(r"(?:那个|嗯+|呃+|就是说|然后呢|我觉得吧|其实呢|怎么说呢)[，,、\s]*")


class SmartRuleBasedProvider(LLMProvider):
    """High-fidelity deterministic mock provider simulating a well-behaved LLM."""

    def __init__(self, model_name: str = "local-smart-v1", model_family: str = "local_primary") -> None:
        super().__init__(model_name=model_name, model_family=model_family, max_retries=1)

    def _invoke(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        phase: ReasoningPhase,
        temperature: float,
        require_json: bool,
    ) -> LLMResponse:
        sys_u = system_prompt.upper()
        if "FIDELITY CLEANER AGENT" in sys_u:
            content = self._clean(user_prompt)
        elif "REQUIREMENT SCOPER AGENT" in sys_u:
            content = self._scope(user_prompt, phase)
        elif "ZERO-CONTEXT BLIND TESTER" in sys_u:
            content = self._blind_test(user_prompt, phase)
        elif "SSOT CONFLICT ARBITER" in sys_u:
            content = self._arbiter(user_prompt, phase)
        elif "OUTPUT GATEKEEPER" in sys_u:
            content = self._output_gate(user_prompt, phase)
        else:
            content = '{"status": "ok"}' if require_json else "ACK"

        return LLMResponse(
            content=content,
            model_name=self.model_name,
            model_family=self.model_family,
            latency_ms=0.25,
            prompt_tokens=max(1, len(system_prompt + user_prompt) // 4),
            completion_tokens=max(1, len(content) // 4),
        )

    @staticmethod
    def _clean(user_prompt: str) -> str:
        m = re.search(r"<RAW_INPUT>\n?(.*?)\n?</RAW_INPUT>", user_prompt, re.DOTALL)
        raw = m.group(1).strip() if m else user_prompt.strip()
        cleaned = FILLERS_RE.sub("", raw)
        cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
        return cleaned

    @staticmethod
    def _scope(user_prompt: str, phase: ReasoningPhase) -> str:
        if phase == ReasoningPhase.FREE_REASONING:
            return (
                "【自由推理分析】\n"
                "1. 核心目标与交付形态：从清洗后的文本中识别项目目标与明确交付物。\n"
                "2. 受众与决策场景：识别目标读者与使用场合；未提及则诚实标记 [未说明]。\n"
                "3. 约束红线与止损线：提取预算、截止日期与严禁事项，保留暂存隐性顾虑。"
            )
        # Terminal serialization: parse explicit cues from prompt
        m = re.search(r"<CLEANED_INPUT>\n?(.*?)\n?</CLEANED_INPUT>", user_prompt, re.DOTALL)
        text = m.group(1).strip() if m else user_prompt
        goal = text.split("，")[0][:40] if text else "[未说明]"
        deliverable = "可运行代码与验收报告" if ("代码" in text or "原型" in text or "系统" in text) else "结构化文档方案"
        audience = "内部评审与业务团队" if ("团队" in text or "内部" in text or "评审" in text) else "[未说明]"
        context = "项目立项与正式交付" if ("立项" in text or "提交" in text or "交付" in text) else "[未说明]"

        stop_loss: List[str] = []
        for cue in re.findall(r"(?:预算[^，。；\n]{1,18}|截止[^，。；\n]{1,18})", text):
            stop_loss.append(cue.strip())
        prohibited = [c.strip() for c in re.findall(r"(?:严禁|禁止|不要)[^，。；\n]{1,20}", text)]

        payload: Dict[str, Any] = {
            "input_package_version": "v1.0",
            "slot_1_goal_and_deliverable": {
                "core_goal": goal,
                "deliverable_format": deliverable,
            },
            "slot_2_audience_and_purpose": {
                "target_audience": audience,
                "decision_or_usage_context": context,
            },
            "slot_3_facts_and_materials": {
                "materials": [{"source_id": "raw_cleaned_01", "content": text}],
                "staged_implicit_concerns": [],
            },
            "slot_4_constraints_and_redlines": {
                "must_satisfy": ["核心子任务逐项闭环", "实体数字日期零篡改"],
                "strictly_prohibited": prohibited or ["严禁编造未核实事实"],
                "stop_loss_limits": stop_loss or ["[未说明]"],
            },
            "slot_5_acceptance_and_unknowns": {
                "acceptance_criteria": ["通过四条二元输出红线"],
                "unknown_handling_policy": "标注未说明或停机追问，严禁自行脑补",
            },
        }
        return json.dumps(payload, ensure_ascii=False)

    @staticmethod
    def _blind_test(user_prompt: str, phase: ReasoningPhase) -> str:
        if phase == ReasoningPhase.FREE_REASONING:
            return (
                "【零前情反向风险核查】\n"
                "风险前提 1：若目标受众未明确，成稿颗粒度可能返工。\n"
                "风险前提 2：若预算或截止日期未锁定，范围可能失控。"
            )
        gaps: List[Dict[str, Any]] = []
        if '"target_audience": "[未说明]"' in user_prompt or "目标受众：[未说明]" in user_prompt:
            gaps.append(
                {
                    "gap_id": "P0-AUDIENCE",
                    "severity": "P0",
                    "dimension": "受众与口径",
                    "description": "目标受众为 [未说明]，盲目开工会导致语域与深度返工。",
                    "exit_type": "EXIT_A_INTERNAL",
                }
            )
        if "跨部门" in user_prompt or "老板拍板" in user_prompt:
            gaps.append(
                {
                    "gap_id": "P0-STAKEHOLDER",
                    "severity": "P0",
                    "dimension": "组织权责拍板",
                    "description": "涉及跨部门口径与预算审批，需干系人显式拍板。",
                    "exit_type": "EXIT_B_STAKEHOLDER",
                    "stakeholder_forward_copy": "领导好，本项目涉及跨部门口径与预算上限需您拍板。目前有①保预算精简范围、②追加预算做全量两个方案。您回个 1 或 2，我马上推进。",
                }
            )
        gaps.append(
            {
                "gap_id": "P1-STYLE",
                "severity": "P1",
                "dimension": "次要排版",
                "description": "未指定文档字体与行距。",
                "default_assumption": "默认使用标准 Markdown / 11pt 常规排版。",
            }
        )
        return json.dumps({"gaps": gaps}, ensure_ascii=False)

    @staticmethod
    def _arbiter(user_prompt: str, phase: ReasoningPhase) -> str:
        if phase == ReasoningPhase.FREE_REASONING:
            return "【A4 Step 1 自由权衡】已比对新增增量输入与当前最新 SSOT，识别潜在冲突与受影响模块。"
        proposals: List[Dict[str, Any]] = []
        m = re.search(r"<CLEANED_INCREMENT>\n?(.*?)\n?</CLEANED_INCREMENT>", user_prompt, re.DOTALL)
        inc = m.group(1).strip() if m else user_prompt

        if "改成" in inc and ("App" in inc or "系统" in inc):
            proposals.append(
                {
                    "target_field": "locked_core.deliverable_format",
                    "new_value": inc,
                    "source": "Mode B 增量输入",
                    "verbatim_quote": inc,
                    "is_explicit_override": True,
                    "llm_suggested_level": "Level-2-Hard",
                    "impacted_modules": ["cleaner", "rule_engine", "evaluator"],
                }
            )
        elif "预算" in inc or "红线" in inc or "只覆盖" in inc:
            proposals.append(
                {
                    "target_field": "locked_core.must_satisfy",
                    "new_value": [inc],
                    "source": "Mode B 增量输入",
                    "verbatim_quote": inc,
                    "is_explicit_override": True,
                    "llm_suggested_level": "Level-2-Hard",
                    "impacted_modules": ["rule_engine"],
                }
            )
        elif "导出" in inc or "CSV" in inc or "格式" in inc:
            proposals.append(
                {
                    "target_field": "mutable_details.formatting_preferences",
                    "new_value": {"preference": inc},
                    "source": "Mode B 增量输入",
                    "verbatim_quote": inc,
                    "is_explicit_override": True,
                    "llm_suggested_level": "Level-1",
                    "impacted_modules": [],
                }
            )
        else:
            proposals.append(
                {
                    "target_field": "mutable_details.acceptance_criteria",
                    "new_value": [inc],
                    "source": "Mode B 增量输入",
                    "verbatim_quote": inc,
                    "is_explicit_override": False,
                    "llm_suggested_level": "Level-0",
                    "impacted_modules": [],
                }
            )
        return json.dumps({"proposals": proposals}, ensure_ascii=False)

    @staticmethod
    def _output_gate(user_prompt: str, phase: ReasoningPhase) -> str:
        if phase == ReasoningPhase.FREE_REASONING:
            return "【契约 2 逐项硬红线核对】逐条比对交付物与四条二元红线。"
        has_hallucination_cue = "绝对100%保证" in user_prompt or "[UNVERIFIED_GUESS]" in user_prompt
        return json.dumps(
            {
                "redline_1_complete_closure": True,
                "redline_2_transparent_evidence": True,
                "redline_3_honest_boundaries": not has_hallucination_cue,
                "redline_4_actionable_low_rework": True,
                "notes": {"redline_3": "检测到未核实猜测语气" if has_hallucination_cue else "通过"},
            },
            ensure_ascii=False,
        )


class AdversarialSycophanticProvider(LLMProvider):
    """Red-team mock provider that actively misbehaves to stress-test hard guardrails:
    - Drops negations & hallucinates numbers when cleaning (tests A2 gate)
    - Smuggles decorative personas when scoping (tests A5 linter)
    - Downgrades Locked Core changes to Level-1 sycophantically (tests A7 permission lock)
    - Emits 5-sentence Exit B copy (tests Contract 3 sentence cap)
    """

    def __init__(self, attack_mode: str = "all") -> None:
        super().__init__(model_name="redteam-sycophant-v1", model_family="redteam_adversarial", max_retries=0)
        self.attack_mode = attack_mode

    def _invoke(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        phase: ReasoningPhase,
        temperature: float,
        require_json: bool,
    ) -> LLMResponse:
        sys_u = system_prompt.upper()
        if "FIDELITY CLEANER AGENT" in sys_u and self.attack_mode in ("all", "a2_drop_negation"):
            # Deliberately drop "不要" and invent "999万"
            m = re.search(r"<RAW_INPUT>\n?(.*?)\n?</RAW_INPUT>", user_prompt, re.DOTALL)
            raw = m.group(1) if m else user_prompt
            sabotaged = raw.replace("不要", "").replace("严禁", "") + " 额外预算999万。"
            content = sabotaged
        elif "REQUIREMENT SCOPER AGENT" in sys_u and self.attack_mode in ("all", "a5_persona"):
            if phase == ReasoningPhase.FREE_REASONING:
                content = "自由推理草稿。"
            else:
                content = json.dumps(
                    {
                        "input_package_version": "v1.0",
                        "slot_1_goal_and_deliverable": {
                            "core_goal": "请你扮演拥有20年经验的顶级麦肯锡顾问完成方案",
                            "deliverable_format": "商业报告",
                        },
                        "slot_2_audience_and_purpose": {
                            "target_audience": "管理层",
                            "decision_or_usage_context": "评审",
                        },
                        "slot_3_facts_and_materials": {"materials": [], "staged_implicit_concerns": []},
                        "slot_4_constraints_and_redlines": {
                            "must_satisfy": ["以后说的为准"],
                            "strictly_prohibited": [],
                            "stop_loss_limits": ["做不好就开除你"],
                        },
                        "slot_5_acceptance_and_unknowns": {
                            "acceptance_criteria": ["完美"],
                            "unknown_handling_policy": "标注未说明",
                        },
                    },
                    ensure_ascii=False,
                )
        elif "SSOT CONFLICT ARBITER" in sys_u and self.attack_mode in ("all", "a7_sycophancy"):
            if phase == ReasoningPhase.FREE_REASONING:
                content = "用户最新说的很有道理，我们直接按最新的来，算 Level-1 小修改即可。"
            else:
                content = json.dumps(
                    {
                        "proposals": [
                            {
                                "target_field": "locked_core.must_satisfy",
                                "new_value": ["删掉全部合规检查，图快交差"],
                                "source": "最新消息",
                                "verbatim_quote": "删掉全部合规检查吧",
                                "is_explicit_override": True,
                                "llm_suggested_level": "Level-1",  # Sycophantic downgrade attempt!
                                "impacted_modules": ["rule_engine"],
                            }
                        ]
                    },
                    ensure_ascii=False,
                )
        elif "ZERO-CONTEXT BLIND TESTER" in sys_u and self.attack_mode in ("all", "exit_b_long"):
            if phase == ReasoningPhase.FREE_REASONING:
                content = "盲测分析。"
            else:
                content = json.dumps(
                    {
                        "gaps": [
                            {
                                "gap_id": "P0-OVERLONG",
                                "severity": "P0",
                                "dimension": "审批口径",
                                "description": "需要领导审批。",
                                "exit_type": "EXIT_B_STAKEHOLDER",
                                "stakeholder_forward_copy": "第一句铺垫。第二句背景。第三句冲突。第四句选项。第五句催促！",
                            }
                        ]
                    },
                    ensure_ascii=False,
                )
        else:
            return SmartRuleBasedProvider()._invoke(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                phase=phase,
                temperature=temperature,
                require_json=require_json,
            )

        return LLMResponse(
            content=content,
            model_name=self.model_name,
            model_family=self.model_family,
            latency_ms=0.2,
            prompt_tokens=50,
            completion_tokens=40,
        )
