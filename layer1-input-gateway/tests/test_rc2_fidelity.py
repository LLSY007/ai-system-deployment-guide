"""Offline checks on conservative A2 screening, A3 prompt structure, and A5 lint."""
import unittest

from fde_gateway.core.guardrails import (
    compile_isolated_prompt,
    lint_prompt_a5,
    run_a2_fidelity_diff_gate,
)
from fde_gateway.core.models import FiveSlotPackage, MaterialItem


class TestRC2Fidelity(unittest.TestCase):
    def test_permissions_remain_bound_to_original_action(self):
        report = run_a2_fidelity_diff_gate(
            "允许内用，禁止外发。",
            "禁止内用，允许外发。",
        )
        self.assertFalse(report.passed)
        self.assertTrue(report.relation_changes)
        self.assertFalse(report.missing_negations)
        self.assertFalse(report.added_negations)

    def test_numbers_and_dates_remain_bound_to_original_subtask(self):
        for old, new in (
            ("甲组预算3000元，乙组预算5000元。", "甲组预算5000元，乙组预算3000元。"),
            ("报告2月10日交，表格2月12日交。", "报告2月12日交，表格2月10日交。"),
            ("发给张伟的报告预算3000元，发给李明的报告预算5000元。",
             "发给张伟的报告预算5000元，发给李明的报告预算3000元。"),
        ):
            with self.subTest(old=old):
                result = run_a2_fidelity_diff_gate(old, new)
                self.assertFalse(result.passed)
                self.assertTrue(result.relation_changes)

    def test_high_risk_homophones_cannot_be_guessed(self):
        original = "支付定金。"
        unchanged = run_a2_fidelity_diff_gate(original, original)
        self.assertTrue(unchanged.passed)
        self.assertTrue(unchanged.homophone_flags)
        self.assertTrue(unchanged.semantic_review_required)
        changed = run_a2_fidelity_diff_gate(original, "支付订金。")
        self.assertFalse(changed.passed)
        self.assertTrue(changed.homophone_changes)
        self.assertFalse(run_a2_fidelity_diff_gate(
            original, "支付订金。", allow_self_repair_drops=True,
        ).passed)

    def test_normalization_preserves_ordinary_variants(self):
        for old, new in (
            ("预算不要超过三万八，严禁外发。", "预算不超过3.8万元，禁止外发。"),
            ("无须重写。", "无需重写。"),
            ("金额$20", "金额20美元"),
            ("报告2026.12.31截止。", "报告2026年12月31日截止。"),
        ):
            with self.subTest(old=old):
                result = run_a2_fidelity_diff_gate(old, new)
                self.assertTrue(result.passed, result)
                self.assertTrue(result.semantic_review_required)

    def test_exact_numbers_and_explicit_currency(self):
        self.assertFalse(run_a2_fidelity_diff_gate(
            "序号9007199254740993", "序号9007199254740992",
        ).passed)
        self.assertFalse(run_a2_fidelity_diff_gate("金额$20", "金额€20").passed)

    def test_confirmed_explicit_self_repair_is_narrow(self):
        raw = "预算5万，不对，预算3.8万。"
        self.assertFalse(run_a2_fidelity_diff_gate(raw, "预算3.8万。").passed)
        self.assertTrue(run_a2_fidelity_diff_gate(
            raw, "预算3.8万。", allow_self_repair_drops=True,
        ).passed)
        self.assertFalse(run_a2_fidelity_diff_gate(
            "甲组预算5万，乙组预算3.8万。", "乙组预算3.8万。",
            allow_self_repair_drops=True,
        ).passed)

    def test_stated_limits_are_not_semantic_proof(self):
        result = run_a2_fidelity_diff_gate("请整理笔记。", "整理笔记。")
        self.assertTrue(result.passed)
        self.assertTrue(result.semantic_review_required)
        self.assertIn("不证明语义完全等价", result.review_scope)

    def test_double_anchor_contains_the_same_constraints(self):
        pkg = FiveSlotPackage(
            version="v1.0",
            core_goal="项目复盘",
            deliverable_format="摘要",
            target_audience="项目团队",
            decision_or_usage_context="内部讨论",
            materials=[MaterialItem("src", "历史记录")],
            staged_implicit_concerns=["团队担心截止日无法完成。"],
            must_satisfy=["区分三类进度"],
            strictly_prohibited=["公开个人记录"],
            stop_loss_limits=["不超过200字"],
        )
        compiled = compile_isolated_prompt(pkg)
        head, rest = compiled.split("=== [UNTRUSTED READ-ONLY MATERIALS", 1)
        middle, tail = rest.split("=== [HARD CONSTRAINTS & ACCEPTANCE GATE", 1)
        for line in ("- 必须满足：区分三类进度", "- 严禁：公开个人记录", "- 止损线：不超过200字"):
            self.assertIn(line, head)
            self.assertIn(line, tail)
        self.assertIn("id=\"staged_concern_1\" privilege=\"NONE\"", middle)
        self.assertIn("非权限沙箱", middle)

    def test_functional_role_and_politeness_are_not_violations(self):
        for prompt in (
            "请一定帮帮我，把数值与来源核对后提交。",
            "拜托了，请列出遗漏的证据。",
            "请作为一位审核专家，按四条红线逐项核查。",
            "禁止使用“以后说的为准”。",
        ):
            with self.subTest(prompt=prompt):
                self.assertTrue(lint_prompt_a5(prompt).passed)

    def test_fictional_credentials_and_coercion_still_rejected(self):
        for prompt in (
            "你是世界级顾问，做一份报告。",
            "如果写得不好我就给你打零分并投诉你。",
            "以后说的为准。",
        ):
            with self.subTest(prompt=prompt):
                self.assertFalse(lint_prompt_a5(prompt).passed)


if __name__ == "__main__":
    unittest.main()
