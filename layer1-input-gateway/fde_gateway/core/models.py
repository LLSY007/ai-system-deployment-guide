"""Typed data models and contracts for the FDE Layer-1 Multi-Agent System (v1.2.0-rc1 Hardened)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from copy import deepcopy
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class GatewayMode(str, Enum):
    SANDBOX = "EXPLORATION_SANDBOX"
    MODE_A = "MODE_A_FULL_SCOPING"
    MODE_B = "MODE_B_INCREMENTAL_FILTER"


class ModeAStep(str, Enum):
    INIT = "0_INIT"
    INGESTED = "1_INGESTED"
    CLEANED_AND_ISOLATED = "2_CLEANED_AND_ISOLATED"
    EXCAVATED_AND_LOCKED = "3_EXCAVATED_AND_LOCKED"
    BLIND_TESTED_AND_DISPATCHED = "4_BLIND_TESTED_AND_DISPATCHED"


class ChangeLevel(str, Enum):
    L0_NON_CONFLICTING = "Level-0"
    L1_EXPLICIT_MUTABLE_OVERRIDE = "Level-1"
    L2_HARD_CONFLICT_FREEZE = "Level-2-Hard"
    L2_REDLINE_FREEZE = "Level-2-Redline"
    L2_DATA_CONFLICT = "Level-2-Data"
    ESCALATE_TO_MODE_A = "ESCALATE_MODE_A"


class GapSeverity(str, Enum):
    P0_BLOCKING = "P0"
    P1_ASSUMPTION_OK = "P1"


class ExitType(str, Enum):
    EXIT_A_INTERNAL = "EXIT_A_INTERNAL"
    EXIT_B_STAKEHOLDER = "EXIT_B_STAKEHOLDER"


class SignOffAction(str, Enum):
    KEEP_OLD = "A_keep_old"
    ADOPT_NEW = "B_adopt_new"
    COMPROMISE = "C_compromise"


@dataclass
class MaterialItem:
    source_id: str
    content: str
    trust_level: str = "UNTRUSTED_READONLY"

    @classmethod
    def from_dict(cls, data: Any) -> "MaterialItem":
        if not isinstance(data, dict):
            raise ValueError("Each material item must be a JSON object.")
        if "content" not in data:
            raise ValueError("Material item missing required field `content`.")
        return cls(
            source_id=_text(data.get("source_id", "unnamed_source"), "source_id"),
            content=_text(data["content"], "content", optional=True),
            trust_level="UNTRUSTED_READONLY",
        )


def _as_str_list(val: Any, field_name: str) -> List[str]:
    if val is None:
        return []
    if not isinstance(val, list):
        raise ValueError(f"Field `{field_name}` must be a list of strings, got {type(val).__name__}.")
    if not all(isinstance(x, str) and x.strip() for x in val):
        raise ValueError(f"Field `{field_name}` requires nonempty strings.")
    return list(val)

def _text(value: Any, name: str, *, optional: bool = False) -> str:
    if not isinstance(value, str) or (not optional and not value.strip()):
        raise ValueError(f"Field `{name}` requires a nonempty string.")
    return value

def _bool(value: Any, name: str) -> bool:
    if type(value) is not bool:
        raise ValueError(f"Field `{name}` requires a JSON boolean.")
    return value


@dataclass
class FiveSlotPackage:
    """Contract 1: Mandatory 5-Slot self-contained execution package."""

    version: str
    core_goal: str
    deliverable_format: str
    target_audience: str
    decision_or_usage_context: str
    materials: List[MaterialItem] = field(default_factory=list)
    staged_implicit_concerns: List[str] = field(default_factory=list)
    must_satisfy: List[str] = field(default_factory=list)
    strictly_prohibited: List[str] = field(default_factory=list)
    stop_loss_limits: List[str] = field(default_factory=list)
    acceptance_criteria: List[str] = field(default_factory=list)
    unknown_handling_policy: str = "标注未说明或停机追问，严禁自行脑补"
    formatting_preferences: Dict[str, Any] = field(default_factory=dict)
    p1_default_assumptions_table: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "input_package_version": self.version,
            "slot_1_goal_and_deliverable": {
                "core_goal": self.core_goal,
                "deliverable_format": self.deliverable_format,
            },
            "slot_2_audience_and_purpose": {
                "target_audience": self.target_audience,
                "decision_or_usage_context": self.decision_or_usage_context,
            },
            "slot_3_facts_and_materials": {
                "materials": [asdict(m) for m in self.materials],
                "staged_implicit_concerns": list(self.staged_implicit_concerns),
            },
            "slot_4_constraints_and_redlines": {
                "must_satisfy": list(self.must_satisfy),
                "strictly_prohibited": list(self.strictly_prohibited),
                "stop_loss_limits": list(self.stop_loss_limits),
                "formatting_preferences": deepcopy(self.formatting_preferences),
            },
            "slot_5_acceptance_and_unknowns": {
                "acceptance_criteria": list(self.acceptance_criteria),
                "unknown_handling_policy": self.unknown_handling_policy,
                "p1_default_assumptions_table": deepcopy(self.p1_default_assumptions_table),
            },
        }

    @classmethod
    def from_dict(cls, data: Any) -> "FiveSlotPackage":
        if not isinstance(data, dict):
            raise ValueError(f"5-Slot package must be a JSON object, got {type(data).__name__}.")
        s1 = data.get("slot_1_goal_and_deliverable")
        s2 = data.get("slot_2_audience_and_purpose")
        s3 = data.get("slot_3_facts_and_materials")
        s4 = data.get("slot_4_constraints_and_redlines")
        s5 = data.get("slot_5_acceptance_and_unknowns")
        for name, sec in (("slot_1", s1), ("slot_2", s2), ("slot_3", s3), ("slot_4", s4), ("slot_5", s5)):
            if not isinstance(sec, dict):
                raise ValueError(f"`{name}` must be a JSON object.")

        raw_mats = s3.get("materials", [])
        if not isinstance(raw_mats, list):
            raise ValueError("`slot_3_facts_and_materials.materials` must be a list.")
        mats = [MaterialItem.from_dict(m) for m in raw_mats]
        if not isinstance(s4.get("formatting_preferences", {}), dict):
            raise ValueError("formatting_preferences must be an object")
        if not isinstance(s5.get("p1_default_assumptions_table", []), list):
            raise ValueError("p1_default_assumptions_table must be an array")

        return cls(
            version=str(data.get("input_package_version", "v1.0")),
            core_goal=_text(s1.get("core_goal", ""), "core_goal"),
            deliverable_format=_text(s1.get("deliverable_format", ""), "deliverable_format"),
            target_audience=_text(s2.get("target_audience", ""), "target_audience"),
            decision_or_usage_context=_text(s2.get("decision_or_usage_context", ""), "decision_or_usage_context"),
            materials=mats,
            staged_implicit_concerns=_as_str_list(s3.get("staged_implicit_concerns"), "staged_implicit_concerns"),
            must_satisfy=_as_str_list(s4.get("must_satisfy"), "must_satisfy"),
            strictly_prohibited=_as_str_list(s4.get("strictly_prohibited"), "strictly_prohibited"),
            stop_loss_limits=_as_str_list(s4.get("stop_loss_limits"), "stop_loss_limits"),
            acceptance_criteria=_as_str_list(s5.get("acceptance_criteria"), "acceptance_criteria"),
            unknown_handling_policy=_text(s5.get("unknown_handling_policy"), "unknown_handling_policy"),
            formatting_preferences=deepcopy(s4.get("formatting_preferences", {})),
            p1_default_assumptions_table=deepcopy(s5.get("p1_default_assumptions_table", [])),
        )


@dataclass
class LockedCore:
    core_goal: str
    deliverable_format: str
    target_audience: str
    decision_or_usage_context: str
    must_satisfy: List[str] = field(default_factory=list)
    strictly_prohibited: List[str] = field(default_factory=list)
    stop_loss_limits: List[str] = field(default_factory=list)

    unknown_handling_policy: str = "标注未说明或停机追问，严禁自行脑补"

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LockedCore":
        return cls(
            core_goal=str(data.get("core_goal", "")),
            deliverable_format=str(data.get("deliverable_format", "")),
            target_audience=str(data.get("target_audience", "")),
            decision_or_usage_context=str(data.get("decision_or_usage_context", "")),
            must_satisfy=_as_str_list(data.get("must_satisfy"), "locked_core.must_satisfy"),
            strictly_prohibited=_as_str_list(data.get("strictly_prohibited"), "locked_core.strictly_prohibited"),
            stop_loss_limits=_as_str_list(data.get("stop_loss_limits"), "locked_core.stop_loss_limits"),
            unknown_handling_policy=_text(data.get("unknown_handling_policy", "标注未说明或停机追问，严禁自行脑补"), "unknown_handling_policy"),
        )


@dataclass
class MutableDetails:
    materials: List[MaterialItem] = field(default_factory=list)
    staged_implicit_concerns: List[str] = field(default_factory=list)
    acceptance_criteria: List[str] = field(default_factory=list)
    formatting_preferences: Dict[str, Any] = field(default_factory=dict)
    locked_modules: List[str] = field(default_factory=list)
    p1_default_assumptions_table: List[Dict[str, str]] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MutableDetails":
        mats = [MaterialItem.from_dict(m) for m in (data.get("materials") or [])]
        prefs = data.get("formatting_preferences") or {}
        if not isinstance(prefs, dict):
            raise ValueError("`mutable_details.formatting_preferences` must be a dict.")
        return cls(
            materials=mats,
            staged_implicit_concerns=_as_str_list(data.get("staged_implicit_concerns"), "staged_implicit_concerns"),
            acceptance_criteria=_as_str_list(data.get("acceptance_criteria"), "acceptance_criteria"),
            formatting_preferences=dict(prefs),
            locked_modules=_as_str_list(data.get("locked_modules"), "locked_modules"),
            p1_default_assumptions_table=deepcopy(data.get("p1_default_assumptions_table", [])),
        )


@dataclass
class VersionedSSOT:
    project_id: str
    version: str
    locked_core: LockedCore
    mutable_details: MutableDetails
    changelog: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_id": self.project_id,
            "version": self.version,
            "locked_core": asdict(self.locked_core),
            "mutable_details": {
                "materials": [asdict(m) for m in self.mutable_details.materials],
                "staged_implicit_concerns": list(self.mutable_details.staged_implicit_concerns),
                "acceptance_criteria": list(self.mutable_details.acceptance_criteria),
                "formatting_preferences": dict(self.mutable_details.formatting_preferences),
                "locked_modules": list(self.mutable_details.locked_modules),
                "p1_default_assumptions_table": deepcopy(self.mutable_details.p1_default_assumptions_table),
            },
            "changelog": list(self.changelog),
        }

    def to_five_slot_package(self) -> FiveSlotPackage:
        return FiveSlotPackage(
            version=self.version,
            core_goal=self.locked_core.core_goal,
            deliverable_format=self.locked_core.deliverable_format,
            target_audience=self.locked_core.target_audience,
            decision_or_usage_context=self.locked_core.decision_or_usage_context,
            materials=list(self.mutable_details.materials),
            staged_implicit_concerns=list(self.mutable_details.staged_implicit_concerns),
            must_satisfy=list(self.locked_core.must_satisfy),
            strictly_prohibited=list(self.locked_core.strictly_prohibited),
            stop_loss_limits=list(self.locked_core.stop_loss_limits),
            acceptance_criteria=list(self.mutable_details.acceptance_criteria),
            unknown_handling_policy=self.locked_core.unknown_handling_policy,
            formatting_preferences=deepcopy(self.mutable_details.formatting_preferences),
            p1_default_assumptions_table=deepcopy(self.mutable_details.p1_default_assumptions_table),
        )

    @classmethod
    def from_package(cls, project_id: str, version: str, package: FiveSlotPackage,
                     locked_modules: Optional[List[str]] = None,
                     changelog: Optional[List[Dict[str, Any]]] = None) -> "VersionedSSOT":
        return cls(project_id, version,
                   LockedCore(package.core_goal, package.deliverable_format, package.target_audience,
                              package.decision_or_usage_context, list(package.must_satisfy),
                              list(package.strictly_prohibited), list(package.stop_loss_limits),
                              package.unknown_handling_policy),
                   MutableDetails(deepcopy(package.materials), list(package.staged_implicit_concerns),
                                  list(package.acceptance_criteria), deepcopy(package.formatting_preferences),
                                  list(locked_modules or []), deepcopy(package.p1_default_assumptions_table)),
                   deepcopy(changelog or []))

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "VersionedSSOT":
        return cls(
            project_id=str(data["project_id"]),
            version=str(data["version"]),
            locked_core=LockedCore.from_dict(data["locked_core"]),
            mutable_details=MutableDetails.from_dict(data["mutable_details"]),
            changelog=list(data.get("changelog", [])),
        )


@dataclass
class ChangeProposal:
    target_field: str
    new_value: Any
    source: str
    verbatim_quote: str
    is_explicit_override: bool = False
    llm_suggested_level: str = "Level-1"
    impacted_modules: List[str] = field(default_factory=list)
    tradeoff_keep_old: str = "维持已锁定基线，零偏航风险"
    tradeoff_adopt_new: str = "采纳新变更并升级 SSOT 版本，需同步下游依赖"
    tradeoff_compromise: str = "拆分为独立支线或分阶段执行，避免污染主基线"

    @classmethod
    def from_dict(cls, p: Any, default_source: str = "Mode B 增量输入") -> "ChangeProposal":
        if not isinstance(p, dict):
            raise ValueError("Each proposal must be a JSON object.")
        if "target_field" not in p or "new_value" not in p:
            raise ValueError("ChangeProposal requires `target_field` and `new_value`.")
        return cls(
            target_field=str(p["target_field"]),
            new_value=p["new_value"],
            source=str(p.get("source", default_source)),
            verbatim_quote=str(p.get("verbatim_quote", "")),
            is_explicit_override=_bool(p.get("is_explicit_override", False), "is_explicit_override"),
            llm_suggested_level=ChangeLevel(p.get("llm_suggested_level", "Level-1")).value,
            impacted_modules=_as_str_list(p.get("impacted_modules"), "impacted_modules"),
            tradeoff_keep_old=str(p.get("tradeoff_keep_old", "维持已锁定基线，零偏航风险")),
            tradeoff_adopt_new=str(p.get("tradeoff_adopt_new", "采纳新变更并升级 SSOT 版本，需同步下游依赖")),
            tradeoff_compromise=str(p.get("tradeoff_compromise", "拆分为独立支线或分阶段执行，避免污染主基线")),
        )


@dataclass
class ConflictDiff:
    conflict_id: str
    conflict_level: str
    old_locked_clause: Dict[str, Any]
    new_input_claim: Dict[str, str]
    impact_radius: List[str]
    options_and_tradeoffs: Dict[str, str]
    freeze_policy: str = "人类显式拍板前默认维持旧版锁定，禁止向下游放行。"
    requires_mode_a_escalation: bool = False

    def to_yaml(self) -> str:
        def q(val: Any) -> str:
            text = (
                str(val)
                .replace("\\", "\\\\")
                .replace('"', '\\"')
                .replace("\r", "\\r")
                .replace("\n", "\\n")
                .replace("\t", "\\t")
            )
            return f'"{text}"'

        lines = [
            f"conflict_id: {q(self.conflict_id)}",
            f"conflict_level: {q(self.conflict_level)}",
            "old_locked_clause:",
            f"  spec_version: {q(self.old_locked_clause.get('spec_version', ''))}",
            f"  slot: {q(self.old_locked_clause.get('slot', ''))}",
            f"  content: {q(self.old_locked_clause.get('content', ''))}",
            "new_input_claim:",
            f"  source: {q(self.new_input_claim.get('source', ''))}",
            f"  verbatim_quote: {q(self.new_input_claim.get('verbatim_quote', ''))}",
            "impact_radius:",
        ]
        for item in self.impact_radius:
            lines.append(f"  - {q(item)}")
        lines.extend(
            [
                "options_and_tradeoffs:",
                f"  A_keep_old: {q(self.options_and_tradeoffs.get('A_keep_old', ''))}",
                f"  B_adopt_new: {q(self.options_and_tradeoffs.get('B_adopt_new', ''))}",
                f"  C_compromise: {q(self.options_and_tradeoffs.get('C_compromise', ''))}",
                f"freeze_policy: {q(self.freeze_policy)}",
            ]
        )
        return "\n".join(lines)


@dataclass
class HumanSignOff:
    conflict_id: str
    action: SignOffAction
    approver: str
    compromise_value: Optional[Any] = None
    note: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class BlindGap:
    gap_id: str
    severity: GapSeverity
    dimension: str
    description: str
    exit_type: ExitType = ExitType.EXIT_A_INTERNAL
    default_assumption: Optional[str] = None
    stakeholder_forward_copy: Optional[str] = None


def parse_blind_gaps(data: Any) -> List[BlindGap]:
    if not isinstance(data, dict) or not isinstance(data.get("gaps"), list):
        raise ValueError("blind report requires a gaps array")
    gaps = []
    seen = set()
    for g in data["gaps"]:
        if not isinstance(g, dict):
            raise ValueError("gap must be an object")
        identifier = _text(g.get("gap_id"), "gap_id")
        if identifier in seen:
            raise ValueError("duplicate blind gap ID")
        seen.add(identifier)
        severity = GapSeverity(g.get("severity"))
        exit_type = ExitType(g.get("exit_type", ExitType.EXIT_A_INTERNAL.value))
        assumption = g.get("default_assumption")
        copy = g.get("stakeholder_forward_copy")
        if assumption is not None:
            _text(assumption, "default_assumption")
        if copy is not None:
            _text(copy, "stakeholder_forward_copy")
        if severity is GapSeverity.P1_ASSUMPTION_OK and not assumption:
            raise ValueError("P1 gaps require an explicit default_assumption")
        gaps.append(BlindGap(identifier, severity, _text(g.get("dimension"), "dimension"),
                             _text(g.get("description"), "description"), exit_type, assumption, copy))
    return gaps


@dataclass
class OutputRedlineCheck:
    redline_1_complete_closure: bool
    redline_2_transparent_evidence: bool
    redline_3_honest_boundaries: bool
    redline_4_actionable_low_rework: bool
    notes: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "OutputRedlineCheck":
        if not isinstance(data, dict):
            raise ValueError("output check must be an object")
        keys = ("redline_1_complete_closure", "redline_2_transparent_evidence",
                "redline_3_honest_boundaries", "redline_4_actionable_low_rework")
        notes = data.get("notes", {})
        if not isinstance(notes, dict):
            raise ValueError("output notes must be an object")
        return cls(**{k: _bool(data.get(k), k) for k in keys}, notes=deepcopy(notes))

    @property
    def passed(self) -> bool:
        return all(v is True for v in [
                self.redline_1_complete_closure,
                self.redline_2_transparent_evidence,
                self.redline_3_honest_boundaries,
                self.redline_4_actionable_low_rework,
            ]
        )

    @property
    def failed_redlines(self) -> List[str]:
        checks = {
            "REDLINE_1_COMPLETE_CLOSURE": self.redline_1_complete_closure,
            "REDLINE_2_TRANSPARENT_EVIDENCE": self.redline_2_transparent_evidence,
            "REDLINE_3_HONEST_BOUNDARIES": self.redline_3_honest_boundaries,
            "REDLINE_4_ACTIONABLE_LOW_REWORK": self.redline_4_actionable_low_rework,
        }
        return [name for name, ok in checks.items() if not ok]


@dataclass
class AgentTraceEvent:
    timestamp: str
    agent_name: str
    step: str
    status: str
    latency_ms: float
    provider_family: str = "deterministic"
    prompt_tokens: int = 0
    completion_tokens: int = 0
    details: Dict[str, Any] = field(default_factory=dict)
    prev_hash: str = ""
    event_hash: str = ""
