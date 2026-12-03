# V30 milestone — local evidence + durable DAG primitives

Development branch: `hybrid/source-stabilization-v30`. Locate this milestone by Git commit subject `Add bounded local evidence engine and durable DAG checkpoints` and inspect the commit URL supplied at handoff. This report does not mark V30 Official complete.

## Delivered

- Executable local inventory/CSV evidence CLI and private real JSON export, without network or source writes.
- POSIX no-follow folder capabilities, revoke/limits/sensitive-path filters, no arbitrary source execution.
- Deterministic Decimal metrics with per-column evidence IDs, full source SHA256, logical CSV records, declared dataset split, method/timestamp/limitations.
- SQLite DAG primitives for the 12 canonical IDs, dependency fan-out/fan-in, input-aware idempotency, owner predicates, leases, bounded retries, checkpoint/resume and mandatory review hold. All external tasks pause; there is no live multi-agent service yet.
- Foundation router fix: no automatic fallback after uncertain 408/500/502/504 results.
- Offline committed-asset verification/packaging and read-only CI. npm lockfile; fflate patched to 0.8.3 for GHSA-px8p-9vwx-vf98.
- Latest production/environment-name/Cloudflare metadata audit in `baseline-audit-20261203.json`.

## Executed validation

| Group | Result | Scope |
| --- | --- | --- |
| Local file/CSV/CLI + durable queue | PASS, 20 tests | Real temporary files and SQLite, known metrics, source immutability, real JSON, traversal/symlinks/hardlinks, budgets, revoke, concurrent claims, stale leases, restart and owner isolation |
| Foundation API router | PASS, 7 tests | Injected adapters, including 429 fallback and uncertain-error non-replay |
| Existing live adapter interface | PASS, 10 tests | Injected adapters only; no provider connectivity/billing claim |
| 3D/replay behavior | PASS, 9 tests | Node unit/regression tests, not browser rendering |
| OIDC | PASS, 2 tests | Local signature/scope/expiry fixtures, not deployed end-to-end login |
| Cloud bridge | PASS, 3 tests | Fake HTTP upstream; existing Python dependencies installed in isolated venv |
| D1 schema | PASS | Local SQLite owner/revision/cascade script, not Cloudflare database operation |
| Public assets | PASS, 126 | Offline checksum against older recovery manifest; no latest-deployment parity claim |
| Offline source package | PASS | New local directory assembled using repository files only |
| Clean clone reproducibility | PASS | Separate committed-source clone: 37 Python tests, npm ci from lockfile, 9 Node tests, 126 asset checks and offline source packaging; worktree stayed clean |
| 3D source build | PASS with parity limitation | esbuild succeeds; output differs from preserved production app.mjs, generated output discarded |
| Syntax/whitespace | PASS | compileall and git diff --check |
| npm audit after patch | PASS, 0 reported vulnerabilities | Current npm audit database; not a complete security certification |
| Production AI status | HTTP 200, disabled | GET `/api/ai-live`: enabled=false, freeOnly=true; no inference sent |
| Browser widths/screenshots | NOT RUN | No UI changes shipped |
| Windows / installer | BLOCKED | No Windows runner/installer artifact; local engine explicitly fails closed on Windows |
| Live AI / both quota exhaustion / external resume | BLOCKED | No approved provider credentials/account configuration; local fixture tests do not satisfy these scenarios |
| Device sync / laptop off / multiple devices | NOT IMPLEMENTED | Local SQLite is not Cloudflare orchestration or device sync |
| Source parity / production rollout / rollback execution | BLOCKED / NOT RUN | Missing/different source, no latest Git metadata; stable deployment retained |

Initial Node regression attempt failed because dependencies were absent; `npm ci` resolved this, then all 9 tests passed. Initial cloud bridge import failed because langgraph was absent; installing existing requirements in an isolated venv resolved it, then all 3 fixtures passed. These initial failures were not marked PASS.

## Files changed

- `services/local_engine/{__init__.py,__main__.py,files.py,queue.py}`
- `tests/local_engine/{test_files.py,test_queue.py}`
- `services/ai/{api_router_foundation.py,test_api_router_foundation.py}`
- `scripts/prepare_offline_preview.py`
- `.github/workflows/{local-engine.yml,hybrid-source-recovery.yml}`
- `package.json`, `package-lock.json`
- `docs/hybrid/{PROJECT_STATUS.md,ROADMAP.md,ARCHITECTURE.md,SECURITY.md,DEPLOYMENT.md,QA_CHECKLIST.md,CHANGELOG.md,LOCAL_ENGINE.md,MILESTONE_LOCAL_EVIDENCE.md,baseline-audit-20261203.json}`

## Infrastructure and rollback

Current stable production: `dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs`, https://ai-writing-office.vercel.app/ . No new deployment ID or preview URL exists for this local-only milestone. Public UI/3D files unchanged. No cloud resource/data, environment value, OAuth configuration or provider key changed.

Source rollback checkpoint: `rollback/v30-before-local-milestone-20261203` at `ba5e1a8a421cd8072e674f9f8d3a04f4c3350406`. Revert the milestone commit or branch from that checkpoint. No production rollback or deployment deletion was performed.

## Remaining configuration and next checkpoint

The local CLI requires an explicitly selected POSIX input folder and an existing separate output folder. Use only synthetic data until reviewed. Queue state must use a private app-owned directory. No API key is required for these functions.

Before real AI tasks: provision approved external provider connections through a secure configuration channel, verify current model/account free eligibility, complete existing account authentication/authorization and persisted quota/idempotency integration. Never paste keys into docs or public GitHub. `ROADMAP.md` contains ordered next steps, including source parity, safe format parsers, shared UI, desktop/Cloud sync, publication/export and Windows acceptance.

Official provider documentation inspected on 2026-12-03 (no live model/limit was hardcoded or approved):

- https://console.groq.com/docs/rate-limits — account/organization limits and 429 behavior.
- https://ai.google.dev/gemini-api/docs/billing — free/paid tier eligibility; account/project configuration matters.
- https://openrouter.ai/docs/api/reference/limits — credit/rate limits and key-specific inspection. Extra keys do not bypass global rate limits.
