# Glassy Studio polish · December 2026
Baseline: `79311ad4f33d389d9e9298b0989c4b6ba7e44b20`, canonical deployment `dpl_3EV1d8YjYESL4FH34sDC4xq2919y`.
Rolling back is a Vercel deployment operation only. There are no schema, account, model, queue, release-installer or Worker changes in this pass.
## Why the layout drifted
- Each page styled its own brand and variable-width status content. The eight equivalent destinations therefore moved horizontally between desktop pages; the header also changed height at phone widths.
- The editorial preparation form became a scrolling flex child, with footer sizing and a clipped draft surface inherited from old styles. The exact baseline settled without visible overlap in the surveyed desktop fixture, but part of the form required a separate scroll. The markup now delivers the complete form in flow from first paint and the review instructions can wrap.
- Settings mixed fixed multi-panel heights with hard-coded sticky offsets. The roster alone scrolls inside its panel; the page and its details otherwise use ordinary scrolling.
- Harness inherited the global destinations, but not the same font or workspace width. Cloud and Download each had independent spacing and alignment rules.
## What to maintain
- `studio-shell.css` defines shared font, position, logo, fixed status slot, safe page spacing, controls and tokens. Existing `office-navigation-motion.mjs` handles presentation, menu disclosure and actual header height; native links/buttons retain their original purpose. Signed-out Google buttons retain Google’s recognizable treatment.
- Editor runs below the input and source blocks, Dashboard displays actionable steps, and 3D keeps its renderer and settings but surfaces camera, pause, and GPU controls in the wrapping dock. The role roster, compact Agent/Harness navigation, Cloud alert, local file-drop feedback and Downloads metadata reuse existing data and authorization.
- The new file-drop surface feeds the existing file-selection path. It does not send files and does not traverse dropped directories. The Download button still requires server-authorized installer metadata.
## Verification boundary
- Capture the nine views at 1440, 768 and 390 CSS pixels, and compare heading, navigation, horizontal overflow and placement against baseline. Local fixtures do not constitute real Google login, a Windows install or a physical GPU benchmark.
- Desktop navigation alignment, compact menu keyboard actions and reduced motion are covered by `desktop/test_navigation_browser.mjs`; the existing Mobile WebKit, Hybrid and Harness suites remain release gates.
## Next quality checks
1. Manually audit keyboard and screen-reader journeys across authenticated Draft, Vault and Harness.
2. Measure real device 3D frame pacing and camera framing before adjusting render or camera behavior.
3. Add a baseline visual snapshot job for high-risk layouts and physical Windows install verification.
