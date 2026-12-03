# Galaxy Studio visual release — 2026-12-03

Visual redesign requested for `ai-writing-office.vercel.app`, preserving the galaxy direction with contrasting coral and cyan.

## Design

UI/UX Pro Max source: `nextlevelbuilder/ui-ux-pro-max-skill`.
The general design-system search suggested a light teal productivity layout; the verified `dark glassmorphism` style search was used instead to respect the user's galaxy requirement. Typography stays on the existing self-hosted Studio Sans with Vietnamese support. Body size is 16px; controls have visible cyan focus rings; reduced motion disables decorative transitions. The star field is CSS and adds no image or animation downloads.

| Token | Color | Use |
| --- | --- | --- |
| Background | #090d20 | Galaxy canvas |
| Panel | #121a35 | Work surfaces |
| Foreground | #f3f5ff | Primary text |
| Muted | #b1bdd6 | Secondary text |
| Coral | #ff987b | Main actions |
| Cyan | #71e6eb | Active states and focus |
| Lilac | #c2b0ff | Supporting accents |

## Publication

Production application source is deployment `dpl_4YCJ1qTvhbue4f6sWKA9nGD63QUf`.
Its Python backend and UI modules are newer than the GitHub branch, especially Google authentication in `api/cloud.py`. This visual-only release retains that deployment to avoid replacing current backend code with stale repository files.

Only newly authored code and documentation are stored in this branch. Local `baseline/` contains public HTML/CSS/JS downloaded from production; it and generated `public/` are excluded from Git. `galaxy.css` is the shared authored theme. `settings.html`, `settings.css` and `settings.mjs` rebuild AI settings with the existing `awo-v29-preview-config` schema. `studio-polish.mjs` adds concise copy and navigation deep links. `python3 build.py` builds the presentation assets. Layout previews reuse existing public modules; application API calls belong to the original production origin.

The generated presentation assets are hosted in Vercel project `ai-office-galaxy-theme` (`prj_wn76DhYXVVz6jCTCsb8MePyCCcLH`). A single project-level rewrite in the original project serves these explicit presentation paths:

```json
{
  "src": "^/(glassy-studio\\.css|ai-settings-glassy\\.css|cloud-workspace\\.css|agent\\.css|settings-studio\\.css|app\\.mjs|glassy-ui\\.mjs|settings-studio\\.mjs|ai-settings\\.html)$",
  "dest": "https://ai-office-galaxy-theme.vercel.app/$1"
}
```

The browser still requests the original URLs, preserving relative assets and local settings. API, authorization and database routes retain their original deployment. The existing 3D bundle receives exact, count-checked presentation substitutions: transparent scene background, alpha-enabled renderer, transparent day/night clear color and default camera distance. Geometry, model animation and workflow behavior are retained. Keep the theme project while this rewrite is enabled. To roll back, restore the previous Vercel project route version.

## Validation

Reviewed the live layout previews for the dashboard, office fallback, editor, AI settings and Cloud sign-in; mobile rendering is checked in a 390px iframe. Addressed clipped mobile navigation, pale calendar backgrounds, editor empty-state contrast, and old warm surfaces. Primary text contrast 15.77:1; secondary 9.08:1; coral button 8.30:1; cyan navigation 9.16:1 against their opaque base colors.

The QA cloud browser fails to initialize WebGL on the original production version too. It shows the existing 3D fallback; rendering and animation of the 3D scene are not verified by this visual release. No Google sign-in or AI calls were submitted.

Craft pass: reviewed rebuilt settings on desktop and at 390px with no horizontal overflow. Tested save/reload, independent person selection, and reset of the test-only Code option. Verified syntax of the patched bundle and both UI modules with `node --check`. Increased coral across navigation, dashboard hero, approval card, and settings; reduced descriptive copy; fixed office header spacing. The configuration UI remains browser-local and the failover check remains explicitly simulated.

Agent craft pass: `agent-polish.css` overrides the previously missed `.agent-panel`, `.agent-history`, `.agent-result`, result paper and connection status surfaces. Dark blue panels, coral actions, consistent Studio Sans, 44–48px controls, and responsive three/two/one-column layouts. Verified the production sign-in presentation. The authenticated workspace empty states and mobile tab switching were checked with a generated fixture containing no API calls or task submission; no live jobs were executed. Fixtures remain in ignored generated output and are not routed onto the production app.

Aurora pass: original CSS in `aurora.css` uses layered nebula gradients, a static star field and an elliptical orbit. The decorative desktop glow changes opacity over 22 seconds; mobile and reduced-motion preferences disable it. A new #D6FF80 lime accent complements violet and existing coral on the team card, orbit, calendar and backup connection. Background references reviewed: https://reactbits.dev/backgrounds/aurora and https://tympanus.net/codrops/2018/12/13/ambient-canvas-backgrounds/ . No code copied or runtime dependency added from these references. Production desktop and 390px mobile layout checks pass; transparent WebGL background is syntax-checked but actual scene rendering remains unavailable in the QA browser.
