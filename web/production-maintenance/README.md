# Production maintenance V33
Baseline: V32, dpl_AmcG3QUkNwAkLivptDk46Dbc99PY. One Vercel project: ai-writing-office.
- api/: four original API handlers; backend Python modules remain unchanged.
- public/: original static assets and verified current UI.
- ui/: editable Hybrid desk CSS and JavaScript (extracted without changes from the V32 source).
- ui-manifest.json: frozen SHA-1 checks for deployed UI assets; three entries are checked via exact source equality or structural assertions.
- build_ui.py: single UI snapshot/verification entrypoint, after hydrate_assets.py; no historical patch scripts are executed.
- test_hybrid.mjs: original regression tests.
Historical Galaxy theme authoring sources remain in Git history and in the existing theme directory, not in the active deployment input. Do not deploy the theme separately.
Limitations: this is a maintenance cleanup of deployment inputs, not a self-contained Git checkout of production. Original backend/asset hydration source is retained in Vercel. The build uses the verified public production snapshot, and fails closed if pinned assets drift. A future source migration should vendor full snapshots and replace network hydration. Retain V32 rollback until functional/device tests pass. Do not equate fewer deployment files with reduced runtime code size.
