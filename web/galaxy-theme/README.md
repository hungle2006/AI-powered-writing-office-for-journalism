# AI Writing Office — production UI

Production website: https://ai-writing-office.vercel.app/ .

This directory contains the authored production UI. Preview HTML copies, mobile test pages, Agent fixtures and the obsolete settings stylesheet have been removed from the build.

## Runtime — consolidated 2026-12-03

- Production uses **ai-writing-office** only, deployment `dpl_FQAscL4d66eYjvpL92YtiNGq9yAU`.
- All eight UI artifacts are present in the main deployment, alongside the original four Python APIs and verified 3D/public assets.
- Vercel project routing has zero rules after removal of the external UI rewrite (version `1949208f-041a-496e-952d-3ba32090909e`).
- The former ai-office-galaxy-theme project is no longer a runtime dependency. Retain it temporarily for rollback until authenticated and device QA completes; owner can delete it in Vercel.
- Build source is the previous main Vercel source snapshot plus `merge_ui.py`; the main build verifies the production UI SHA-1 manifest before copying assets. The exact deployed backend source snapshot is not fully represented in Git, so this repository is not yet a standalone reproduction of the full production release.
- Do not deploy this theme directory as a separate Vercel project. Future UI releases must be integrated into the main application's build.

## Build

For authoring the theme locally, run python3 build.py. Its generated UI artifacts must be included in the main application, not deployed separately. Only the eight artifacts above may remain in generated public/. Other generated files are pruned. Ignored baseline/ retains only the five CSS/JS inputs required by the current build, without HTML snapshots. Both generated outputs and baseline snapshots are excluded from Git.

The builder applies count-checked presentation edits to the existing 3D bundle and appends the authored UI refinements. Geometry, workflow, authentication and database behavior retain their implementations. AI settings preserve the awo-v29-preview-config storage key for compatibility with saved configurations; this historical key does not cause preview deployments.

## Source files

| File | Purpose |
| --- | --- |
| galaxy.css | Shared dark layout and coral UI |
| aurora.css | Aurora background and lime highlights |
| agent-polish.css | Agent workspace and responsive layout |
| settings.html, settings.css, settings.mjs | Current AI settings page |
| studio-polish.mjs | Concise labels and navigation deep links |
| build.py | Production-only output generation |

Design references: nextlevelbuilder/ui-ux-pro-max-skill, https://reactbits.dev/backgrounds/aurora and https://tympanus.net/codrops/2018/12/13/ambient-canvas-backgrounds/ . CSS artwork is authored here without adding those libraries.

## Validation

All eight retained artifacts were compared byte-for-byte with live production and were unchanged during cleanup. JavaScript syntax checks pass. Prior desktop and 390px mobile checks verified layout, local settings persistence and no horizontal overflow. The QA browser cannot initialize WebGL, so actual 3D rendering is not verified there.
