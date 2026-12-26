# Architecture Specification — FDE Layer-1 Dual-Mode Multi-Agent System (v1.2.0-rc2)

## 1. One requirements kernel, two deployment modes

```text
Host application                             Standalone SDK
(real capabilities checked)                  (local mock / optional API adapter)
   | task card, file artifacts                  | local typed objects
   | CLI gates + independent review             | orchestrator
   +-------------------------+------------------+
                             v
     A2 clean receipt -> A3/A5 candidate -> bound blind review
     -> approved SSOT -> versioned updates/conflict freeze
     -> artifact-bound review + audit verification -> release decision
                             |
                             v
           project_commit.json (authoritative state, under lock)
           |                                           |
           v                                           v
       Derived snapshot / session JSON          audit_trace.jsonl
       recoverable export cache                 separate trace records
```

Role cards do not enforce real model independence, zero-history context or tool restrictions. Verify the host's own capability; an offline mock is not a live heterogeneous provider experiment. See the version-matched host kit for concrete gate arguments.

## 2. Transaction and recovery

A fresh successful A2 receipt identifies each input transaction. Candidates must be reviewed against their exact identifier; prior approvals are not carried silently to new versions. Frozen core changes require a recorded, real human decision and review before release.

Persistent operations use a per-project POSIX lock. The atomic state authority is `project_commit.json`, holding the approved SSOT, session state and history. `project_spec_vX.Y.json`, `project_spec_latest.json` and `session_state.json` are derived cache exports. The audit trace is separate; a valid hash chain does not prove authenticated authorship or make all file writes a single transaction.

If the authoritative operation succeeds and a derived export fails, the response reports `cache_status=REPAIR_PENDING`, a safe `cache_error` classification and `authoritative_commit_path`; a failed commit-export has null `snapshot_path`. A top-level state read or `status` attempts repair under the same lock. Do not retry a business mutation merely to repair exports. On recovery `SYNCED` denotes synchronized exports only; real authority failures remain errors. In-memory operation may report `IN_MEMORY`; an uncreated workspace may report `NOT_CREATED`. Keep candidate/approval verdicts distinct from cache status.

Legacy RC1 exports are not accepted as authoritative RC2 state; retain the old files and re-approve in a new workspace. Unsupported locking environments fail rather than running without mutual exclusion. No general distributed-filesystem, platform or power-loss durability guarantee follows from local tests.

## 3. Bound review and controlled restart

Mandatory review binds candidate (or approved SSOT) identity and reviewer declaration; unresolved gap IDs persist until real evidence closes them. A tripped review circuit may only restart with a named human approval and a new A2 input; the abandoned candidate and unresolved gaps remain recorded. If a project has an approved baseline, major re-scope and new review remain mandatory. Final output permission also binds exact deliverable SHA-256, current SSOT, reviewer evidence, release state and audit result.

IDs and local files are not authentication. Heuristic structural/material checks are not proof of meaning, truth or resistance to arbitrary malicious input. See SECURITY.md and the accompanying new QA record for verified scope and unresolved deployment limitations.
