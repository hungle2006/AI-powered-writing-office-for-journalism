# AI Writing Office — production UI

Production website: https://ai-writing-office.vercel.app/ .

This directory contains the authored production UI. Preview HTML copies, mobile test pages, Agent fixtures and the obsolete settings stylesheet have been removed from the build.

## Runtime

Production requires both Vercel projects:

- ai-writing-office: application HTML, authenticated APIs, fonts and 3D assets. Keep deployment dpl_4YCJ1qTvhbue4f6sWKA9nGD63QUf while the production alias points to it.
- ai-office-galaxy-theme: eight production UI assets, a dependency of the main website. Current clean deployment: dpl_4x3VHNATriSAh7DM9bqnDqMGtdt3. This is not a redundant preview project.

The main project's Production UI assets route serves these eight paths from the asset project: glassy-studio.css, cloud-workspace.css, agent.css, settings-studio.css, app.mjs, glassy-ui.mjs, settings-studio.mjs and ai-settings.html.

Preview deployments are disabled for both projects. This project's vercel.json also disables Git-triggered deployments. Production publication is explicit.

## Build

Run python3 build.py. Only the eight artifacts above may remain in generated public/. Other generated files are pruned. Ignored baseline/ retains only the five CSS/JS inputs required by the current build, without HTML snapshots. Both generated outputs and baseline snapshots are excluded from Git.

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
