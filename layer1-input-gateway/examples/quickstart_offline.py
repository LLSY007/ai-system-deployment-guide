"""Synthetic SDK lifecycle using only local rule-based fixtures, not a real review."""

from pathlib import Path
import tempfile

from fde_gateway import (
    AgentSystemOrchestrator,
    HumanSignOff,
    MaterialItem,
    SignOffAction,
    SmartRuleBasedProvider,
)


def main() -> None:
    print("Offline simulation: no live model or genuine human approval.")
    with tempfile.TemporaryDirectory() as td:
        orch = AgentSystemOrchestrator(
            project_id="demo_heor_system",
            primary_provider=SmartRuleBasedProvider(model_name="primary-v1", model_family="family_a"),
            blind_tester_provider=SmartRuleBasedProvider(model_name="blind-tester-v1", model_family="family_b"),
            workspace_dir=Path(td),
        )

        print("1) Exploration Sandbox Check:")
        sb = orch.run_sandbox_turn("脑暴差不多了，现在直接帮我写正式稿吧")
        print(f"   -> {sb.action}: {sb.reasons[0]}")

        print("\n2) Mode A Full Scoping (5-Agent Pipeline + Heterogeneous Blind Test):")
        raw_voice = (
            "嗯那个构建医保合规问答原型，面向内部评审团队用于项目立项交付，"
            "预算不要超过三万八，截止2026年12月31日，先交定金，严禁编造条款，我怕合规那边卡流程。"
        )
        res_a = orch.run_mode_a(
            raw_voice,
            extra_materials=[MaterialItem(source_id="bj_policy", content="模拟材料：假设示例比例为 70%，非真实政策。")],
            locked_modules=["cleaner", "rule_engine", "evaluator", "ui"],
        )
        if res_a.ssot is None:
            raise RuntimeError(f"Fixture scoping did not lock a specification: {res_a.status}")
        print(f"   -> Status: {res_a.status} | SSOT: {res_a.ssot.version} | Mock family labels differ: {res_a.blind_report.heterogeneous_models}")
        print(f"   -> Homophones Frozen: {[h['freeze_tag'] for h in res_a.clean_outcome.audit.homophone_flags]}")
        print(f"   -> Staged Implicit Concerns: {res_a.clean_outcome.audit.staged_implicit_concerns}")

        print("\n3) Mode B Incremental Conflict (A7 Freeze + 6-Field YAML Conflict Diff):")
        res_b = orch.run_mode_b("时间紧，先只覆盖 5 篇条款交差")
        print(f"   -> Decision: {res_b.status} | Blind Test Mandatory: {res_b.blind_test_mandatory}")
        diff = res_b.arbitration.alignment.conflict_diffs[0]
        print(diff.to_yaml())

        print("\n4) Human Sign-Off -> Unfreeze & Audit Trail Verification:")
        sign = orch.submit_human_signoff(
            HumanSignOff(
                conflict_id=diff.conflict_id,
                action=SignOffAction.KEEP_OLD,
                approver="synthetic-fixture-approver",
                note="守住全量合规红线",
            )
        )
        print(f"   -> {sign['summary']}")
        print(f"   -> Fixture review status: {sign.get('blind_status', 'not reported')}")
        print(f"   -> Telemetry Summary: {orch.trace.summary()}")


if __name__ == "__main__":
    main()
