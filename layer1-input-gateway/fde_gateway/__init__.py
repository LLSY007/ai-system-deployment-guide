"""FDE Layer-1 Dual-Mode Multi-Agent System (v1.2.0-rc2 Hardened)."""

__version__ = "1.2.0-rc2"

from .core.models import (
    AgentTraceEvent,
    BlindGap,
    ChangeLevel,
    ChangeProposal,
    ConflictDiff,
    ExitType,
    FiveSlotPackage,
    GapSeverity,
    GatewayMode,
    HumanSignOff,
    LockedCore,
    MaterialItem,
    ModeAStep,
    MutableDetails,
    OutputRedlineCheck,
    SignOffAction,
    VersionedSSOT,
)
from .providers.base import LLMProvider, LLMResponse, NonRetryableProviderError, ReasoningPhase
from .providers.gemini_rest import GeminiRestProvider
from .providers.mock_providers import AdversarialSycophanticProvider, SmartRuleBasedProvider
from .providers.openai_compat import OpenAICompatibleProvider
from .runtime.orchestrator import AgentSystemOrchestrator, ModeAResult, ModeBResult
from .runtime.storage import validate_project_id

__all__ = [
    "__version__",
    "AdversarialSycophanticProvider",
    "AgentSystemOrchestrator",
    "AgentTraceEvent",
    "BlindGap",
    "ChangeLevel",
    "ChangeProposal",
    "ConflictDiff",
    "ExitType",
    "FiveSlotPackage",
    "GapSeverity",
    "GatewayMode",
    "GeminiRestProvider",
    "HumanSignOff",
    "LLMProvider",
    "LLMResponse",
    "LockedCore",
    "MaterialItem",
    "ModeAResult",
    "ModeAStep",
    "ModeBResult",
    "MutableDetails",
    "NonRetryableProviderError",
    "OpenAICompatibleProvider",
    "OutputRedlineCheck",
    "ReasoningPhase",
    "SignOffAction",
    "SmartRuleBasedProvider",
    "VersionedSSOT",
    "validate_project_id",
]
