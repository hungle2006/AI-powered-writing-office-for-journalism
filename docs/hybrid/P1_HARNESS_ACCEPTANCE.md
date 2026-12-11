# Native Search production update · 2026-12-11

The existing imported public index is now callable through Sofia Harness nodes with exact query approval, durable claims and source handoff. Real Native Search → Mia acceptance completed 2/2 nodes and survived reload on code `a0021c7`. Coverage is still the one-page pilot; broad Internet research, citation-format quality and runtime-driven mesh animation are not certified. See [Native Search Harness](NATIVE_SEARCH_HARNESS.md). Earlier deployment/pending statements below describe their historical checkpoints.

---

# P1 Unified Agent Harness acceptance · 2026-12-10

Release candidate based on main `94f5edaeb96596af43d3f29cf74f966b695e4a65`. This is the execution milestone from the attached Master Prompt P1; older P1.1 Decision Intelligence reports describe a different milestone. Released code: `d1647a5c0b498387f87cd4c70d9ec0952a2bedd9`, PR #76 plus the stop-control follow-up PR #77. Production build and live observations are recorded below after verification. No fixture establishes live inference.

## Implementation

`harness_contract.py` defines canonical role identities, bounded DAG input, exact public-query consent and tool permissions. `harness_runtime.py` composes the existing Decision Engine, scientific runtime and account AI gateway. Worker `workflow-runtime.mjs` extends `ai_workflows` through additive runtime jobs/nodes/memory tables; legacy array plans keep their previous execution path. There is no second model client, authentication system or private key store.

The new `/harness.html` UI creates an editable plan, saves it, previews exact data, and runs one or two explicitly approved ready nodes. It supports dependency handoff, persisted checkpoints, pause/resume/cancel and scoped memory CRUD. It never automatically replays model requests or starts another batch. The owner-wide SQL claim limits concurrent execution to two. Priority orders ready nodes and saved workflows; it does not preempt already submitted calls. Execution is driven by the open client, not a guaranteed background worker. Jobs and outcomes survive page closure; undispatched steps wait for the next explicit approval.

Context is frozen to project revision and content hash. Every selected dependency result and memory version is included in the preview hash. Source identifiers and evidence provenance remain untrusted inputs. Over-budget model context is rejected rather than silently truncated. The original 12 role instructions and independent vault configurations are preserved. Keys remain server side. The ordinary task ledger and review records are reused for model nodes. A human rejection fences dependent tool/model dispatch.

Seven Scientific Engine adapters are registered. Native Search is accurately advertised as local-only: no remote indexed service has been deployed. Sofia can retrieve Crossref metadata and form a provenance packet, but metadata is not full-text evidence. Offline statistics, evidence, knowledge, review and publication do not call an LLM. Publication output is a human-review draft, not an external publishing action. Checkpoints are bounded to 64 KB; larger exports must use the existing scientific export flow. A settled offline tool failure may be explicitly retried, with new preview/approval and maximum three attempts. Unknown model outcomes are held, never replayed. Existing explicit-429 fallback remains the only provider fallback.

Office drawer badges and a checkpoint panel show owner-scoped persisted role state, tool/model and errors. Reads refresh only while a task is active and the drawer is visible, with no additional WebGL frames. The 3D character animation remains the existing simulation; mesh movements are not claimed as proof of actual inference.

## Recorded automated evidence

All final PR checks passed at head `656fb7adac04b35197c3ad91a2e1477b28c2244f`: safety 48454265675 (Python, SQL, legacy UI, 3D authoring and desktop browser), WebKit 48454266000, source recovery 48454266028. Root npm regression also passed locally (14 tests).

- Python gateway/decision/scientific/registry/harness suite: 236 tests passed after installing the pinned project requirements. Harness cross-language integration includes actual Worker SQL with controlled inference, exact preview hashes, dependency context, lost checkpoint reconciliation and concurrent calls.
- Backend/legacy UI regression: 116 tests passed, including all eleven runtime cases. Runtime cases cover owner isolation, atomic claim, late completion/cancel fencing, stale leases, project revisions, memory, offline retry bounds, feature-disable request fencing and human rejection.
- Actual Cloudflare D1, disposable database `215364ef-c7c7-4e13-879b-7b359318190b`: 12 checks passed; a further three real-D1 checks passed for legacy task/test coexistence and Harness-ID fencing. See `tests/harness/d1-acceptance-20261210.json`. Tests use the real runtime module and real policy module, including concurrent requests, batch creation, owner concurrency, cancellation, memory TTL and FK integrity. No inference was invoked.
- Browser fixture acceptance runs at 320/390/844/1440 px in CI. It checks exact approval, no dispatch at plan/create/preview, persisted reload and no horizontal overflow. Local Chromium Headless Shell and GitHub WebKit run 48454266000 passed all four widths. Local WebKit lacked OS libraries; CI verifies WebKit independently.
- Pinned asset inventory is verified offline. Renderer bundle and assets are preserved.

## Required live scenarios and limits

| Scenario | Evidence / status |
| --- | --- |
| A Sofia real search and evidence packet | Production passed: Crossref returned DOI 10.1007/978-3-540-34508-4_8 with metadata-only provenance packet |
| B Leo statistics, zero model tokens | Production passed: mean 3, median 3, n=5; zero LLM calls/tokens |
| C Oliver real DOI | Production passed: 10.1038/nphys1170 → Measured measurement / Nature Physics / 2009 |
| D Mia evidence-grounded draft | Production passed: Mia / Gemini gemini-3.5-flash-lite / HTTP 200, 1,466 input + 40 output tokens, exact evidence/statistics dependency context |
| E Eva unsupported numeric/citation detection | Production passed: numeric trace matched 2 to S1 and flagged 5/3 as missing from cited source excerpts; requires human review, not a contradiction or a semantic verdict |
| F Multi-role handoff | Production passed: evidence + statistics → Mia → Eva → Iris, 8/8 nodes completed exactly once |
| G Reload persistence | Production passed: reload and reopen restored 8/8 nodes and saved draft without inference replay |
| H 429/503/timeout/token limit | Existing live_ai regressions and controlled Harness HTTP 429 hold passed; no blanket provider availability claim |
| I Lost reply / no duplicate API | SQL claim and model-ledger reconciliation passed |
| J 3D role state | Persisted badge/panel implemented. Actual cloud browser has GL_VENDOR Disabled and cannot create WebGL context. CI real-3D/desktop checks passed. Mesh behavior is still simulation |
| K Stop tasks | Production passed: pause → resume → cancel; persisted control/state are cancelled and attempts=0. Same-tab in-flight/late-response fencing passed in Chromium and WebKit fixtures. |
| L Owner/project isolation | SQL and exact project revision/context tests passed |
| M Scientific result reuse | Production passed: immutable evidence/statistics checkpoints reused in Mia preview; seven tool calls and only one model call |
| N Permission boundary | Canonical role/tool permissions and cycle validation passed |

Modal GPU remains disabled without separately verified authorization/budget; Clef and Atlas still depend on existing configuration and provider availability. Clean Windows installation, a remote Native Search service, and animation driven by runtime mesh controls remain outside verified acceptance. Do not mark all P1 requirements complete on the basis of this release.

## Live production receipt

Production deployment `dpl_9FrD1yuGcLPLyDVdi9zcifke9Z6N` is READY and assigned to https://ai-writing-office.vercel.app. The duplicate queued manual build was cancelled; the verified rollback is retained. Workflow `034674f5-c674-421f-a1d2-d55a0ea7d988` completed all eight nodes using the existing synthetic scientific project, revision 3. No user source or draft was edited. Every node has attempts=1. See `tests/harness/production-smoke-20261210.json`.

The same-tab stop control now has its own version-fenced request path while the execution request remains in flight. Browser fixture acceptance at all four widths verifies that the button remains enabled and a late response cannot replace the cancelled state. The original server-side cancellation tests still apply.

## Final release verification

PR #77 head `9dd54c81c42046bc7c77e4f4a99a9e9b8ad7c7f9` passed safety 48455673053 (all four jobs), WebKit 48455673046 and source recovery 48455673001. It merged as `d1647a5`. The web deployment is `dpl_52vcQzGQ5apJNDn4cBZZBZau576P`; its alias/build status must be read from Vercel for the final delivery. Code differs from the 8/8 acceptance only in stop-control availability, late-response fencing and project-selection synchronization.

Production memory CRUD verified a synthetic project note saved at version 1 and updated to version 2, with seven-day TTL. No model was called for this note. Deletion and TTL expiry passed in actual disposable D1. The synthetic D1 was deleted after retaining its receipts; both serving databases were untouched. See `tests/harness/production-controls-20261210.json`. Native Search Cloud deployment, runtime mesh animation and clean Windows installation remain unverified as described above.

## Rollback

Verified pre-release web rollback: deployment `dpl_4Uc7TuBTxFJ6xk8AAB9FTspLBfmu`, main `94f5eda`. Keep that deployment. Disable `OFFICE_HARNESS_ENABLED` in the web gateway first to stop new Harness calls, restore the previous web/Worker code if needed, and retain the additive D1 tables/checkpoints. Never drop serving D1 or revert user project revisions. Legacy AI tasks, vault, Scientific Runtime and ordinary workflows remain on their established routes.

## P1-A checkpoint

The earlier Manual Harness receipts are unchanged and do not constitute Autonomous Execution acceptance. See [P1-A acceptance](P1A_AUTONOMOUS_ACCEPTANCE.md).
