# Maintenance and performance — 2026-12-04

Canonical release root: web/vercel-office. Baseline Production 5fe2b76c70367178f479dbc748d22d516f17a53f (dpl_G9FQYDxueYoxFdQicESsxBCd4iK2). Keep API paths, login, project storage key, Desktop pin, and packed 3D assets stable.

## Source map

| Area | Entry point | Responsibility |
| --- | --- | --- |
| Web shell | public/index.html | Navigation and accessible DOM |
| Lazy 3D | public/office-bootstrap.mjs | Load once only for office view; replay handoff |
| Frame policy | public/runtime-performance.mjs | 60/30 update cap, suspend hidden/dashboard/offscreen loop, low device policy |
| Pinned 3D bundle | public/app.mjs | Current deployed renderer, camera fitting, Galaxy Craft; do not rebuild in place from historical authoring |
| Authoring | web/studio-natural, web/studio-compact | Editable Three.js behavior and asset loading |
| Editor | public/editor.mjs, editor-storage.mjs | Project state, bounded write batching, UI rendering and API calls |
| Presentation | public/studio-ui.mjs, glassy-ui.mjs | Coalesced preview and dashboard updates |
| Cloud / API | api/cloud.py, public/cloud-google.mjs | Authenticated data, existing OAuth unchanged |
| AI / desktop | services/, backend/, desktop/ | Existing separate layers, unchanged runtime |
| Download | desktop-release.json, downloads.py | Explicit approved installer |
| Build | build_ui.py, asset-manifest.json, vercel.json | Offline validation, reviewed asset cache headers |
| Tests | tests/, desktop/test_performance_browser.mjs | Safety and deterministic performance fixtures |

Current production app.mjs contains historical presentation and camera patches absent in authoring app.mjs. Do not blindly bundle and overwrite. Source-level frame/natural-layer changes mirrored in the exact existing production bundle using unique checked anchors; full authoring-to-runtime parity remains a separate migration. npm run build:3d now stages authoring output under build/authoring. Keep previous sources and Git history. Do not automatically deduplicate CSS selectors with unknown cascade effects.

## Changes and measurements

- Direct writing/dashboard navigation no longer fetches the ~664 KB uncompressed 3D JS bundle or begins the 3D model requests. Normal office still progressively loads the room and 12 characters.
- Frame gate caps simulation and renders together. At synthetic 120Hz, 121 callbacks become 61 updates in normal mode or 31 in economy mode, including initial tick; no claim about physical FPS. Clock reset prevents elapsed time jump. Intersection/visibility/view changes stop the GPU animation loop.
- Head/neck rotation reuses a parent quaternion and agent world frame per apply; no per-axis clone, same pose math. Keep rig tests.
- Local editor batches writes at most once per 180ms burst, flushes on focusout/pagehide/hidden and explicit actions; preserves the storage key/schema. No repeated full project-list rebuild on input; Markdown preview updates only when visible/read mode. Dashboard stats update on persisted state and opening.
- Cache hashed texture filenames for one year, named model assets for one hour with revalidation. No auth/API caching change. File sizes/asset integrity pinned.
- No measured 1000x speedup. Browser fixture validates lazy-loading and persistence using a stub renderer, not a physical GPU benchmark. Full real GPU profiling, shader compile/texture VRAM budgets, compressed GPU textures and CSS cascade consolidation require dedicated device-level tests.

## Safe release

Run npm ci && npm test, Python safety suite, offline manifest verification, browser fixtures, then Preview and production verification. Check that 3D asset paths and existing API behavior are unchanged. Maintain a rollback commit; do not delete model source or rebuild Windows for web-only optimization.

## Follow-up safeguards

No new character fetch or scene integration starts while writing/dashboard/background is active; an already in-flight request may finish. Economy mode also disables live backdrop blur on the 3D overlay. Build checks the complete public inventory and requires each immutable texture filename to match SHA256 of its actual bytes. Real WebGL smoke on headless software Edge checks 12 agents, finite rig transforms, zero new renders while writing, and resume. It reports timings but does not establish a speedup on physical hardware.

## CSS cascade ownership

- `public/office-navigation.css` is the last stylesheet for the shared header. It owns top menu columns and the motion geometry. Keep this layout out of page-specific `.workspace-nav` and `.agent-nav` rules. Mobile uses four columns at 800 px or below; above 800 px uses eight. Do not change the liquid animation when cleaning legacy declarations.
- `public/editorial-palette.css` owns site-wide color tokens; use page styles for page-specific components. The Vercel HTML link order is part of the compatibility contract. Edit the pinned public sources, not archived Galaxy authoring or snapshots. Use the same versioned palette URL on every page so browser caching can reuse it.
- `public/performance.css` loads only in the Office entry page and owns narrow/short-screen dashboard flow and 3D economy rules. Keep dashboard-only layout out of `glassy-studio.css` and the navigation stylesheet.
- A repeated selector is not sufficient reason to delete it. Keep intentional state, breakpoint and specificity differences. A later duplicate can restore a value changed by an intervening declaration. Only remove a repeated rule when the equivalent declaration still wins wherever the sheet is loaded, or when a required page scope cannot occur on any consumer. Keep in mind that settings and cloud have authenticated states.
- Before merging CSS-only cleanups, compare rendered styles at 320, 390, 800, 801 px and desktop; test indicator alignment and motion, settings provider fields and the Cloud and Agent states. Run the Mobile WebKit and existing palette/navigation suites; update the reviewed asset manifest for every edited CSS or HTML file.
