"""Synthetic Host CLI workflow, not a real host/model or human-review integration."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        ws = d / ".fde_workspace"
        pid = "host_demo"

        def cli(cmd, *args, expected_code=0):
            proc = subprocess.run(
                [sys.executable, "-m", "fde_gateway", cmd, "--project-id", pid,
                 "--workspace", str(ws), "--strict-exit", *args],
                cwd=REPO_ROOT, capture_output=True, text=True, check=False,
            )
            if proc.returncode != expected_code:
                raise RuntimeError(f"{cmd}: rc={proc.returncode}, {proc.stdout}, {proc.stderr}")
            return json.loads(proc.stdout)

        def write_json(name, value):
            path = d / name
            path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
            return str(path)

        def clean(text):
            raw = d / "raw.txt"
            cleaned = d / "cleaned.txt"
            raw.write_text(text, encoding="utf-8")
            cleaned.write_text(text, encoding="utf-8")
            result = cli("gate-a2", "--raw-file", str(raw), "--cleaned-file", str(cleaned))
            assert result["passed"] and result["clean_receipt"]
            print("A2: structural check passed on identical synthetic input.")
            return result["clean_receipt"]

        def review(review_id):
            return cli("gate-blind", "--gaps-file", write_json("gaps.json", {
                "candidate_id": review_id,
                "reviewer": "synthetic-fixture-reviewer",
                "gaps": [],
            }))

        clean_receipt = clean("构建资料问答原型，面向内部评审团队用于项目立项交付，预算不超过3.8万，截止2026年12月31日，严禁编造资料。")
        pkg = {
            "input_package_version": "v1.0",
            "clean_receipt": clean_receipt,
            "slot_1_goal_and_deliverable": {"core_goal": "资料问答原型", "deliverable_format": "Python 规则树"},
            "slot_2_audience_and_purpose": {"target_audience": "内部评审团队", "decision_or_usage_context": "立项评审"},
            "slot_3_facts_and_materials": {"materials": [{"source_id": "synthetic", "content": "测试材料：共有3个主题。"}], "staged_implicit_concerns": []},
            "slot_4_constraints_and_redlines": {
                "must_satisfy": ["覆盖核心主题"], "strictly_prohibited": ["严禁编造资料"],
                "stop_loss_limits": ["预算不超过3.8万", "截止2026年12月31日"]},
            "slot_5_acceptance_and_unknowns": {"acceptance_criteria": ["逐项记录是否覆盖"], "unknown_handling_policy": "缺项标未说明"},
        }
        a35 = cli("gate-a3-a5", "--package-file", write_json("pkg.json", pkg),
                  "--out-prompt", str(d / "compiled_prompt.txt"), "--locked-modules", "cleaner,rule_tree,eval")
        assert a35["passed"] and a35["candidate_id"]
        print("A3/A5: candidate staged (not approved).")
        bl = review(a35["candidate_id"])
        assert bl["status"] == "PASS"
        print(f"Fixture review: {bl['status']} | approved {bl['locked_ssot_version']}")

        clean_receipt = clean("范围调整为覆盖全部主题。")
        props = {"clean_receipt": clean_receipt, "proposals": [{
            "target_field": "locked_core.must_satisfy", "new_value": ["覆盖全部主题"],
            "source": "synthetic change request", "verbatim_quote": "范围调整为覆盖全部主题。",
            "is_explicit_override": True, "llm_suggested_level": "Level-2-Hard",
            "impacted_modules": ["rule_tree"],
        }]}
        frozen = cli("gate-a7", "--proposals-file", write_json("props.json", props), expected_code=2)
        assert frozen["decision"] == "FROZEN_L2_CONFLICT"
        print("A7: expected pause for a core requirement decision.")
        sign = cli("signoff", "--conflict-id", frozen["conflict_ids"][0], "--action", "A_keep_old",
                   "--approver", "synthetic-fixture-approver", "--note", "fixture: keep original scope")
        status = cli("status")
        reviewed = review(sign.get("candidate_id") or status["ssot_id"])
        assert reviewed["status"] == "PASS"
        final_status = cli("status")
        assert final_status["blind_ready"]
        assert not final_status["pending_frozen_conflicts"]
        assert not final_status["escalation_lock_active"]
        audit = cli("verify-audit")
        assert audit["hash_chain_valid"]
        print(f"State after simulated decision and review: {final_status['ssot_version']}, audit {audit['total_events']} entries.")
        print("Host gate simulation complete. No genuine human sign-off, desktop host, model review or live API was used.")


if __name__ == "__main__":
    main()
