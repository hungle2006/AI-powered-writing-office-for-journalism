# GitHub / Vercel recovery

Current production observed on 2026-12-03: `dpl_HCgpCwWmevHYwirZz8WxTMnWvGvs`, READY. No new preview or production was deployed for this backend-only local milestone. Existing production URL: https://ai-writing-office.vercel.app/ . Latest metadata does not report a Git SHA. Detailed audit: `baseline-audit-20261203.json`.

Rollback source checkpoint: branch `rollback/v30-before-local-milestone-20261203` at `ba5e1a8a421cd8072e674f9f8d3a04f4c3350406`. No production rollback executed. Keep stable production deployment in place. For development rollback, branch from that checkpoint or revert the milestone commit; never force-reset concurrent work.

Normal validation now uses `--verify` only. CI no longer fetches the moving production site or auto-commits recovered assets. `python scripts/prepare_offline_preview.py --output build/offline-office` assembles committed Vercel sources with offline checksum verification. This is packaging, not proof of source parity/live authentication/visual equivalence. The historical recovery command below remains an explicit manual tool only.

Production baseline: dpl_5SEgzKWUrCg4kpyGGyoaFkG6qcik. This recovery branch is not a release. The manifest contains 22 UI assets, 99 hydration assets (31,719,014 bytes), and five other public source assets, with pinned SHA1. Run `python scripts/recover_production_ui.py --recover` explicitly; then `python scripts/recover_production_ui.py --verify` verifies without network. CI commits only verified public assets to this branch. `python scripts/audit_production_source.py` compares server/build sources and emits paths, not contents. Do not promote until backend parity, auth, 3D and full clean build pass. No secrets may enter this public repo.
