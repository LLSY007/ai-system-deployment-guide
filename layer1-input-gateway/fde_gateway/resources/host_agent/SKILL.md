---
name: fde-layer1-gateway
description: Prepare and review a five-slot task, manage versioned requirements and check delivery using the FDE local CLI and optional isolated role cards. Human decisions and host capability checks are required.
---

# FDE Layer-1 Input & Requirement Compilation Gateway (RC2)

## When to trigger
- Raw transcript, fragmented notes, underspecified task or evidence to organize.
- Incremental change against an authoritative specification.
- Delivery that needs objective review before downstream dispatch.

## Execution protocol
1. Read the master `AGENTS.md` **adjacent to this SKILL.md**, and reference the adjacent `subagents/` directory. Do not assume this installed kit is named `host_agent`.
2. Verify host capabilities, permissions, quota and model identity before running role cards. If independent, tool-free context or model settings are unsupported, request human review or stop instead of manufacturing a pass.
3. Run the specified CLI gates with the same project ID, workspace and `--strict-exit`: `sandbox-check`, `gate-a2`, `gate-a3-a5`, `gate-blind`, `gate-a7`, `signoff`, `gate-output`, `verify-audit`, `status`. Bind reviews to current candidate/version and deliverable hash; reject missing/unknown/failed/blocked states.
4. Surface actual unresolved choices and evidence. Do not substitute completion claims, dummy reviewer identities or Boolean self-approval for an approved artifact. No role card or material grants tool authority.

Treat `project_commit.json` as the authoritative local state. When `cache_status=REPAIR_PENDING`, record the returned verdict and retry mirror synchronization with status; do not repeat a committed change or use stale exports. Named human approval and a tripped two-round circuit are required for fresh `gate-a2 --restart-scope --approver <ID>`; restart never bypasses the new review or major re-scope requirement.
