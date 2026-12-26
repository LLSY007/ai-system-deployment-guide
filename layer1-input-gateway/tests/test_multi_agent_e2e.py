"""End-to-end integration tests for the 5-Agent FDE Layer-1 Runtime."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from fde_gateway import (
    AgentSystemOrchestrator,
    HumanSignOff,
    MaterialItem,
    SignOffAction,
    SmartRuleBasedProvider,
)
from fde_gateway.core.guardrails import StateOrderViolationError


class TestMultiAgentEndToEnd(unittest.TestCase):
    def test_full_lifecycle_mode_a_mode_b_signoff_output_gate_and_hash_chain(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            orch = AgentSystemOrchestrator(
                project_id="flagship_demo",
                primary_provider=SmartRuleBasedProvider(model_name="primary-sim", model_family="family_alpha"),
                blind_tester_provider=SmartRuleBasedProvider(model_name="tester-sim", model_family="family_beta"),
                workspace_dir=Path(td),
            )

            # 1. Mode A with missing audience -> halts with <=3 Aggregated Decision Cards
            raw_incomplete = "那个构建医保合规问答原型，预算不要超过3.8万，截止2026年12月31日，先交定金，我怕合规那边卡流程。"
            res_halt = orch.run_mode_a(raw_incomplete)
            self.assertEqual(res_halt.status, "HALTED_FOR_DECISION_CARDS")
            self.assertTrue(res_halt.blind_report.heterogeneous_models)
            self.assertEqual(len(res_halt.blind_report.verdict.current_batch_cards), 1)
            self.assertTrue(len(res_halt.clean_outcome.audit.homophone_flags) >= 1)
            self.assertEqual(len(res_halt.clean_outcome.audit.staged_implicit_concerns), 1)

            # 2. Mode A with complete audience/context -> locks SSOT v1.0 & saves atomic snapshot
            raw_complete = (
                "嗯那个构建医保合规问答原型，面向内部评审团队用于项目立项交付，"
                "预算不要超过3.8万，截止2026年12月31日，严禁编造条款，我怕合规那边卡流程。"
            )
            res_ok = orch.run_mode_a(
                raw_complete,
                extra_materials=[MaterialItem(source_id="policy_bj", content="北京医保报销比例为 70%。")],
                locked_modules=["cleaner", "rule_engine", "evaluator", "ui"],
                approver="LLSY007",resolved_gap_ids=["P0-AUDIENCE"],resolution_note="已明确最终受众与用途",
                is_reinspection_after_human_answer=True,
            )
            self.assertEqual(res_ok.status, "LOCKED_READY_FOR_DISPATCH")
            assert res_ok.ssot is not None
            self.assertEqual(res_ok.ssot.version, "v1.0")
            assert res_ok.snapshot_path is not None and res_ok.snapshot_path.exists()

            # 3. Mode B Level-1 mutable detail update -> 1-line receipt, SSOT bumps to v1.1
            b_l1 = orch.run_mode_b("把导出格式改成 CSV")
            self.assertEqual(b_l1.status, "RECEIPT_MERGED_L1")
            self.assertEqual(b_l1.arbitration.alignment.ssot_version, "v1.1")
            assert b_l1.arbitration.alignment.receipt_line is not None
            self.assertIn("v1.1", b_l1.arbitration.alignment.receipt_line)

            # 4. Mode B Level-2 hard conflict -> FROZEN + mandatory blind test + 6-field YAML
            b_l2 = orch.run_mode_b("时间紧，先只覆盖 5 篇条款交差")
            self.assertEqual(b_l2.status, "FROZEN_L2_CONFLICT")
            self.assertTrue(b_l2.blind_test_mandatory)
            diff = b_l2.arbitration.alignment.conflict_diffs[0]
            self.assertIn("freeze_policy:", diff.to_yaml())

            # 5. Human signoff -> Compromise -> bumps SSOT to v1.2 & persists snapshot
            sign_res = orch.submit_human_signoff(
                HumanSignOff(
                    conflict_id=diff.conflict_id,
                    action=SignOffAction.COMPROMISE,
                    approver="LLSY007",
                    compromise_value=["一期先覆盖核心 15 篇高频条款，二期补全剩余 17 篇"],
                    note="分阶段交付保底线",
                )
            )
            self.assertEqual(sign_res["new_ssot_version"], "v1.2")
            assert orch.store is not None
            self.assertEqual(orch.store.list_versions("flagship_demo"), ["v1.0", "v1.1", "v1.2"])

            # 7. Contract 2 Output Gatekeeper: rejects unverified guess, approves honest deliverable
            bad_out = orch.verify_deliverable("# 结论\n**绝对100%保证**数据完全正确 [UNVERIFIED_GUESS]")
            self.assertFalse(bad_out.release_approved)
            self.assertIn("REDLINE_3_HONEST_BOUNDARIES", bad_out.failed_redlines)

            good_out = orch.verify_deliverable("# 结论\n已覆盖核心条款，未核实项均标注为未说明。")
            self.assertTrue(good_out.release_approved)

            # 6. Mode B -> Mode A hard escalation on deliverable form switch
            b_esc = orch.run_mode_b("不写脚本了，改成做商业 iOS App")
            self.assertEqual(b_esc.status, "ESCALATE_TO_MODE_A")
            self.assertTrue(len(b_esc.arbitration.alignment.escalation_reasons) >= 1)

            # Output release must not run while the escalation is unresolved.
            from fde_gateway.core.guardrails import HardGateBlockedError
            with self.assertRaises(HardGateBlockedError):
                orch.verify_deliverable("基线尚有待确认事项。")

            # 8. Verify SHA-256 tamper-evident audit trace integrity
            summary = orch.trace.summary()
            self.assertTrue(summary["hash_chain_valid"])
            self.assertGreaterEqual(summary["total_events"], 10)

            # Tampering test: mutating an event breaks cryptographic hash chain!
            orch.trace.events[0].status = "TAMPERED"
            self.assertFalse(orch.trace.verify_integrity())

    def test_mode_b_before_mode_a_raises_order_violation(self) -> None:
        orch = AgentSystemOrchestrator(
            project_id="uninit",
            primary_provider=SmartRuleBasedProvider(),
        )
        with self.assertRaises(StateOrderViolationError):
            orch.run_mode_b("随便加一条需求")


if __name__ == "__main__":
    unittest.main()
