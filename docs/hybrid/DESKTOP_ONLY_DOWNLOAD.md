# Desktop-only downloads — 2026-12-04

Active web baseline: c7bf7c50835b558b43319768fd91b7ca3f84318a, Production dpl_7xukegYUm4YSBvhAGupoiKMueA3Y. Current 3D runtime is agents.json version 0.22.0-mirror-studio, packed room, 12 character glTF/bin pairs and detail GLBs under public; keep every pinned runtime asset. No GitHub Actions artifact is read by production build or 3D runtime.

Selected installer: v0.30.1 Windows x64 NSIS, run 47289481391 (main, both build and publish jobs SUCCESS), release build-47289481391-1-c7bf7c50835b, asset 831019167, bytes 3559010, SHA256 b2afdd96cc1fe8ec3500da08834ce4229bc4114717e2214f2448bf79f9fbf5af. This is the current offered build, not proof of installation on a user's PC. Unsigned, clean-machine acceptance pending.

Only this release asset may be returned by authenticated downloads_list. Verify exact release, commit, ID, name, uploaded state, size and digest; fail closed. No fallback to archive, older installer or other workflow. UI has one download button, no build filters/history/pagination. GitHub release link remains public by design. On a later verified Windows build, deliberately update desktop-release.json after confirming provenance and checksum; do not select newest arbitrary artifact automatically.

Generic all-workflow publisher removed; Windows publisher accepts only the named workflow on main, exact Desktop artifact, one installer with matching metadata, no archive published. Historical releases and Actions retention are independent of active code; do not delete editable 3D source or current installer. The website does not need a Desktop rebuild for download UI changes.

## Completed cleanup

GitHub Actions run 47291661838 succeeded: https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47291661838 . Deleted 96 obsolete artifacts (4 old Desktop builds and 92 old 3D/preview artifacts), total 5,093,477,861 bytes, and old release 468643147. Verified inventory afterward: 14 artifacts remain (1 current Desktop, 8 distinct rigged-source archives kept for authoring, 5 tiny AI foundation test records outside Desktop/3D scope), and one release 468824267. Current installer 831019167 and asset manifest retained. No source branch or tag deleted. Removed the one-time write-enabled cleanup workflow and script from active checkout after success; exact deletion plan and historical workflow log retained for audit. No automatic deletion scheduled.
