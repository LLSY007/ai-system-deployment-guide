"""RC2 normal business lifecycle checks with local simulation only."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fde_gateway import AgentSystemOrchestrator, SmartRuleBasedProvider
from fde_gateway.__main__ import main
from fde_gateway.core.models import FiveSlotPackage, MaterialItem, HumanSignOff, SignOffAction
from fde_gateway.core.guardrails import HardGateBlockedError, StateOrderViolationError
from fde_gateway.runtime.storage import ProjectStore, release_blocker, ssot_id


class RC2StateTests(unittest.TestCase):
    def test_sdk_failed_review_preserves_approved_and_restart(self):
        with TemporaryDirectory() as d:
            primary = SmartRuleBasedProvider(model_family="writer")
            reviewer = SmartRuleBasedProvider(model_family="reviewer")
            orch = AgentSystemOrchestrator("meeting", primary, reviewer, Path(d))
            r = orch.run_mode_a("编制会务简报，面向内部团队用于提交会务报告。")
            self.assertEqual(r.status, "LOCKED_READY_FOR_DISPATCH")
            old = r.ssot.to_dict()
            b = orch.run_mode_b("补充验收项：跨部门参会人数需由会务组复核。", is_external_release=True)
            self.assertEqual(b.status, "MODE_B_HALTED_BLIND_TEST")
            self.assertEqual(orch.ssot_controller.ssot.to_dict(), old)
            self.assertEqual(orch.store.load_latest("meeting").to_dict(), old)
            restored = AgentSystemOrchestrator("meeting", primary, reviewer, Path(d))
            self.assertEqual(restored.ssot_controller.ssot.to_dict(), old)
            self.assertTrue(restored.store.load_session("meeting").candidate_id)
            self.assertEqual(restored.store.list_versions("meeting"), ["v1.0"])
            with self.assertRaises(HardGateBlockedError):
                restored.verify_deliverable("登记数据已经复核。")

    def test_sdk_l0_revision_immutable_and_restart(self):
        with TemporaryDirectory() as d:
            primary = SmartRuleBasedProvider(model_family="writer")
            reviewer = SmartRuleBasedProvider(model_family="reviewer")
            o = AgentSystemOrchestrator("meeting", primary, reviewer, Path(d))
            r = o.run_mode_a("编制会务简报，面向内部团队用于提交会务报告。")
            old = r.ssot.to_dict()
            b = o.run_mode_b("补充验收项：应说明统计口径。")
            self.assertEqual(b.status, "AUTO_MERGED_L0")
            self.assertEqual(o.store.load_version("meeting", "v1.0").to_dict(), old)
            self.assertEqual(o.store.load_latest("meeting").version, "v1.1")
            self.assertIn("通过四条二元输出红线", o.store.load_latest("meeting").mutable_details.acceptance_criteria)
            with self.assertRaises(StateOrderViolationError):
                o.run_mode_a("编制第二版会务简报，面向内部团队用于提交会务报告。")
            # Derived cache loss is recovered from the canonical commit on next open.
            p = o.store.project_dir("meeting") / "project_spec_latest.json"
            p.unlink()
            restored = AgentSystemOrchestrator("meeting", primary, reviewer, Path(d))
            self.assertEqual(restored.ssot_controller.ssot.version, "v1.1")
            self.assertTrue(p.exists())

    def test_cli_normal_bound_release_and_reinspection(self):
        with TemporaryDirectory() as d:
            d = Path(d); ws = d / "ws"
            def write(name, obj):
                p = d / name
                p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
                return str(p)
            def cli(cmd, *args):
                argv = ["fde-gateway", cmd, "--workspace", str(ws), "--project-id", "meeting", *args]
                out = io.StringIO()
                with patch("sys.argv", argv), contextlib.redirect_stdout(out):
                    main()
                return json.loads(out.getvalue())

            raw = d / "raw.txt"
            raw.write_text("统计现场到会人数，提交给会议主持人。", encoding="utf-8")
            policy = "人数未知只标记待采集，不主动询问参会者。"
            p = FiveSlotPackage("v1.0","统计到会人数","中文简报","会议主持人","复核会务记录",
                               [MaterialItem("登记表","登记表有20行")],[],["列明统计日期"],
                               ["不公布姓名"],["不追加调研"],["展示合计与口径"],policy)
            a2 = cli("gate-a2","--raw-file",str(raw),"--cleaned-file",str(raw))
            self.assertTrue(a2["passed"])
            candidate = cli("gate-a3-a5","--package-file",write("package.json",{**p.to_dict(),"clean_receipt":a2["clean_receipt"]}),
                            "--locked-modules","count,check")["candidate_id"]
            fail = cli("gate-blind","--gaps-file",write("gaps.json",{
               "candidate_id": candidate,"reviewer":"local-demo",
               "gaps":[{"gap_id":"date", "severity":"P0","dimension":"口径","description":"确认登记时间"}]}))
            self.assertEqual(fail["status"],"FAIL_HALT_AND_ASK")
            ok = cli("gate-blind","--reinspection","--gaps-file",write("review.json",{
               "candidate_id":candidate,"reviewer":"local-demo","approver":"synthetic human",
               "resolved_gap_ids":["date"],"resolution_note":"已核实登记日期","gaps":[]}))
            self.assertEqual(ok["status"],"PASS")
            approved = ProjectStore(ws).load_latest("meeting")
            self.assertEqual(approved.to_five_slot_package().unknown_handling_policy,policy)
            doc = d / "deliverable.txt"
            doc.write_text("登记表有20行，仅报告已知登记记录。", encoding="utf-8")
            check = {"ssot_id":ok["ssot_id"],"reviewer":"local-demo","deliverable_sha256":hashlib.sha256(doc.read_bytes()).hexdigest(),
                "redline_1_complete_closure":True,"redline_2_transparent_evidence":True,
                "redline_3_honest_boundaries":True,"redline_4_actionable_low_rework":True}
            final = cli("gate-output","--check-file",write("check.json",check),"--deliverable-file",str(doc))
            self.assertTrue(final["release_approved"])


if __name__ == "__main__":
    unittest.main()
