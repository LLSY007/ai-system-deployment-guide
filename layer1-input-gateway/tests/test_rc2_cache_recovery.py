"""Local, synthetic I/O fault after the authority commit; no external model calls."""
from pathlib import Path
import contextlib
import io
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from fde_gateway import AgentSystemOrchestrator, SmartRuleBasedProvider
from fde_gateway.runtime.storage import ProjectStore
from fde_gateway.__main__ import main
from fde_gateway.core.models import FiveSlotPackage


class TestRC2CacheRecovery(unittest.TestCase):
    def test_persistent_export_failure_does_not_hide_committed_revision(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            primary = SmartRuleBasedProvider(model_family="writer")
            reviewer = SmartRuleBasedProvider(model_family="reviewer")
            orch = AgentSystemOrchestrator("meeting", primary, reviewer, root)
            r = orch.run_mode_a("编制会务简报，面向内部团队用于提交会务报告。")
            original = r.ssot.to_dict()
            writer = ProjectStore._atomic_write

            def fail_derivative(path, data):
                if path.name == "project_spec_v1.1.json":
                    raise OSError("synthetic derivative write failure")
                return writer(path, data)

            expected = root / "meeting" / "project_spec_v1.1.json"
            # Failure persists for every retry during reload / independent reads.
            with patch.object(ProjectStore, "_atomic_write", staticmethod(fail_derivative)):
                b = orch.run_mode_b("补充验收项：应说明统计口径。")
                self.assertEqual(b.status, "AUTO_MERGED_L0")
                self.assertEqual(b.arbitration.alignment.ssot_version, "v1.1")
                self.assertEqual(b.cache_receipt["cache_status"], "REPAIR_PENDING")
                self.assertEqual(b.cache_receipt["cache_error"], "OSError")
                self.assertTrue(Path(b.cache_receipt["authoritative_commit_path"]).exists())
                self.assertIsNone(b.snapshot_path)
                self.assertFalse(expected.exists())
                self.assertEqual(orch.ssot_controller.ssot.version, "v1.1")
                # A restarted SDK and a separate store both see the committed state.
                restored = AgentSystemOrchestrator("meeting", primary, reviewer, root)
                self.assertEqual(restored.ssot_controller.ssot.version, "v1.1")
                reader = ProjectStore(root)
                self.assertEqual(reader.load_latest("meeting").version, "v1.1")
                self.assertEqual(reader.load_version("meeting", "v1.0").to_dict(), original)
                self.assertEqual(reader.list_versions("meeting"), ["v1.0", "v1.1"])
                self.assertEqual(reader.cache_receipt("meeting")["cache_status"], "REPAIR_PENDING")
                self.assertFalse(expected.exists())

            # Recovery is cache synchronization, never a second business commit.
            reader = ProjectStore(root)
            self.assertEqual(reader.load_latest("meeting").version, "v1.1")
            self.assertEqual(reader.cache_receipt("meeting")["cache_status"], "SYNCED")
            self.assertTrue(expected.exists())
            self.assertEqual(reader.list_versions("meeting"), ["v1.0", "v1.1"])

    def test_cli_committed_pass_reports_unavailable_snapshot(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            ws = root / "workspace"
            def cli(command, *args):
                output = io.StringIO()
                argv = ["fde-gateway", command, "--workspace", str(ws), "--project-id", "meeting", *args]
                with patch("sys.argv", argv), contextlib.redirect_stdout(output):
                    main()
                return json.loads(output.getvalue())
            def write(name, data):
                path = root / name
                path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                return str(path)
            raw = root / "raw.txt"
            raw.write_text("编制会务简报，汇总到会登记记录。", encoding="utf-8")
            a2 = cli("gate-a2", "--raw-file", str(raw), "--cleaned-file", str(raw))
            pkg = FiveSlotPackage("v1.0", "汇总到会登记记录", "一页简报", "主持人", "核对登记表",
                                  must_satisfy=["报告统计口径"], strictly_prohibited=["不公布姓名"],
                                  stop_loss_limits=["不追加调研"], acceptance_criteria=["列明合计"])
            draft = cli("gate-a3-a5", "--package-file", write("pkg.json", {**pkg.to_dict(), "clean_receipt": a2["clean_receipt"]}))
            writer = ProjectStore._atomic_write
            def fail_derivative(path, data):
                if path.name == "project_spec_v1.0.json":
                    raise OSError("synthetic derivative write failure")
                return writer(path, data)
            with patch.object(ProjectStore, "_atomic_write", staticmethod(fail_derivative)):
                response = cli("gate-blind", "--gaps-file", write("gaps.json", {
                    "candidate_id": draft["candidate_id"], "gaps": [], "reviewer": "local-fixture"}))
                self.assertEqual(response["status"], "PASS")
                self.assertEqual(response["locked_ssot_version"], "v1.0")
                self.assertIsNone(response["snapshot_path"])
                self.assertEqual(response["cache_status"], "REPAIR_PENDING")
                status = cli("status")
                self.assertEqual(status["ssot_version"], "v1.0")
                self.assertEqual(status["cache_status"], "REPAIR_PENDING")
            status = cli("status")
            self.assertEqual(status["ssot_version"], "v1.0")
            self.assertEqual(status["cache_status"], "SYNCED")
            self.assertEqual(status["ssot_history_versions"], ["v1.0"])


if __name__ == "__main__":
    unittest.main()
