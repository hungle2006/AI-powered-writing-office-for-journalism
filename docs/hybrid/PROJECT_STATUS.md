# Trạng thái dự án — 03/12/2026

Production baseline: dpl_5SEgzKWUrCg4kpyGGyoaFkG6qcik (READY). GitHub base: ui/galaxy-contrast-20261203 at b1e823da45fc83fa4e058fd3b553dda90f42518e. This branch is a recovery and development branch, not a production release.

- Vercel: 22 public UI assets have verified SHA1/size in production build logs; 99 additional assets were verified by the existing hydration script. Complete private/source archive has not been recovered. The deployment source inventory is recorded separately.
- Existing /api/run: fixed fixture. Existing editorial.py: rule-based source workflow. Cloud gateway exists; end-to-end authentication and D1 operation not reverified.
- Hybrid browser: selected folder/files, CSV/JSON processing, evidence export; no network transmission by default. Desktop agent and two-way task sync not implemented.
- Dual API router foundation is test-only until adapters, authentication, account-specific free-model allowlist, checkpoint and UI integration are reviewed.
- No Ollama; use approved external APIs for inference. Keep journalism and scientific workflows.
