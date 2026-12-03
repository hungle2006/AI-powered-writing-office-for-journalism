# GitHub / Vercel recovery

Production remains dpl_5SEgzKWUrCg4kpyGGyoaFkG6qcik. The branch is not linked to a release. Run `python scripts/recover_production_ui.py --recover` explicitly to retrieve the pinned public UI files and reject changed bytes. Then `python scripts/recover_production_ui.py --verify` verifies locally, without network. The CI recovery workflow writes only to this recovery branch if all checks pass. It never uses Vercel credentials. The full 99-asset manifest and backend source must still be reconciled before replacing the production build. Do not promote this branch yet.
