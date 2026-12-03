# Lộ trình Hybrid

## Hybrid device and Windows checkpoint — 2026-12-03

Added D1 pairing registry, owner list/revoke, expiry, heartbeat, guarded gateway and web device management preview. Windows Tauri 2 NSIS build workflow and local-only CSV/Evidence Pack UI with narrowly scoped HTTPS device command. Device migration not applied; feature disabled by default; desktop fixed to production origin which is not yet compatible. Next: verify installer artifact and install/uninstall on clean Windows, verify file picker and revoke, pin dependencies/sign build, test isolated deployed Worker/OAuth/migrations, then enable device pairing and verify actual heartbeat. Native folder capability, PDF/DOCX/XLSX parsing on Windows, task lease sync, approved evidence transfer, multi-device revision handling and 12-agent real AI remain outstanding. Do not promote until tested.


## Account quota + PDF checkpoint

Implemented PDF text extraction, account AI gateway with D1 quota migration source, and local 12-role preparation DAG. Remaining: reconcile current cloud source with deployed worker, review and apply migration only in approved isolated environment, provision free-model account configuration, test deployed OAuth and end-to-end quota, integrate external DAG execution with durable cloud state, device pairing and Windows installer. Do not promote before acceptance.


## Evidence integration checkpoint — 2026-12-03

Implemented bounded DOCX/XLSX extraction and local-only Evidence Pack review/draft export for journalism and academic workflows. Check CI and preview logs for verification; no claim of live AI, PDF, Windows or Cloud sync. Source parity and account auth remain release gates.


## Resume checkpoint — 2026-12-03

Completed this milestone (development only): read-only bounded POSIX file grant; deterministic CSV Evidence Pack + real JSON export CLI; SQLite DAG primitives with fan-out/fan-in, checkpoints, fenced leases, owner isolation, input-aware idempotency and external-task fail-closed; uncertain fallback fix; offline asset CI; dependency lock.

Next actions, in order:

1. Reconcile latest production source inventory and recover the six missing historical build/UI files through complete source artifacts (connector file-content response was truncated). Keep older checksum manifest separate. Replace network hydration with repository build; prove visual equivalence. Rebuilding current 3D sources succeeds but changes app.mjs bytes, so do not replace the preserved bundle without browser acceptance.
2. Integrate AI with existing account/session/owner authorization. Current session cookie is scoped to `/api/cloud`; do not blindly reuse it on `/api/ai-live`. Verify deployed OAuth and OIDC source/claims before changing production. Add authenticated quota limits and CSRF tests; remove experimental operator-token flow only after compatibility is proven.
3. Add account/model Free Only verification with expiry, token/quota reservation, persistent circuits, idempotent AI results and explicit ambiguous-completion review. Recheck official provider docs and account limits; no default live model approval. No valid keys are provisioned in this audit.
4. Wire real AI executor to durable DAG and approved evidence transfer. Local queue currently executes no external tasks, has no network auth layer, no device registry and no Cloudflare D1 sync. Keep SQLite in an application-owned private state folder.
5. Add safe PDF/DOCX/XLSX/Notebook/image/ONNX parsers with decompression budgets and untrusted-text isolation. Current text/code/XML/YAML support means UTF-8 reading, not format-specific parsing or execution. Large files above the read budget are rejected, not streamed.
6. Build shared UI integration, device pairing, consent grants, revision conflicts and offline recovery. Then implement Windows reparse-point-safe file access, Tauri packaging, verified updater and clean-machine tests. Windows currently fails closed.
7. Connect journalism and experiment-to-paper workflows, citation verification and real DOCX/PDF/LaTeX/BibTeX export; then browser widths, Windows and rollback acceptance before Official release.

Do not mark any entire product phase complete based on this milestone. Production remains unchanged.

## Product roadmap

1. Recover exact public UI and reconcile production backend, 3D assets and licenses. Validate full build without requests to production. Do not mark complete until verified.
2. Real AI: 12 role configurations, primary/fallback per role, provider-specific adapters, server-side secrets, rate limits, free-only policy, tests with controlled fixtures and explicit live test.
3. Local engine: explicit folders, read-only by default, PDF/DOCX/XLSX, CSV, code/logs, evidence pack. No automatic execution of found code.
4. Hybrid orchestration: D1 durable jobs, lease/idempotency/checkpoints, device identity, consented transfer; Cloud only has uploaded data.
5. Windows: package local engine, no model weights, signed build and clean-machine test.
6. Journalism/research/experiment workflows: traceable evidence and human review; export Markdown/Word/LaTeX/PDF.
7. QA: browser/desktop/mobile, privacy, recovery, controlled release with rollback.
