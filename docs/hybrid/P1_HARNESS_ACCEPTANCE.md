# P1 Unified Agent Harness acceptance · 2026-12-10

Release candidate based on main `94f5edaeb96596af43d3f29cf74f966b695e4a65`. This is the execution milestone from the attached Master Prompt P1; older P1.1 Decision Intelligence reports describe a different milestone. Production publication and live observations are recorded below after verification. No fixture establishes live inference.

## Implementation

`harness_contract.py` defines canonical role identities, bounded DAG input, exact public-query consent and tool permissions. `harness_runtime.py` composes the existing Decision Engine, scientific runtime and account AI gateway. Worker `workflow-runtime.mjs` extends `ai_workflows` through additive runtime jobs/nodes/memory tables; legacy array plans keep their previous execution path. There is no second model client, authentication system or private key store.

The new `/harness.html` UI creates an editable plan, saves it, previews exact data, and runs one or two explicitly approved ready nodes. It supports dependency handoff, persisted checkpoints, pause/resume/cancel and scoped memory CRUD. It never automatically replays model requests or starts another batch. The owner-wide SQL claim limits concurrent execution to two. Priority orders ready nodes and saved workflows; it does not preempt already submitted calls. Execution is driven by the open client, not a guaranteed background worker. Jobs and outcomes survive page closure; undispatched steps wait for the next explicit approval.

Context is frozen to project revision and content hash. Every selected dependency result and memory version is included in the preview hash. Source identifiers and evidence provenance remain untrusted inputs. Over-budget model context is rejected rather than silently truncated. The original 12 role instructions and independent vault configurations are preserved. Keys remain server side. The ordinary task ledger and review records are reused for model nodes. A human rejection fences dependent tool/model dispatch.

Seven Scientific Engine adapters are registered. Native Search is accurately advertised as local-only: no remote indexed service has been deployed. Sofia can retrieve Crossref metadata and form a provenance packet, but metadata is not full-text evidence. Offline statistics, evidence, knowledge, review and publication do not call an LLM. Publication output is a human-review draft, not an external publishing action. Checkpoints are bounded to 64 KB; larger exports must use the existing scientific export flow. A settled offline tool failure may be explicitly retried, with new preview/approval and maximum three attempts. Unknown model outcomes are held, never replayed. Existing explicit-429 fallback remains the only provider fallback.

Office drawer badges and a checkpoint panel show owner-scoped persisted role state, tool/model and errors. Reads refresh only while a task is active and the drawer is visible, with no additional WebGL frames. The 3D character animation remains the existing simulation; mesh movements are not claimed as proof of actual inference.

## Recorded automated evidence

- Python gateway/decision/scientific/registry/harness suite: 235 tests passed after installing the pinned project requirements. Harness cross-language integration includes actual Worker SQL with controlled inference, exact preview hashes, dependency context, lost checkpoint reconciliation and concurrent calls.
- Backend/legacy UI regression: 115 tests passed, including all ten runtime cases. Runtime cases cover owner isolation, atomic claim, late completion/cancel fencing, stale leases, project revisions, memory, offline retry bounds, feature-disable request fencing and human rejection.
- Actual Cloudflare D1, disposable database `215364ef-c7c7-4e13-879b-7b359318190b`: 12 checks passed. See `tests/harness/d1-acceptance-20261210.json`. Tests use the real runtime module and real policy module, including concurrent requests, batch creation, owner concurrency, cancellation, memory TTL and FK integrity. No inference was invoked.
- Browser fixture acceptance runs at 320/390/844/1440 px in CI. It checks exact approval, no dispatch at plan/create/preview, persisted reload and no horizontal overflow. Local Chromium Headless Shell passed all four widths. Local WebKit lacked OS libraries; CI verifies WebKit independently.
- Pinned asset inventory is verified offline. Renderer bundle and assets are preserved.

## Required live scenarios and limits

| Scenario | Evidence / status |
| --- | --- |
| A Sofia real search and evidence packet | Pending new Harness production smoke; existing scientific runtime supports public Crossref metadata |
| B Leo statistics, zero model tokens | Integration passed; production smoke pending |
| C Oliver real DOI | Production smoke pending; existing bounded Crossref adapter |
| D Mia evidence-grounded draft | Controlled integration passed; real provider smoke pending |
| E Eva unsupported numeric/citation detection | Existing scientific regressions passed; new workflow smoke pending |
| F Multi-role handoff | Cross-language integration passed; production smoke pending |
| G Reload persistence | D1 checkpoint passed; browser/production check pending |
| H 429/503/timeout/token limit | Existing live_ai regressions and controlled Harness HTTP 429 hold passed; no blanket provider availability claim |
| I Lost reply / no duplicate API | SQL claim and model-ledger reconciliation passed |
| J 3D role state | Persisted badge/panel implemented; mesh behavior is still simulation |
| K Stop tasks | D1 late-outcome/cancellation passed; production smoke pending |
| L Owner/project isolation | SQL and exact project revision/context tests passed |
| M Scientific result reuse | DAG dependency checkpoints reused without replaying tools |
| N Permission boundary | Canonical role/tool permissions and cycle validation passed |

Modal GPU remains disabled without separately verified authorization/budget; Clef and Atlas still depend on existing configuration and provider availability. Clean Windows installation, a remote Native Search service, and animation driven by runtime mesh controls remain outside verified acceptance. Do not mark all P1 requirements complete on the basis of this release.

## Rollback

Verified pre-release web rollback: deployment `dpl_4Uc7TuBTxFJ6xk8AAB9FTspLBfmu`, main `94f5eda`. Keep that deployment. Disable `OFFICE_HARNESS_ENABLED` in the web gateway first to stop new Harness calls, restore the previous web/Worker code if needed, and retain the additive D1 tables/checkpoints. Never drop serving D1 or revert user project revisions. Legacy AI tasks, vault, Scientific Runtime and ordinary workflows remain on their established routes.
