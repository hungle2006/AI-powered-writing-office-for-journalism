# Kết quả kiểm thử — 04/12/2026

Nhánh `work/v1-readiness-20261204`, base `f7f88cfe74d667f0944e60b59016514c7320ee63`. Commit checkpoint và CI được liên kết trong draft PR; không dùng base SHA làm SHA của mã mới.

| Nhóm | Kết quả local | Phạm vi |
| --- | --- | --- |
| Local engine | PASS 39 tests | Files/CSV/PDF/Office, queue, workflow prep, 6 tests xuất notes |
| Source package | PASS 3 tests | Private/untracked exclusion, symlink, latest source inventory |
| Foundation router | PASS 8 tests | FreeOnly, circuit, paid model reject, uncertain replay |
| Web account/device/live/routes | PASS 46 tests | 12 HTTP/patch, 11 account, 6 device, 17 live/transport fixtures |
| Graph/preview | PASS 4 tests | Local fixture graph; legacy live path disabled |
| Cloud bridge | PASS 3 tests | Fake upstream, headers/no redirects/error sanitation |
| SQLite schema | PASS script | Owner predicates, stale revision, cascade |
| Python dependency consistency | PASS pip check | Installed fresh environment; not dependency security certification |
| 3D/replay | PASS 9 Node tests | Behavior bounds, ordering; not visual equivalence |
| Cloudflare OIDC/quota/device | PASS 9 Node tests | Local signature/SQL fixtures; not deployed auth |
| Evidence review/folder retrieval | PASS 8 + 12 assertions | Existing local JS checks |
| Pinned public assets | PASS 126 checks | Historical public manifest; not latest full parity |
| Offline build/package | PASS | Canonical build uses committed files; SHA256 package manifest |
| Source inventory parity | FAIL release gate | Report strict audit below; differences include intentional new fixes |

Python total: 103 tests. Node total: 18 tests plus 20 assertions. An initial schema command used a nonexistent Node filename; corrected to `python backend/cloudflare/test_schema.py`, which passed.

Commands are the steps in `.github/workflows/local-engine.yml`, plus `node desktop/test_research.mjs`, `python scripts/audit_production_source.py --baseline docs/hybrid/baseline-audit-20261204.json --strict`, and `python web/vercel-office/build_ui.py`. Strict parity intentionally exits nonzero while any inventory entries differ/missing.

Production read-only: `/`, `/hybrid.html`, `/api/ai-live`, `/api/cloud` HTTP 200. AI enabled=false. No provider inference, authenticated account action or remote migration performed. Configured health is not login proof.

Windows: workflow [47152593262](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47152593262) succeeded at base f7f88cf. Windows Edge synthetic folder/PDF/DOCX/XLSX/revoke checks and 2 Rust tests passed. NSIS x64 artifact 15751540568 expires 2026-12-17; ZIP digest `135dc40ff378e691aa1eaa939916b0115bec5b6a7983e07028fb4e1cdd596fed`. This digest is not the installer EXE checksum. No clean install/uninstall or signing evidence.

3D source esbuild succeeds but differs from preserved Production app.mjs; generated candidate was kept outside source and not substituted. Browser rendering/performance, live AI end-to-end, remote recovery, quota exhaustion at provider, PDF export and clean Windows installation remain unverified.

## Remote checks for checkpoint 3cfe1d2

- Source recovery push run [47253263371](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47253263371): PASS.
- Safety push run [47253263416](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47253263416): regression PASS; deterministic FAIL because the new graph test step lacked langgraph-checkpoint-sqlite. Corrected CI to install the existing services/ai/requirements.txt as well. This was a CI environment issue, not a passed run.
- Vercel Preview creation did not execute: target=preview was rejected by the API; retry without explicit target was rejected by automatic approval review as potentially Production. No new deployment or project configuration change resulted.
