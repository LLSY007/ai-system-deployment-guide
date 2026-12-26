# Changelog

## [1.2.0rc2] - 2026-12-25 (Release Candidate)

- Corrected direct script quickstart/build paths and added fresh-wheel installation smoke checks; fixed stale release claims.
- Provider error messages use controlled diagnostics; mocked transport and multipart-text regressions added.
- Host kit install preserves existing custom files; host templates use relative locations, explicit capability verification and state/evidence-aware gate handling.
- Unified persisted session and approved version authority; blocked stale candidate reviews, bound A2 receipts, review IDs and exact deliverable hashes, preserved unresolved gaps across a human-authorized circuit restart.
- Distinguish successful authoritative commits from failed derivative cache exports using cache receipts, null snapshot paths for unavailable exports and recoverable synchronization.
- Tightened structural/schema and fidelity checks; explicitly preserve human semantic-review obligations and material trust boundaries.
- Revised the research mother document and evidence/methodology limitations; experimental claims remain unvalidated without actual study execution.
- Implementation and test status are recorded in the RC2 audit. This is not a production certification.

## [1.1.0] - 2026-12-25 (Historical author-reported release)
### Added
- **Dual-Mode Architecture (Same Deterministic Kernel, Two Deployment Shells)**:
  - **Mode A — Host APP Agent Parasitic Mode (Zero Extra API Key)**: Complete `host_agent/` kit (`AGENTS.md`, `SKILL.md`, and 5 ultra-lean, zero-tool subagent cards `01_cleaner.md`–`05_output_gatekeeper.md`) for DeepSeek Harness, Claude Code, Cursor, Codex, and Gemini CLI.
  - **Stateful Deterministic Gate CLI (`fde-gateway`)**: Full JSON-in / JSON-out gate commands (`sandbox-check`, `gate-a2`, `gate-a3-a5`, `gate-blind`, `gate-a7`, `signoff`, `gate-output`, `verify-audit`, `status`) backed by atomic `HostSessionState` persistence (`session_state.json`).
  - **Cross-Process Cryptographic Audit Chain**: `TraceLogger` automatically resumes `_last_hash` from disk across independent CLI subprocess invocations, enabling end-to-end SHA-256 tamper verification via `fde-gateway verify-audit`.
- **Dual-Mode Integration Tests & Demo**: Added `tests/test_host_cli_dual_mode.py` and `examples/simulate_host_app_agent_cli.py`.

## [1.0.0] - 2026-12-25 (Historical author-reported release)
### Added
- Initial production 5-agent fleet (`FidelityCleanerAgent`, `RequirementScoperAgent`, `ZeroContextBlindTesterAgent`, `SSOTConflictArbiterAgent`, `OutputGatekeeperAgent`), zero-dependency OpenAI/Gemini REST adapters, hardened v2.0 deterministic guardrails (A1–A7, Contracts 1–3), atomic `ProjectStore`, SHA-256 `TraceLogger`, and 10-vector red-team benchmark.
