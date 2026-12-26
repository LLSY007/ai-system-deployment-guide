"""AgentSystemOrchestrator: End-to-End Multi-Agent Runtime (v1.2.0-rc1 — Closed-Loop Mode B Blind Test)."""

from __future__ import annotations

from dataclasses import dataclass, field
from copy import deepcopy
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from ..agents.blind_tester_agent import BlindAuditReport, ZeroContextBlindTesterAgent
from ..agents.cleaner_agent import CleanOutcome, FidelityCleanerAgent
from ..agents.conflict_arbiter_agent import ArbitrationOutcome, SSOTConflictArbiterAgent
from ..agents.output_gatekeeper_agent import DeliverableGateReport, OutputGatekeeperAgent
from ..agents.scoper_agent import RequirementScoperAgent, ScopeOutcome
from ..core.guardrails import (
    ExplorationSandboxGuard,
    IsolationScanResult,
    SSOTController,
    SandboxDecision,
    StateOrderViolationError,
    HardGateBlockedError,
    _bump_major_version,
    _bump_minor_version,
    compile_isolated_prompt,
    evaluate_mode_b_blind_test_required,
    scan_materials_for_injection,
)
from ..core.models import (
    HumanSignOff,
    LockedCore,
    MaterialItem,
    MutableDetails,
    VersionedSSOT,
)
from ..providers.base import LLMProvider
from .storage import (ProjectStore, HostSessionState, validate_project_id, ssot_id,
                      identity, stage_candidate, clear_candidate, release_blocker, evaluate_review, merge_assumptions)
from .telemetry import TraceLogger


@dataclass
class ModeAResult:
    status: str
    clean_outcome: CleanOutcome
    scope_outcome: ScopeOutcome
    blind_report: BlindAuditReport
    injection_scan: IsolationScanResult
    ssot: Optional[VersionedSSOT] = None
    compiled_prompt: Optional[str] = None
    snapshot_path: Optional[Path] = None
    cache_receipt: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModeBResult:
    status: str
    clean_outcome: CleanOutcome
    arbitration: ArbitrationOutcome
    blind_test_mandatory: bool
    blind_test_reasons: List[str] = field(default_factory=list)
    blind_report: Optional[BlindAuditReport] = None
    snapshot_path: Optional[Path] = None
    cache_receipt: Dict[str, Any] = field(default_factory=dict)


class AgentSystemOrchestrator:
    def __init__(
        self,
        project_id: str,
        primary_provider: LLMProvider,
        blind_tester_provider: Optional[LLMProvider] = None,
        workspace_dir: Optional[Path] = None,
    ) -> None:
        self.project_id = validate_project_id(project_id)
        self.primary_provider = primary_provider
        self.blind_tester_provider = blind_tester_provider or primary_provider

        self.store = ProjectStore(workspace_dir) if workspace_dir else None
        log_path = self.store.audit_log_path(self.project_id) if self.store else None
        self.trace = TraceLogger(log_path=log_path)

        self.sandbox = ExplorationSandboxGuard()
        self.ssot_controller: Optional[SSOTController] = None
        self._state = HostSessionState(self.project_id)
        self._approved: Optional[VersionedSSOT] = None
        if self.store:
            with self.store.project_lock(self.project_id):
                self._reload()


        self.cleaner = FidelityCleanerAgent(primary_provider, trace=self.trace)
        self.scoper = RequirementScoperAgent(primary_provider, trace=self.trace)
        self.blind_tester = ZeroContextBlindTesterAgent(
            tester_provider=self.blind_tester_provider,
            primary_model_family=primary_provider.model_family,
            trace=self.trace,
        )
        self.arbiter = SSOTConflictArbiterAgent(primary_provider, trace=self.trace)
        self.output_gatekeeper = OutputGatekeeperAgent(self.blind_tester_provider, trace=self.trace)

    def run_sandbox_turn(
        self,
        user_message: str,
        used_tokens: int = 0,
        max_window_tokens: int = 128_000,
    ) -> SandboxDecision:
        dec = self.sandbox.inspect_turn(
            user_message=user_message,
            used_tokens=used_tokens,
            max_window_tokens=max_window_tokens,
        )
        self.trace.record(
            agent_name="ExplorationSandboxGuard",
            step="a1_sandbox_inspect",
            status=dec.action,
            latency_ms=0.05,
            details={"turn": dec.turn_count, "context_ratio": dec.context_ratio, "reasons": dec.reasons},
        )
        return dec

    def _controller(self, ssot: VersionedSSOT) -> SSOTController:
        ctrl = SSOTController(deepcopy(ssot))
        ctrl.pending_conflicts = ProjectStore.deserialize_pending_conflicts(self._state.pending_conflicts)
        ctrl._conflict_seq = self._state.conflict_seq
        ctrl.escalation_lock_active = self._state.escalation_lock_active
        return ctrl

    def _reload(self) -> None:
        if self.store:
            self._state = self.store.load_session(self.project_id)
            self._approved = self.store.load_latest(self.project_id) if self.store.has_ssot(self.project_id) else None
        self.ssot_controller = self._controller(self._approved) if self._approved else None

    @contextmanager
    def _transaction(self):
        from contextlib import nullcontext
        with (self.store.project_lock(self.project_id) if self.store else nullcontext()):
            self._reload()
            checkpoint = deepcopy(self._state), deepcopy(self._approved)
            try:
                yield
            except BaseException:
                self._state, self._approved = checkpoint
                self._reload()
                raise

    def _commit(self, approved: Optional[VersionedSSOT] = None) -> Optional[Path]:
        path = self.store.commit(self._state, approved) if self.store else None
        if approved is not None:
            self._approved = deepcopy(approved)
        self.ssot_controller = self._controller(self._approved) if self._approved else None
        return path

    def _cache_receipt(self) -> Dict[str, Any]:
        if self.store:
            return self.store.cache_receipt(self.project_id)
        return {"cache_status": "IN_MEMORY", "cache_error": None, "authoritative_commit_path": None}

    def _save_controller(self, ctrl: SSOTController) -> None:
        self._state.conflict_seq = ctrl._conflict_seq
        self._state.escalation_lock_active = ctrl.escalation_lock_active
        self._state.pending_conflicts = ProjectStore.serialize_pending_conflicts(ctrl.pending_conflicts)

    def _blind(self, candidate: VersionedSSOT, *, approver: str = "",
               resolved_gap_ids: Optional[List[str]] = None, resolution_note: str = "",
               reinspection: bool = False, routine_next_batch: bool = False) -> BlindAuditReport:
        rep = self.blind_tester.run(candidate.to_five_slot_package())
        rep.verdict = evaluate_review(self._state, rep.gaps, reviewer=self.blind_tester_provider.model_family,
                                       resolved_gap_ids=resolved_gap_ids, approver=approver,
                                       resolution_note=resolution_note, reinspection=reinspection,
                                       routine_next_batch=routine_next_batch)
        return rep

    def _accept_reviewed(self, candidate: VersionedSSOT, report: BlindAuditReport) -> Optional[Path]:
        merge_assumptions(candidate, report.verdict.p1_default_assumptions_table)
        if self._approved and candidate.version == self._approved.version and ssot_id(candidate) != ssot_id(self._approved):
            candidate.version = _bump_minor_version(candidate.version)
        self._state.blind_pass_for = ssot_id(candidate)
        self._state.resolution_log.append({"candidate_id": self._state.candidate_id or ssot_id(candidate),
                  "approved_ssot_id": self._state.blind_pass_for, "reviewer": self._state.reviewer, "decision": "PASS"})
        clear_candidate(self._state)
        self._state.mode_a_step = "4_BLIND_TESTED_AND_DISPATCHED"
        return self._commit(candidate)

    def run_mode_a(self, raw_input: str, *, extra_materials: Optional[List[MaterialItem]] = None,
                   locked_modules: Optional[List[str]] = None, allow_self_repair_drops: bool = False,
                   is_reinspection_after_human_answer: bool = False, is_routine_next_batch: bool = False,
                   rescope_major: bool = False, approver: str = "", restart_scope: bool = False,
                   resolved_gap_ids: Optional[List[str]] = None, resolution_note: str = "") -> ModeAResult:
        with self._transaction():
            approved = self._approved
            if restart_scope:
                if self._state.blind_reinspection_rounds < 2 or not approver.strip():
                    raise StateOrderViolationError("restart_scope requires tripped circuit and named human approval")
                self._state.resolution_log.append({"decision": "RESTART_SCOPE_AFTER_CIRCUIT", "approver": approver,
                      "abandoned_candidate_id": self._state.candidate_id, "unresolved_gaps": self._state.pending_gaps})
                clear_candidate(self._state)
                self._state.escalation_lock_active = approved is not None
                self._state.blind_pass_for = ""
            if approved and not (rescope_major and approver.strip() and self._state.escalation_lock_active):
                raise StateOrderViolationError("existing project requires explicit authorized major rescope")
            if rescope_major and not approved:
                raise StateOrderViolationError("no baseline to rescope")
            if self._state.draft_kind == "MODE_B":
                raise StateOrderViolationError("pending Mode B review must be completed")
            clean_out = self.cleaner.run(raw_input, allow_self_repair_drops=allow_self_repair_drops)
            scope_out = self.scoper.run(cleaned_text=clean_out.cleaned_text,
                    staged_concerns=clean_out.audit.staged_implicit_concerns, extra_materials=extra_materials)
            inj_scan = scan_materials_for_injection(scope_out.package.materials)
            self.trace.record(agent_name="A3IsolationScanner", step="a3_injection_scan",
                    status="SAFE" if inj_scan.safe_for_non_adversarial else "QUARANTINED_INJECTION",
                    latency_ms=0.05, details={"suspected_injections": inj_scan.suspected_injections})
            pkg = scope_out.package
            pkg.p1_default_assumptions_table = []
            version = _bump_major_version(approved.version) if approved else "v1.0"
            candidate = VersionedSSOT.from_package(self.project_id, version, pkg,
                       locked_modules if locked_modules is not None else (approved.mutable_details.locked_modules if approved else []),
                       approved.changelog if approved else None)
            self._state.clean_receipt = identity({"raw": raw_input, "cleaned": clean_out.cleaned_text, "base": ssot_id(approved)})
            self._state.draft_package = pkg.to_dict()
            stage_candidate(self._state, candidate, "MODE_A_RESCOPE" if approved else "MODE_A_INITIAL", approved)
            self._state.mode_a_step = "3_EXCAVATED_AND_LOCKED"
            rep = self._blind(candidate, approver=approver, resolved_gap_ids=resolved_gap_ids,
                              resolution_note=resolution_note, reinspection=is_reinspection_after_human_answer,
                              routine_next_batch=is_routine_next_batch)
            if rep.verdict.status != "PASS":
                self._state.blind_pass_for = ""
                self._commit()
                status = "CIRCUIT_BREAKER_TRIPPED" if rep.verdict.status == "CIRCUIT_BREAKER_TRIPPED" else "HALTED_FOR_DECISION_CARDS"
                return ModeAResult(status, clean_out, scope_out, rep, inj_scan, cache_receipt=self._cache_receipt())
            if approved:
                candidate.changelog.append({"version": version, "level": "MAJOR_RESCOPE_MODE_A",
                        "previous_version": approved.version, "approver": approver,
                        "candidate_id": self._state.candidate_id, "cleared_conflicts": list(self._state.pending_conflicts)})
                self._state.pending_conflicts = {}
                self._state.escalation_lock_active = False
            path = self._accept_reviewed(candidate, rep)
            self.sandbox.reset_after_compile()
            return ModeAResult("LOCKED_READY_FOR_DISPATCH", clean_out, scope_out, rep, inj_scan,
                               deepcopy(candidate), compile_isolated_prompt(candidate.to_five_slot_package()), path, self._cache_receipt())

    def run_mode_b(self, raw_increment: str, *, allow_self_repair_drops: bool = False,
                   is_external_release: bool = False, heterogeneous_source_count: int = 1,
                   is_high_stakes_or_architecture: bool = False) -> ModeBResult:
        with self._transaction():
            if self._approved is None:
                raise StateOrderViolationError("Mode B requires approved SSOT")
            if self._state.candidate_id or self._state.pending_gaps or self._state.clean_receipt:
                raise HardGateBlockedError("finish pending candidate review before new changes")
            ctrl = self._controller(self._approved)
            clean_out = self.cleaner.run(raw_increment, allow_self_repair_drops=allow_self_repair_drops)
            arb_out = self.arbiter.run(clean_out.cleaned_text, ctrl)
            blind_req, blind_reasons = evaluate_mode_b_blind_test_required(is_external_release=is_external_release,
                triggered_l2_conflict=bool(arb_out.alignment.conflict_diffs),
                heterogeneous_source_count=heterogeneous_source_count,
                is_high_stakes_or_architecture=is_high_stakes_or_architecture)
            self._save_controller(ctrl)
            final_status = arb_out.alignment.decision
            rep = None
            path = None
            if final_status in ("AUTO_MERGED_L0", "RECEIPT_MERGED_L1"):
                if blind_req:
                    self._state.clean_receipt = identity({"raw": raw_increment, "cleaned": clean_out.cleaned_text, "base": ssot_id(self._approved)})
                    stage_candidate(self._state, ctrl.ssot, "MODE_B", self._approved)
                    self._state.blind_pass_for = ""
                    rep = self._blind(ctrl.ssot)
                    if rep.verdict.status != "PASS":
                        final_status = "MODE_B_HALTED_BLIND_TEST"
                        self._commit()
                    else:
                        path = self._accept_reviewed(ctrl.ssot, rep)
                else:
                    if ssot_id(ctrl.ssot) != ssot_id(self._approved):
                        self._state.blind_pass_for = ""
                    path = self._commit(ctrl.ssot)
            else:
                self._state.blind_pass_for = ""
                self._commit()
            return ModeBResult(final_status, clean_out, arb_out, blind_req, blind_reasons, rep, path, self._cache_receipt())

    def review_candidate(self, *, approver: str = "", resolved_gap_ids: Optional[List[str]] = None,
                         resolution_note: str = "") -> BlindAuditReport:
        with self._transaction():
            if not self._approved or self._state.pending_conflicts or self._state.escalation_lock_active:
                raise HardGateBlockedError("cannot verify while no baseline or unresolved frozen state")
            if self._state.candidate_id:
                if self._state.draft_kind != "MODE_B" or self._state.draft_base_id != ssot_id(self._approved):
                    raise StateOrderViolationError("stale or non-Mode B candidate")
                candidate = VersionedSSOT.from_dict(self._state.candidate_ssot)
            elif not self._state.clean_receipt and not self._state.draft_package:
                candidate = deepcopy(self._approved)
            else:
                raise HardGateBlockedError("incomplete draft")
            rep = self._blind(candidate, approver=approver, resolved_gap_ids=resolved_gap_ids,
                              resolution_note=resolution_note)
            if rep.verdict.status == "PASS":
                self._accept_reviewed(candidate, rep)
            else:
                self._state.blind_pass_for = ""
                self._commit()
            return rep

    def submit_human_signoff(self, signoff: HumanSignOff) -> Dict[str, Any]:
        with self._transaction():
            if self._approved is None:
                raise StateOrderViolationError("尚未初始化 SSOT。")
            ctrl = self._controller(self._approved)
            if self._state.draft_kind == "MODE_B" and self._state.candidate_ssot:
                ctrl.ssot = VersionedSSOT.from_dict(self._state.candidate_ssot)
            res = ctrl.apply_human_signoff(signoff)
            self._save_controller(ctrl)
            self._state.blind_pass_for = ""
            self._state.resolution_log.append({"conflict_id": signoff.conflict_id, "approver": signoff.approver,
                "action": signoff.action.value, "note": signoff.note, "base_id": ssot_id(self._approved)})
            if ssot_id(ctrl.ssot) != ssot_id(self._approved):
                stage_candidate(self._state, ctrl.ssot, "MODE_B", self._approved)
            # Retain rejected/accepted human disposition before review. No partial publication.
            self._commit()
            if not self._state.pending_conflicts and not self._state.escalation_lock_active:
                candidate = ctrl.ssot
                rep = self._blind(candidate)
                if rep.verdict.status == "PASS":
                    self._accept_reviewed(candidate, rep)
                else:
                    self._commit()
                res["blind_status"] = rep.verdict.status
            res["new_ssot_version"] = self._approved.version
            res["candidate_id"] = self._state.candidate_id or None
            res.update(self._cache_receipt())
            self.trace.record(agent_name="HumanSignOffGate", step="a7_human_signoff", status="SIGNED_OFF",
                              latency_ms=0.05, details=res)
            return res

    def verify_deliverable(self, deliverable_text: str) -> DeliverableGateReport:
        with self._transaction():
            blocker = release_blocker(self._state, self._approved)
            if blocker == "BLIND_REVIEW_REQUIRED":
                rep = self._blind(deepcopy(self._approved))
                if rep.verdict.status == "PASS":
                    self._accept_reviewed(deepcopy(self._approved), rep)
                    blocker = None
                else:
                    self._commit()
                    blocker = "BLIND_REVIEW_REQUIRED"
            if blocker:
                raise HardGateBlockedError(f"release blocked: {blocker}")
            return self.output_gatekeeper.run(deliverable_text, deepcopy(self._approved))
