# Live AI panel redesign — 2026-12-04

Scope: UI on ai-settings.html, shared by all 12 existing staff. No provider keys, backend authorization, quotas, billing, or production deployment changes. The private operator route remains restricted; account preview generation keeps its original session-bound route and disables the operator POST as before.

Changes: compact responsive panel, server health and recheck, Free Only label, two-column fields, task disclosure, explicit consent, accessible focus and readable results. A shortcut in the staff header jumps to the panel. The detail pane scrolls rather than letting the test card squeeze out the two configuration cards. The client fails closed on a locked or invalid health response, clears its access code and consent after a send, and never automatically retries.

Historical source recovery: docs/hybrid/production-baseline.json intentionally remains unchanged. The changed public/ai-settings.html is an intentional UI overlay and no longer matches the historical recovery pin; do not run --recover on this working tree (it restores the old HTML). Verify that historical baseline on f7f88cfe74d667f0944e60b59016514c7320ee63. Before merging, reconcile the source-recovery verification workflow with intentional UI overlays instead of changing historical production hashes.

Review checks: unique HTML IDs; existing provider, model, connection, auto, free controls retained; operator endpoint and payload contract unchanged; account preview patch compatibility retained. Browser, live authenticated requests and production deployment require separate verification.
