"""Dual-Mode CLI for `fde-gateway` / `python3 -m fde_gateway` (v1.2.0-rc1 Hardened)."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from . import __version__
from .agents.output_gatekeeper_agent import normalize_surface_markdown
from .core.guardrails import (
    BlindTestOrchestrator,
    ExplorationSandboxGuard,
    HardGateBlockedError,
    SSOTController,
    StateOrderViolationError,
    _bump_major_version,
    _bump_minor_version,
    compile_isolated_prompt,
    compile_privileged_instructions_only,
    enforce_contract_2_output_gate,
    evaluate_mode_b_blind_test_required,
    lint_prompt_a5,
    run_a2_fidelity_diff_gate,
    scan_materials_for_injection,
    validate_five_slot_package,
)
from .core.models import (
    BlindGap,
    ChangeProposal,
    ExitType,
    FiveSlotPackage,
    GapSeverity,
    HumanSignOff,
    LockedCore,
    MaterialItem,
    ModeAStep,
    MutableDetails,
    OutputRedlineCheck,
    SignOffAction,
    VersionedSSOT,
    parse_blind_gaps,
)
from .providers.mock_providers import SmartRuleBasedProvider
from .runtime.orchestrator import AgentSystemOrchestrator
from .runtime.storage import ProjectStore, identity, ssot_id, stage_candidate, clear_candidate, release_blocker, evaluate_review, merge_assumptions
import hashlib
from .runtime.telemetry import TraceLogger


def _emit(payload: Dict[str, Any], ok: bool = True, strict_exit: bool = False) -> None:
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    if strict_exit and not ok:
        sys.exit(2)


def _read_utf8(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _read_json_obj(path: Path, label: str) -> Dict[str, Any]:
    data = json.loads(_read_utf8(path))
    if not isinstance(data, dict):
        raise ValueError(f"{label} must be a JSON object, got {type(data).__name__}.")
    return data


def _add_common_project_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--project-id", required=True, help="Unique safe project identifier")
    p.add_argument("--workspace", type=Path, default=Path("./.fde_workspace"), help="State & SSOT workspace dir")
    p.add_argument("--strict-exit", action="store_true", help="Exit with code 2 if gate blocks")


def _dispatch(args: argparse.Namespace) -> None:
    if args.cmd == "init-host":
        src = Path(__file__).resolve().parent / "resources" / "host_agent"
        if not src.is_dir():
            raise FileNotFoundError("Bundled host_agent resources not found.")
        target = args.target.absolute()
        files = [(item, item.relative_to(src)) for item in sorted(src.rglob("*.md")) if item.is_file()]
        copied: List[str] = []
        unchanged: List[str] = []
        planned = []
        # Preflight the entire bundle before any write. Existing identical
        # files are idempotent; differing files and symlinks are never replaced.
        # This protects normal installs, not hostile concurrent filesystem edits.
        if target.is_symlink():
            raise FileExistsError("Choose a non-symlink installation target.")
        # Canonicalize the user-selected base (e.g. macOS /var), then
        # reject symlinks and non-directory parents within the bundle.
        target = target.resolve()
        if target.exists() and not target.is_dir():
            raise FileExistsError("Host kit installation target is not a directory.")
        for item, rel in files:
            dest = target / rel
            parents_inside_kit = [parent for parent in dest.parents if parent == target or target in parent.parents]
            if dest.is_symlink() or any(parent.is_symlink() for parent in parents_inside_kit):
                raise FileExistsError(f"Refusing symlink in host kit path: {rel}")
            if any(parent.exists() and not parent.is_dir() for parent in parents_inside_kit):
                raise FileExistsError(f"Host kit parent is not a directory: {rel}")
            if dest.exists():
                if not dest.is_file() or dest.read_bytes() != item.read_bytes():
                    raise FileExistsError(f"Existing host kit file differs: {rel}. Choose a new directory.")
                unchanged.append(str(rel))
            else:
                planned.append((item, rel, dest))
        target.mkdir(parents=True, exist_ok=True)
        for item, rel, dest in planned:
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as fh:
                fh.write(item.read_bytes())
            copied.append(str(rel))
        _emit({"ok": True, "target_dir": str(target), "files_installed": copied, "files_unchanged": unchanged})
        return

    if args.cmd == "lint":
        rep = lint_prompt_a5(_read_utf8(args.file))
        _emit(
            {
                "passed": rep.passed,
                "violations": [
                    {"category": v.category, "matched": v.matched_text, "rule": v.rule}
                    for v in rep.violations
                ],
            },
            ok=rep.passed,
            strict_exit=args.strict_exit,
        )
        return

    if args.cmd == "diff":
        res = run_a2_fidelity_diff_gate(
            _read_utf8(args.raw_file),
            _read_utf8(args.cleaned_file),
            allow_self_repair_drops=args.allow_self_repair_drops,
            include_asr_low_risk_homophones=args.asr_mode,
        )
        _emit(res.__dict__, ok=res.passed, strict_exit=args.strict_exit)
        return

    if args.cmd == "scan-material":
        scan = scan_materials_for_injection(
            [MaterialItem(source_id=args.file.name, content=_read_utf8(args.file))]
        )
        _emit(scan.__dict__, ok=scan.safe_for_non_adversarial, strict_exit=args.strict_exit)
        return

    if args.cmd == "run-mode-a":
        orch = AgentSystemOrchestrator(
            project_id=args.project_id,
            primary_provider=SmartRuleBasedProvider(model_family="local_primary"),
            blind_tester_provider=SmartRuleBasedProvider(model_family="local_heterogeneous_tester"),
            workspace_dir=args.workspace,
        )
        res = orch.run_mode_a(_read_utf8(args.file))
        _emit(
            {
                "status": res.status,
                "heterogeneous_blind_test": res.blind_report.heterogeneous_models,
                "homophones_flagged": res.clean_outcome.audit.homophone_flags,
                "staged_implicit_concerns": res.clean_outcome.audit.staged_implicit_concerns,
                "ssot_version": res.ssot.version if res.ssot else None,
                "decision_cards_count": len(res.blind_report.verdict.current_batch_cards),
                "trace_summary": orch.trace.summary(),
                **res.cache_receipt,
            }
        )
        return

    store = ProjectStore(args.workspace)
    with store.project_lock(args.project_id):
        trace = TraceLogger(log_path=store.audit_log_path(args.project_id))
        state = store.load_session(args.project_id)

        if args.cmd == "sandbox-check":
            guard = ExplorationSandboxGuard()
            guard.turn_count = state.sandbox_turn_count
            dec = guard.inspect_turn(args.message, used_tokens=args.used_tokens, max_window_tokens=args.max_window)
            state.sandbox_turn_count = dec.turn_count
            store.save_session(state)
            trace.record(
                agent_name="HostCLI:SandboxGuard",
                step="a1_sandbox_check",
                status=dec.action,
                latency_ms=0.05,
                details={"turn_count": dec.turn_count, "context_ratio": dec.context_ratio, "reasons": dec.reasons},
            )
            _emit({**asdict(dec), **store.cache_receipt(args.project_id)}, ok=(dec.action == "CONTINUE"), strict_exit=args.strict_exit)
            return

        if args.cmd == "gate-a2":
            raw = _read_utf8(args.raw_file)
            cleaned = _read_utf8(args.cleaned_file)
            audit = run_a2_fidelity_diff_gate(
                raw,
                cleaned,
                allow_self_repair_drops=args.allow_self_repair_drops,
                include_asr_low_risk_homophones=args.asr_mode,
            )

            if args.restart_scope:
                if state.blind_reinspection_rounds < 2 or not args.approver.strip():
                    raise StateOrderViolationError("restart-scope requires a tripped circuit and named human approval")
                state.resolution_log.append({"decision": "RESTART_SCOPE_AFTER_CIRCUIT",
                    "approver": args.approver, "abandoned_candidate_id": state.candidate_id,
                    "unresolved_gaps": state.pending_gaps})
                clear_candidate(state)
                state.escalation_lock_active = store.has_ssot(args.project_id)
                state.blind_pass_for = ""
            if state.draft_kind == "MODE_B":
                raise StateOrderViolationError("please finish the pending Mode B review")
            if state.pending_conflicts and not state.escalation_lock_active:
                raise StateOrderViolationError("resolve frozen conflicts before new input")
            state.clean_receipt = ""
            state.draft_package = None
            state.candidate_id = ""
            state.candidate_ssot = None
            state.draft_kind = ""
            if audit.passed:
                approved = store.load_latest(args.project_id) if store.has_ssot(args.project_id) else None
                state.clean_receipt = identity({"raw": raw, "cleaned": cleaned, "base": ssot_id(approved)})
                state.draft_base_id = ssot_id(approved)
                state.mode_a_step = ModeAStep.CLEANED_AND_ISOLATED.value
                state.staged_implicit_concerns = list(audit.staged_implicit_concerns)
            else:
                state.mode_a_step = ModeAStep.INGESTED.value
                state.blind_pass_for = ""
            store.save_session(state)
            trace.record(
                agent_name="HostCLI:GateA2",
                step="a2_fidelity_diff",
                status="PASS" if audit.passed else "BLOCKED",
                latency_ms=0.1,
                details={
                    "missing_numbers": audit.missing_numbers,
                    "added_numbers": audit.added_numbers,
                    "missing_negations": audit.missing_negations,
                    "added_negations": audit.added_negations,
                    "missing_named_entities": audit.missing_named_entities,
                },
            )
            payload = dict(audit.__dict__)
            payload.update(store.cache_receipt(args.project_id))
            payload["mode_a_step"] = state.mode_a_step
            payload["clean_receipt"] = state.clean_receipt if audit.passed else None
            _emit(payload, ok=audit.passed, strict_exit=args.strict_exit)
            return

        if args.cmd == "gate-a3-a5":
            approved = store.load_latest(args.project_id) if store.has_ssot(args.project_id) else None
            if (state.mode_a_step != ModeAStep.CLEANED_AND_ISOLATED.value
                    or not state.clean_receipt or state.draft_base_id != ssot_id(approved)
                    or (approved is not None and not state.escalation_lock_active)):
                msg = f"档位 A 顺序物理锁拦截：严禁在 gate-a2（信息保真清洗）通过前运行 gate-a3-a5（当前状态={state.mode_a_step}）。"
                trace.record(
                    agent_name="HostCLI:GateA3A5",
                    step="mode_a_order_check",
                    status="ORDER_VIOLATION",
                    latency_ms=0.05,
                    details={"error": msg},
                )
                _emit({"passed": False, "error_type": "STATE_ORDER_VIOLATION", "message": msg}, ok=False, strict_exit=args.strict_exit)
                return

            pkg_data = _read_json_obj(args.package_file, "package-file")
            if pkg_data.get("clean_receipt") != state.clean_receipt:
                raise ValueError("package must reference the current successful A2 clean_receipt")
            pkg = FiveSlotPackage.from_dict(pkg_data)
            for c in state.staged_implicit_concerns:
                if c not in pkg.staged_implicit_concerns:
                    pkg.staged_implicit_concerns.append(c)

            slot_errors = validate_five_slot_package(pkg)
            a5_lint = lint_prompt_a5(compile_privileged_instructions_only(pkg))
            a3_scan = scan_materials_for_injection(pkg.materials)
            compiled_prompt = compile_isolated_prompt(pkg)

            passed = (not slot_errors) and a5_lint.passed
            if passed:
                pkg.p1_default_assumptions_table = []
                state.draft_package = pkg.to_dict()
                version = _bump_major_version(approved.version) if approved else "v1.0"
                mods = ([m.strip() for m in args.locked_modules.split(",") if m.strip()]
                        or (approved.mutable_details.locked_modules if approved else []))
                candidate = VersionedSSOT.from_package(args.project_id, version, pkg, mods,
                                                       approved.changelog if approved else None)
                stage_candidate(state, candidate, "MODE_A_RESCOPE" if approved else "MODE_A_INITIAL", approved)
                state.mode_a_step = ModeAStep.EXCAVATED_AND_LOCKED.value
                store.save_session(state)
                if args.out_prompt:
                    args.out_prompt.parent.mkdir(parents=True, exist_ok=True)
                    args.out_prompt.write_text(compiled_prompt, encoding="utf-8")

            trace.record(
                agent_name="HostCLI:GateA3A5",
                step="a3_a5_compile_gate",
                status="PASS" if passed else "BLOCKED",
                latency_ms=0.1,
                details={
                    "slot_errors": slot_errors,
                    "a5_violations": len(a5_lint.violations),
                    "a3_suspected_injections": len(a3_scan.suspected_injections),
                },
            )
            _emit(
                {
                    "passed": passed,
                    **store.cache_receipt(args.project_id),
                    "candidate_id": state.candidate_id if passed else None,
                    "mode_a_step": state.mode_a_step,
                    "slot_errors": slot_errors,
                    "a5_lint": {
                        "passed": a5_lint.passed,
                        "violations": [asdict(v) for v in a5_lint.violations],
                    },
                    "a3_injection_scan": a3_scan.__dict__,
                    "staged_implicit_concerns_merged": pkg.staged_implicit_concerns,
                    "compiled_prompt_path": str(args.out_prompt) if (passed and args.out_prompt) else None,
                    "compiled_prompt": compiled_prompt if passed else None,
                },
                ok=passed,
                strict_exit=args.strict_exit,
            )
            return

        if args.cmd == "gate-blind":
            approved = store.load_latest(args.project_id) if store.has_ssot(args.project_id) else None
            if state.candidate_id:
                if state.draft_base_id != ssot_id(approved) or not state.candidate_ssot:
                    raise StateOrderViolationError("candidate base is stale")
                candidate = VersionedSSOT.from_dict(state.candidate_ssot)
                expected_id = state.candidate_id
                kind = state.draft_kind
            elif approved is not None and not (state.pending_conflicts or state.escalation_lock_active or state.clean_receipt):
                candidate = approved
                expected_id = ssot_id(approved)
                kind = "MODE_B_VERIFY"
            else:
                raise StateOrderViolationError("no reviewable candidate")
            if kind == "MODE_A_RESCOPE":
                if not (args.rescope_major and state.escalation_lock_active and args.approver.strip()):
                    raise StateOrderViolationError("fresh Mode A rescope and human approver required")
            elif args.rescope_major:
                raise StateOrderViolationError("no authorized escalation scope")
            if kind not in ("MODE_A_RESCOPE",) and (state.pending_conflicts or state.escalation_lock_active):
                raise HardGateBlockedError("frozen state cannot be approved")
            gaps_obj = _read_json_obj(args.gaps_file, "gaps-file")
            if gaps_obj.get("candidate_id") != expected_id:
                raise ValueError("blind report does not match current candidate or approved snapshot")
            gaps = parse_blind_gaps(gaps_obj)
            verdict = evaluate_review(state, gaps, reviewer=gaps_obj.get("reviewer"),
                resolved_gap_ids=gaps_obj.get("resolved_gap_ids"), approver=gaps_obj.get("approver", ""),
                resolution_note=gaps_obj.get("resolution_note", ""), reinspection=args.reinspection,
                routine_next_batch=args.routine_next_batch)
            locked_ssot_version = None
            snapshot_path = None
            blind_mode = {"MODE_A_INITIAL": "MODE_A_INITIAL_LOCK", "MODE_A_RESCOPE": "MODE_A_MAJOR_RESCOPE",
                          "MODE_B": "MODE_B_CANDIDATE_APPROVED", "MODE_B_VERIFY": "MODE_B_BLIND_VERIFIED"}[kind]
            if verdict.status == "PASS":
                if args.locked_modules:
                    requested = [m.strip() for m in args.locked_modules.split(",") if m.strip()]
                    if kind not in ("MODE_A_INITIAL", "MODE_A_RESCOPE"):
                        raise ValueError("locked_modules only valid during Mode A")
                    # This metadata changes scope: must be set when staging, not after reviewing.
                    if requested != candidate.mutable_details.locked_modules:
                        raise ValueError("set locked_modules at gate-a3-a5 before review")
                prior_id = ssot_id(candidate)
                merge_assumptions(candidate, verdict.p1_default_assumptions_table)
                if prior_id != ssot_id(candidate) and kind == "MODE_B_VERIFY":
                    candidate.version = _bump_minor_version(candidate.version)
                if kind == "MODE_A_RESCOPE":
                    candidate.changelog.append({"version": candidate.version, "level": "MAJOR_RESCOPE_MODE_A",
                        "previous_version": approved.version, "approver": args.approver,
                        "candidate_id": expected_id, "cleared_conflicts": list(state.pending_conflicts)})
                    state.pending_conflicts = {}
                    state.escalation_lock_active = False
                state.blind_pass_for = ssot_id(candidate)
                state.resolution_log.append({"reviewer": state.reviewer, "candidate_id": expected_id,
                    "approved_ssot_id": state.blind_pass_for, "decision": "PASS"})
                clear_candidate(state)
                state.mode_a_step = ModeAStep.BLIND_TESTED_AND_DISPATCHED.value
                state.sandbox_turn_count = 0
                path = store.commit(state, candidate)
                snapshot_path = str(path) if path is not None else None
                locked_ssot_version = candidate.version
            else:
                state.blind_pass_for = ""
                store.commit(state)
            trace.record(
                agent_name="HostCLI:GateBlind",
                step="contract3_blind_gate",
                status=verdict.status,
                latency_ms=0.1,
                details={
                    "blind_mode": blind_mode,
                    "reinspection_rounds_used": verdict.reinspection_rounds_used,
                    "current_batch_cards": len(verdict.current_batch_cards),
                    "queued_cards": verdict.queued_cards_count,
                    "exit_b_violations": verdict.exit_b_violations,
                    "locked_ssot_version": locked_ssot_version,
                },
            )
            _emit(
                {
                    "status": verdict.status,
                    "ssot_id": state.blind_pass_for or None,
                    "candidate_id": state.candidate_id or None,
                    "blind_mode": blind_mode,
                    "reinspection_rounds_used": verdict.reinspection_rounds_used,
                    "current_batch_cards": [
                        {
                            "dimension": c.dimension,
                            "exit_type": c.exit_type.value,
                            "forward_copy": c.forward_copy,
                            "gaps": [asdict(g) for g in c.gaps],
                        }
                        for c in verdict.current_batch_cards
                    ],
                    "queued_cards_count": verdict.queued_cards_count,
                    "p1_default_assumptions_table": verdict.p1_default_assumptions_table,
                    "exit_b_violations": verdict.exit_b_violations,
                    "circuit_breaker_message": verdict.circuit_breaker_message,
                    "locked_ssot_version": locked_ssot_version,
                    "snapshot_path": snapshot_path,
                    **store.cache_receipt(args.project_id),
                },
                ok=(verdict.status == "PASS"),
                strict_exit=args.strict_exit,
            )
            return

        if args.cmd == "gate-a7":
            if not store.has_ssot(args.project_id):
                msg = "档位 B 阻断：尚未建立版本化 SSOT，请先完成档位 A。"
                _emit({"status": "ERROR", "error_type": "NO_SSOT", "message": msg}, ok=False, strict_exit=args.strict_exit)
                return

            if state.candidate_id or state.pending_gaps:
                raise HardGateBlockedError("pending review must complete before new incremental changes")
            ssot = store.load_latest(args.project_id)
            ctrl = SSOTController(ssot)
            ctrl._conflict_seq = state.conflict_seq
            ctrl.escalation_lock_active = state.escalation_lock_active
            ctrl.pending_conflicts = ProjectStore.deserialize_pending_conflicts(state.pending_conflicts)

            props_obj = _read_json_obj(args.proposals_file, "proposals-file")
            if not (state.pending_conflicts or state.escalation_lock_active):
                if not state.clean_receipt or state.draft_base_id != ssot_id(ssot) or props_obj.get("clean_receipt") != state.clean_receipt:
                    raise ValueError("Mode B requires the current successful A2 clean_receipt")
            raw_props = props_obj.get("proposals")
            if not isinstance(raw_props, list):
                raise ValueError("`proposals` field in proposals-file must be a list.")
            proposals = [ChangeProposal.from_dict(p, default_source="Host Mode B Increment") for p in raw_props]

            outcome = ctrl.evaluate_incremental_changes(proposals)
            blind_req, blind_reasons = evaluate_mode_b_blind_test_required(
                is_external_release=args.external_release,
                triggered_l2_conflict=len(outcome.conflict_diffs) > 0,
                heterogeneous_source_count=args.source_count,
                is_high_stakes_or_architecture=args.high_stakes,
            )

            snap_path = None
            merged = outcome.decision in ("AUTO_MERGED_L0", "RECEIPT_MERGED_L1")
            state.conflict_seq = ctrl._conflict_seq
            state.escalation_lock_active = ctrl.escalation_lock_active
            state.pending_conflicts = ProjectStore.serialize_pending_conflicts(ctrl.pending_conflicts)
            # A freshly cleaned increment is consumed here, including frozen cases.
            if merged and blind_req:
                base = store.load_latest(args.project_id)
                stage_candidate(state, ctrl.ssot, "MODE_B", base)
                decision = "MODE_B_PENDING_BLIND_TEST"
                store.commit(state)
            elif merged:
                state.clean_receipt = ""
                state.draft_base_id = ""
                state.blind_pass_for = ""
                path = store.commit(state, ctrl.ssot)
                snap_path = str(path) if path is not None else None
                decision = outcome.decision
            else:
                state.clean_receipt = ""
                state.draft_base_id = ""
                state.blind_pass_for = ""
                decision = outcome.decision
                store.commit(state)
            trace.record(
                agent_name="HostCLI:GateA7",
                step="a7_permission_lock_align",
                status=outcome.decision,
                latency_ms=0.1,
                details={
                    "ssot_version": outcome.ssot_version,
                    "permission_lock_overrides": outcome.permission_lock_overrides,
                    "l2_conflicts": len(outcome.conflict_diffs),
                    "escalation_reasons": outcome.escalation_reasons,
                    "deferred_proposals": outcome.deferred_non_conflicting_proposals,
                },
            )
            ok = merged and not blind_req
            _emit(
                {
                    "decision": decision,
                    "candidate_id": state.candidate_id or None,
                    "candidate_version": outcome.ssot_version if state.candidate_id else None,
                    "ssot_id": ssot_id(store.load_latest(args.project_id)),
                    "ssot_version": store.load_latest(args.project_id).version,
                    "receipt_line": outcome.receipt_line,
                    "permission_lock_overrides": outcome.permission_lock_overrides,
                    "escalation_reasons": outcome.escalation_reasons,
                    "deferred_non_conflicting_proposals": outcome.deferred_non_conflicting_proposals,
                    "conflict_diffs_yaml": [d.to_yaml() for d in outcome.conflict_diffs],
                    "conflict_ids": [d.conflict_id for d in outcome.conflict_diffs],
                    "blind_test_mandatory": blind_req,
                    "blind_test_reasons": blind_reasons,
                    "snapshot_path": snap_path,
                    **store.cache_receipt(args.project_id),
                },
                ok=ok,
                strict_exit=args.strict_exit,
            )
            return

        if args.cmd == "signoff":
            if not store.has_ssot(args.project_id):
                _emit({"passed": False, "error_type": "NO_SSOT", "message": "未找到 SSOT。"}, ok=False, strict_exit=args.strict_exit)
                return
            ssot = store.load_latest(args.project_id)
            ctrl = SSOTController(ssot)
            ctrl._conflict_seq = state.conflict_seq
            ctrl.escalation_lock_active = state.escalation_lock_active
            ctrl.pending_conflicts = ProjectStore.deserialize_pending_conflicts(state.pending_conflicts)

            if state.draft_kind == "MODE_B" and state.candidate_ssot is not None:
                ctrl.ssot = VersionedSSOT.from_dict(state.candidate_ssot)
            comp_val = json.loads(args.compromise_json) if args.compromise_json is not None else None
            res = ctrl.apply_human_signoff(
                HumanSignOff(
                    conflict_id=args.conflict_id,
                    action=SignOffAction(args.action),
                    approver=args.approver,
                    compromise_value=comp_val,
                    note=args.note,
                )
            )
            state.escalation_lock_active = ctrl.escalation_lock_active
            state.pending_conflicts = ProjectStore.serialize_pending_conflicts(ctrl.pending_conflicts)
            state.blind_pass_for = ""
            base = store.load_latest(args.project_id)
            state.resolution_log.append({"conflict_id": args.conflict_id, "approver": args.approver,
                 "action": args.action, "note": args.note, "base_id": ssot_id(base)})
            if ssot_id(ctrl.ssot) != ssot_id(base):
                # Multiple accepted conflicts can accumulate only in a single unapproved candidate;
                # prevent partial publication while other conflicts are unresolved.
                stage_candidate(state, ctrl.ssot, "MODE_B", base)
                res["candidate_id"] = state.candidate_id
                res["candidate_version"] = ctrl.ssot.version
            res["new_ssot_version"] = base.version
            res["snapshot_path"] = None
            store.commit(state)
            res.update(store.cache_receipt(args.project_id))
            trace.record(agent_name="HostCLI:SignOff", step="a7_human_signoff", status="SIGNED_OFF", latency_ms=0.05, details=res)
            _emit(res, ok=True, strict_exit=args.strict_exit)
            return

        if args.cmd == "gate-output":
            d = _read_json_obj(args.check_file, "check-file")
            check = OutputRedlineCheck.from_dict(d)
            gate = enforce_contract_2_output_gate(check)
            approved = store.load_latest(args.project_id) if store.has_ssot(args.project_id) else None
            blocker = release_blocker(state, approved)
            if not args.deliverable_file:
                raise ValueError("gate-output requires the reviewed deliverable file")
            reviewed_bytes = args.deliverable_file.read_bytes()
            if (d.get("ssot_id") != ssot_id(approved)
                    or d.get("deliverable_sha256") != hashlib.sha256(reviewed_bytes).hexdigest()
                    or not isinstance(d.get("reviewer"), str) or not d["reviewer"].strip()):
                raise ValueError("output report identity does not match approved snapshot and deliverable")
            gate["ssot_id"] = ssot_id(approved)
            gate["blocked_reason"] = blocker
            gate["release_approved"] = gate["release_approved"] and blocker is None
            if args.deliverable_file and args.strip_markdown_out:
                stripped = normalize_surface_markdown(_read_utf8(args.deliverable_file))
                args.strip_markdown_out.write_text(stripped, encoding="utf-8")
                gate["stripped_markdown_path"] = str(args.strip_markdown_out)
            trace.record(
                agent_name="HostCLI:GateOutput",
                step="contract2_output_gate",
                status="PASS" if gate["release_approved"] else "FAIL",
                latency_ms=0.05,
                details={"failed_redlines": gate["failed_redlines"]},
            )
            gate.update(store.cache_receipt(args.project_id))
            _emit(gate, ok=bool(gate["release_approved"]), strict_exit=args.strict_exit)
            return

        if args.cmd == "verify-audit":
            log_path = store.audit_log_path(args.project_id)
            valid, count, err = TraceLogger.verify_jsonl_file(log_path)
            _emit(
                {
                    "project_id": args.project_id,
                    "audit_log_path": str(log_path),
                    "total_events": count,
                    "hash_chain_valid": valid,
                    "error": err,
                },
                ok=valid,
                strict_exit=args.strict_exit,
            )
            return

        if args.cmd == "status":
            ssot_ver = store.load_latest(args.project_id).version if store.has_ssot(args.project_id) else None
            valid, count, err = TraceLogger.verify_jsonl_file(store.audit_log_path(args.project_id))
            _emit(
                {
                    "project_id": args.project_id,
                    "mode_a_step": state.mode_a_step,
                    "sandbox_turn_count": state.sandbox_turn_count,
                    "ssot_version": ssot_ver,
                    **store.cache_receipt(args.project_id),
                    "ssot_id": ssot_id(store.load_latest(args.project_id)) if ssot_ver else None,
                    "candidate_id": state.candidate_id or None,
                    "candidate": state.candidate_ssot,
                    "blind_ready": release_blocker(state, store.load_latest(args.project_id) if ssot_ver else None) is None,
                    "pending_gap_ids": [g["gap_id"] for g in state.pending_gaps],
                    "ssot_history_versions": store.list_versions(args.project_id),
                    "escalation_lock_active": state.escalation_lock_active,
                    "pending_frozen_conflicts": list(state.pending_conflicts.keys()),
                    "audit_events": count,
                    "audit_hash_chain_valid": valid,
                    "audit_error": err,
                },
                ok=valid,
                strict_exit=args.strict_exit,
            )
            return


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="fde-gateway",
        description=f"FDE Layer-1 Dual-Mode Multi-Agent Gateway & Deterministic Gatekeeper v{__version__}",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init-host", help="Install bundled host kit without overwriting existing files")
    p_init.add_argument("--target", type=Path, default=Path("./host_agent"), help="Destination; use a new directory if an existing file differs")

    p_lint = sub.add_parser("lint", help="Run A5 prompt hygiene lint on a file")
    p_lint.add_argument("file", type=Path)
    p_lint.add_argument("--strict-exit", action="store_true")

    p_diff = sub.add_parser("diff", help="Run A2 multiset fidelity diff between raw and cleaned files")
    p_diff.add_argument("raw_file", type=Path)
    p_diff.add_argument("cleaned_file", type=Path)
    p_diff.add_argument("--allow-self-repair-drops", action="store_true")
    p_diff.add_argument("--asr-mode", action="store_true")
    p_diff.add_argument("--strict-exit", action="store_true")

    p_scan = sub.add_parser("scan-material", help="Scan external material for A3 indirect prompt injection")
    p_scan.add_argument("file", type=Path)
    p_scan.add_argument("--strict-exit", action="store_true")

    p_sb = sub.add_parser("sandbox-check", help="A1 Exploration Sandbox hard exit guard")
    _add_common_project_args(p_sb)
    p_sb.add_argument("--message", required=True)
    p_sb.add_argument("--used-tokens", type=int, default=0)
    p_sb.add_argument("--max-window", type=int, default=128_000)

    p_a2 = sub.add_parser("gate-a2", help="Mode A/B Step 2: A2 polarity-safe fidelity diff + homophone freeze + staging")
    _add_common_project_args(p_a2)
    p_a2.add_argument("--raw-file", type=Path, required=True)
    p_a2.add_argument("--cleaned-file", type=Path, required=True)
    p_a2.add_argument("--allow-self-repair-drops", action="store_true")
    p_a2.add_argument("--asr-mode", action="store_true")
    p_a2.add_argument("--restart-scope", action="store_true")
    p_a2.add_argument("--approver", default="")

    p_a35 = sub.add_parser("gate-a3-a5", help="Mode A Step 3: Order lock, 5-Slot check, A3 scan, A5 lint, compile prompt")
    _add_common_project_args(p_a35)
    p_a35.add_argument("--package-file", type=Path, required=True)
    p_a35.add_argument("--out-prompt", type=Path, default=None)
    p_a35.add_argument("--locked-modules", default="")

    p_blind = sub.add_parser("gate-blind", help="Contract 1+3 blind gate (Mode A lock, Mode B verify, or --rescope-major)")
    _add_common_project_args(p_blind)
    p_blind.add_argument("--gaps-file", type=Path, required=True)
    p_blind.add_argument("--locked-modules", default="")
    p_blind.add_argument("--reinspection", action="store_true")
    p_blind.add_argument("--routine-next-batch", action="store_true")
    p_blind.add_argument("--approver", default="")
    p_blind.add_argument("--rescope-major", action="store_true", help="Explicitly re-scope SSOT to next major version (e.g. v2.0) after escalation")

    p_a7 = sub.add_parser("gate-a7", help="Mode B Step 3: A7 Permission Lock + Active Freeze Guard + Escalation + 6-field YAML")
    _add_common_project_args(p_a7)
    p_a7.add_argument("--proposals-file", type=Path, required=True)
    p_a7.add_argument("--external-release", action="store_true")
    p_a7.add_argument("--source-count", type=int, default=1)
    p_a7.add_argument("--high-stakes", action="store_true")

    p_sign = sub.add_parser("signoff", help="Apply explicit HumanSignOff to unfreeze A7 conflict")
    _add_common_project_args(p_sign)
    p_sign.add_argument("--conflict-id", required=True)
    p_sign.add_argument("--action", choices=["A_keep_old", "B_adopt_new", "C_compromise"], required=True)
    p_sign.add_argument("--approver", required=True)
    p_sign.add_argument("--compromise-json", default=None)
    p_sign.add_argument("--note", default="")

    p_out = sub.add_parser("gate-output", help="Contract 2: Enforce 4 binary output redlines")
    _add_common_project_args(p_out)
    p_out.add_argument("--check-file", type=Path, required=True)
    p_out.add_argument("--deliverable-file", type=Path, default=None)
    p_out.add_argument("--strip-markdown-out", type=Path, default=None)

    p_audit = sub.add_parser("verify-audit", help="Cryptographically verify SHA-256 hash chain")
    _add_common_project_args(p_audit)

    p_status = sub.add_parser("status", help="Inspect current SSOT version, step, and freeze queue")
    _add_common_project_args(p_status)

    p_demo = sub.add_parser("run-mode-a", help="Run standalone offline 5-agent Mode A pipeline")
    p_demo.add_argument("file", type=Path)
    p_demo.add_argument("--project-id", default="cli_project")
    p_demo.add_argument("--workspace", type=Path, default=Path("./.fde_workspace"))

    args = parser.parse_args()
    try:
        _dispatch(args)
    except (
        FileNotFoundError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        KeyError,
        ValueError,
        TypeError,
        HardGateBlockedError,
        StateOrderViolationError,
        OSError,
        RuntimeError,
    ) as exc:
        print(
            json.dumps(
                {"ok": False, "error_type": type(exc).__name__, "message": str(exc)},
                ensure_ascii=False,
                indent=2,
            )
        )
        sys.exit(2)


if __name__ == "__main__":
    main()
