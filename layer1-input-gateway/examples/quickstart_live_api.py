"""Template for wiring heterogeneous live APIs (e.g., OpenAI/DeepSeek primary + Gemini blind tester).

Usage:
  export OPENAI_API_KEY="sk-..."
  export GEMINI_API_KEY="AIza..."
  python3 -m examples.quickstart_live_api
"""

from pathlib import Path

from fde_gateway import (
    AgentSystemOrchestrator,
    GeminiRestProvider,
    OpenAICompatibleProvider,
)


def build_live_orchestrator(project_id: str = "live_prod_project") -> AgentSystemOrchestrator:
    primary = OpenAICompatibleProvider(
        model_name="gpt-4o",
        model_family="openai",
        # For DeepSeek / MiniMax / Ollama, override base_url here:
        # base_url="https://api.deepseek.com/v1",
    )
    heterogeneous_tester = GeminiRestProvider(
        model_name="gemini-2.5-pro",
    )
    return AgentSystemOrchestrator(
        project_id=project_id,
        primary_provider=primary,
        blind_tester_provider=heterogeneous_tester,
        workspace_dir=Path("./.fde_workspace"),
    )


if __name__ == "__main__":
    print("Live orchestrator factory ready. Configure OPENAI_API_KEY and GEMINI_API_KEY to execute.")
