# P1 Unified Harness · 2026-12-10

H0/H1 contracts now have an implementation candidate: existing ai_workflows + additive jobs/nodes/memory. Production and remaining integration evidence are maintained in [P1 Harness acceptance](P1_HARNESS_ACCEPTANCE.md). The older H0 limitations below are historical baseline observations.

---

# Unified Agent Harness · checkpoint H0

The harness is a common execution contract for the 12 existing editorial roles, not a replacement model or a second orchestrator. Rendering and access policy remain separate from model execution.

## H0 candidate and baseline

At the start of this milestone, the canonical Production alias and main matched `6ecf0bdf1e8b5c93f24c733ddd16745b66a27fe3`. The older authenticated observations in the P1.1 reports are historical test evidence, not proof of the current alias. [PR #67](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/67) retires the TypeSafe Jev call path and control. A legacy authenticated `engine=jev` request gets HTTP 400 before history reservation or Modal fallback. Keep `jevEnabled:false` for stale clients and read saved legacy records through the existing authenticated history. No migration or history deletion is required.

Local, Clef Free and approved Atlas reasoning are separate decision options. Modal Jeeves remains explicit paid decision support, not a generative provider or automatic fallback. Both Production enablement and cost approval were off; approval expiry, verified workspace budget and live GPU acceptance were missing. See [Modal operations](MODAL_JEEVES.md). A READY web deployment does not prove model or GPU readiness.

## Reuse map and boundaries

| Responsibility | Existing path | H1 boundary |
| --- | --- | --- |
| Session, owner and vault | `api/cloud.py`, `ai_account.py`, Primary Cloudflare/D1 | Keep owner isolation, quota and exact consent; do not copy credentials into harness state |
| Role and model policy | `live_ai.py`, `workflow_account.py`, `token_policy.py` | Share role identity; keep display order separate from workflow execution order and model assignment |
| Advisory decisions | `decision_engine.py`, `decision_intelligence.py`, `decision_store.py`, `decision_lifecycle.py`, `atlas_cloud.py`, `modal_decision.py` | Decisions may suggest a role or plan; never authorize inference or publishing |
| One dispatch and checkpoint | `services/local_engine/queue.py`, `services/search_engine/agent_bridge.py` | Extend the existing path; keep exact-input approval and never replay unknown outcomes |
| Read-only research | `services/search_engine/tools.py`, [Native Search](NATIVE_SEARCH_ENGINE.md) | Read bounded snapshots; external content is data, not instructions; citation IDs are not a fact check |
| Views | `public/agent.mjs`, `public/workflow-ui.mjs`, `desktop/`, `web/studio-natural/` | Reuse role identity; publish only measured states to 3D and preserve the pinned renderer |

## Acceptance sequence

1. Close #67 regression gates at the exact reviewed SHA: authenticated retirement/no reserve/no fallback, mobile absence of the old control, preserved gated alternatives, safety and source recovery. Verify Preview and canonical Production separately.
2. Prove one Sofia research job offline first: bounded snapshot tool, exact transfer approval, saved draft, independent claim-to-excerpt review and reopen. Include valid-but-swapped citation IDs, a missing source and a lost response. None may be counted as verified claims or cause an automatic redispatch.
3. Only after an authorized no-cost live run, source review, reload and export are confirmed should the application add wider orchestration and accurate 3D state. Fixture tests do not establish live model, research coverage or quality. MCP, GPU sandbox, persistent memory, DAG and the official release are not part of this checkpoint.

H1 candidate work is tracked in [Agent Registry](AGENT_REGISTRY.md), including the offline Sofia checkpoint/reopen acceptance. It does not enable the harness in Production or add a public route.

## P1-A checkpoint

P1-A adds an optional Assisted planner and bounded offline batches over the existing runtime. Existing per-step approvals remain the only authority for external effects. See [P1-A acceptance](P1A_AUTONOMOUS_ACCEPTANCE.md).
