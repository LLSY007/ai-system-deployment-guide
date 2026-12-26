# FDE Layer-1 Dual-Mode Multi-Agent Gateway (`fde-layer1-gateway` v1.2.0-rc2)

> **One requirements-compilation kernel, two deployment modes.**  
> Based on the design hypotheses in *System Constitution v3.2-rc2* (`docs/SYSTEM_CONSTITUTION_v3.2-rc2.md`). Python 3.9+; standard-library runtime. This release candidate is an engineering prototype, not a proven safe production gateway.

The goal is to organize human inputs into five slots, record versions, identify conflicts, obtain explicit decisions and check deliverables before release. Deterministic checks find some structural defects; they do not prove semantic fidelity, truthfulness or confidentiality.

## Deployment modes

| | Host APP Agent kit | Standalone SDK |
|---|---|---|
| Execution | Your existing application invokes local CLI gates and may invoke the five role prompt cards | `AgentSystemOrchestrator` invokes provider adapters |
| Cost | No extra API key required for the local CLI. The host's own inference, subscription and rate limits still apply. | Offline mock is free of external requests; live model APIs may charge and enforce quotas. |
| Isolation | Depends on the host's actual ability to create tool-free, independent sessions and control model routing | Mock providers are simulations, not independent live model judgments. |
| Supported workflow | Inspect current state, review candidate, bind verdict to version and artifact; halt on unknown, failed or blocked state | Same evidence and review obligations; offline use is the validated baseline. |

## Quick start (from an extracted repository)

### 1. Verify the deterministic CLI and offline examples

From the repository root, run `cd layer1-input-gateway` before running the commands below. No API credentials, network, installation or PYTHONPATH setup are needed for these commands.

```sh
python3 -m fde_gateway --version
python3 -m examples.quickstart_offline
python3 -m examples.simulate_host_app_agent_cli
```

Both examples use synthetic inputs, not desktop host integration or live APIs. The examples' statements are not verified medical claims.

### 2. Install the host kit and check host capability

```sh
python3 -m fde_gateway init-host --target ./my-fde-host-kit
```

Read `my-fde-host-kit/AGENTS.md` from your host application, or import the adjacent `SKILL.md` and its relative `subagents/` files if supported. Existing identical files are skipped; differing files cause a refusal rather than overwrite. Select a different directory if you have local changes.

Check whether that host can spawn isolated, zero-tool agents and choose their models and sampling settings. If not, arrange manual review; do not claim the blind-test contract passed. Always use the project's correct ID and workspace.

### 3. Prepare a task and obtain verified gates

Follow `docs/HUMAN_GUIDE.md` for the five-slot task card and `docs/AI_SYSTEM_SPEC.md` / the installed host protocol for state transitions and review payloads. Human confirmation is required for unresolved core choices. Carry the exact current A2 clean_receipt into the package or proposals envelope; each input transaction uses a fresh receipt. Reviewers must bind their findings to the actual candidate and eventual deliverable. Do not rely on process success alone: inspect gate verdicts and use `--strict-exit` when calling gates from automation.

## State and recovery boundaries

RC2 uses `project_commit.json` as the authoritative approved specification, session and version history. The familiar `project_spec_latest.json`, versioned `project_spec_v*.json` and `session_state.json` are derived exports. Do not edit them or use stale exported data for a new decision. When a gate returns `cache_status: REPAIR_PENDING`, the authoritative commit may already have succeeded; `snapshot_path` is null for a commit whose export failed. Record the commit receipt and inspect `status` again to retry derived-export repair. `SYNCED` means exports are synchronized, not an approval verdict. Genuine authority-write or integrity failures remain errors. Never repeat a business action merely to regenerate a cache.

Persistence requires POSIX locking; non-supporting platforms fail closed rather than silently operating without a lock. RC1 state is not an approved RC2 baseline; use a new workspace and re-approve. When a review circuit trips after two actual reinspections, a reset requires named human authorization (`gate-a2 --restart-scope --approver <ID>` with fresh inputs); the abandoned candidate and unresolved gaps are recorded. An existing approved project requires an explicitly reviewed major re-scope. No reset grants release authority.

## Developer commands

```sh
python3 -m compileall -q fde_gateway tests benchmarks examples
python3 -m unittest discover -s tests -v
make ci
```

A package installation is optional. With a suitable local build environment:

```sh
python3 -m pip wheel --no-deps --wheel-dir dist .
python3 -m pip install --no-deps --no-index dist/fde_layer1_gateway-1.2.0rc2-py3-none-any.whl
fde-gateway --version
fde-gateway init-host --target ./installed-fde-kit
```

## Verification and limits

- See the accompanying RC2 audit and test records for **observed** results. Do not carry forward the previous release's performance, benchmark or 100%-pass claims without independent reruns.
- The release audit used offline Linux/Python. CI specifies Ubuntu and Python 3.9–3.12; that is a test configuration, not evidence those jobs ran. macOS and Windows are not certified by a Linux test.
- `examples/quickstart_live_api.py` is an optional factory for future live testing. Live providers, account capabilities, cross-platform recovery and real heterogeneous human/agent review require their own acceptance testing before production activation.
- Prompt delimiting is not an OS sandbox. Local identifiers are not authentication. Model verdicts and hash-chain checks are not proof of factual truth or resistance to a privileged local attacker; see `SECURITY.md`.

## Repository structure

- `host_agent/`: relative host protocol and role cards (also bundled inside the wheel).
- `fde_gateway/`: models, guardrails, providers, five SDK wrappers, state storage and CLI.
- `tests/`, `benchmarks/`, `examples/`: executable local checks and demos.
- `docs/`: design rationale, human and AI operating instructions, architecture and historical benchmark material.
- `pyproject.toml`, `Makefile`, [CI workflow](../.github/workflows/ci.yml): packaging and verification entry points.
