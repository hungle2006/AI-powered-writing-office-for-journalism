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

Only newly authored CSS, the builder, and documentation are stored in this branch. Local `baseline/` contains public HTML/CSS downloaded from production; it and generated `public/` are excluded from Git. `galaxy.css` is the authored source; `python3 build.py` downloads the baseline when missing and generates the complete CSS assets. Preview HTML copies load existing public application modules and assets. They are layout previews; application API calls belong to the original production origin.

The generated theme assets are hosted in Vercel project `ai-office-galaxy-theme` (`prj_wn76DhYXVVz6jCTCsb8MePyCCcLH`). A single project-level rewrite in the original project serves only these four CSS paths from this theme host:

```json
{
  "src": "^/(glassy-studio|ai-settings-glassy|cloud-workspace|agent)\\.css$",
  "dest": "https://ai-office-galaxy-theme.vercel.app/$1.css"
}
```

The browser still requests the original CSS URL, so existing relative font paths resolve on the original production origin. No API, HTML, module, authorization or storage route changes. Keep the theme project while this rewrite is enabled. To roll back, disable this one route or restore the previous Vercel project route version.

## Validation

Reviewed the live layout previews for the dashboard, office fallback, editor, AI settings and Cloud sign-in; mobile rendering is checked in a 390px iframe. Addressed clipped mobile navigation, pale calendar backgrounds, editor empty-state contrast, and old warm surfaces. Primary text contrast 15.77:1; secondary 9.08:1; coral button 8.30:1; cyan navigation 9.16:1 against their opaque base colors.

The QA cloud browser fails to initialize WebGL on the original production version too. It shows the existing 3D fallback; rendering and animation of the 3D scene are not verified by this visual release. No Google sign-in or AI calls were submitted.
