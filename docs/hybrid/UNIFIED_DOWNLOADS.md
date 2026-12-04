# Unified web and build downloads — 2026-12-04

Sources: tested readiness code 04d1418 plus UI branch aa259719cd57f7a96277617cd7a1a86d12080a71, corresponding to Vercel preview dpl_2dALFESzgLLJ9vh6fTRHYmR7RU1Q. Work branch work/unified-downloads-20261204 preserves both histories; no branches/resources deleted.

Recovered complete current Production Cloud gateway through the authenticated Vercel source viewer. SHA1 before integration exactly matches source inventory 70274b28ee948f6ba5c2a55324d2b55588b66aac (13423 bytes). Canonical source now retains Google owner restriction, PKCE/nonce, original callback and session-cookie path, and bounded HMAC fallback; adds the tested account/device and downloads routes. Actual credential values were never read or committed. google-auth[requests] requirement restored from deployed source. Worker/D1/OAuth configuration remains unchanged; do not deploy the older Worker source blindly.

After Cloud login, a Desktop download banner links to downloads.html. The authenticated downloads_list action validates the existing Google session via Worker before every cached/list read. Metadata comes from fixed public GitHub Releases, Actions artifacts and workflow runs. No browser API key. Catalog supports pagination, download/expired/error states, checksums and explicit Actions login requirement; public Release links remain public because this repository is public.

Windows workflow emits installer SHA256 and commit/version identity, uploads actual files and publishes a separate per-run prerelease with direct installer, original artifact ZIP, downloads.json and SHA256SUMS.txt. It never executes uploaded artifacts or overwrites a published release. Only successful same-repository trusted-branch runs can publish; the privileged token is scoped to a separate publisher job.

A generic workflow_run publisher watches all workflow names, including future names; catalog reads all artifacts independently. GitHub only activates workflow_run files on default main, so general automatic Release publishing requires adoption there. Direct Windows downstream publishing already works on the unified branch. Failed builds without uploaded files appear only in workflow history. Artifacts expire per GitHub retention; published Releases provide durable public downloads.

Historical source pins are unchanged. Active asset-manifest.json pins reviewed unified static inputs; scripts/update_asset_manifest.py is an explicit authoring step, never a build-time repin. Offline build/verification uses active pins; use --manifest docs/hybrid/production-baseline.json explicitly only to verify a historical checkout. Never run historical recovery over the new interface.

Validation records will be appended after CI, Windows publishing and deployment inspection. Chromium launcher exists locally but its binary is unavailable; the new browser fixture is wired to Windows Edge CI instead. Browser fixtures do not prove a real Google login or Windows installer clean-machine acceptance.

## Verification at code commit 70f673b

- Safety push: https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47257234918 SUCCESS. Safety PR: https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47257242395 SUCCESS. Python total144, existing18 Node tests plus20 evidence/folder assertions.
- Source recovery push47257234882 and PR47257242587 SUCCESS. Active141assets and174tracked-file standalone source package/build pass.
- Preview dpl_B9mNcwffCdaWMRU9nCxByHUXV5yq is READY and pinned to Git SHA70f673bd0266f74dec00f01f1165de7a3f6dc847. Build logs verify141assets without network hydration. Browser observed downloads.html login gate; no application console errors (browser-extension metadata error excluded).
- Windows run47257234844: Windows Edge Download fixture passed login gate, direct-installer fixture, expiry, text safety, filter, pagination, mobile layout, errors, revoked session, Cloud shortcut and zero external requests. Installer packaging and publication subsequently completed successfully; see actual release evidence below.
- Preview has no Production Google credentials/callback configuration; no live Google login or authenticated runtime catalog claimed there. Existing Production callback is deliberately preserved; no auth configuration broadened. Keep Production unchanged until reviewed promotion.

## Actual Windows release and file verification

Windows workflow https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47257234844 completed SUCCESS for both windows-x64 and publish-downloads. Published immutable prerelease: https://github.com/hungle2006/AI-powered-writing-office-for-journalism/releases/tag/build-47257234844-1-70f673bd0266 .

Actual NSIS installer is3559510bytes, version0.30.1, Windows x64, from70f673bd0266f74dec00f01f1165de7a3f6dc847. Direct asset: https://github.com/hungle2006/AI-powered-writing-office-for-journalism/releases/download/build-47257234844-1-70f673bd0266/installer-15805688388-AI-Writing-Office-Desktop_0.30.1_x64-setup.exe . EXE SHA256:7fe9ba5f5b9f89193a91d224a8b047b25932fa14a824ba2bb2fc26538730bd28.

Original artifact15805688388 is3922941bytes, expires2026-12-18, ZIP SHA256888c3c9becb6d9ae8477aeac091fffdaad2c28ae001f652a3263797180f2be70. Downloaded the actual ZIP, independently checked its digest against GitHub, then verified EXE bytes/size against desktop-build.json and installer-sha256.txt. No installer execution or clean Windows installation was claimed.

Release also contains downloads.json, original ZIP and SHA256SUMS.txt. Direct Release asset digests match inspected artifact bytes. Windows Edge passed both folder research and Download fixtures; Rust2tests passed. A closing UI fix removes inherited global theme overrides and uses SVG icons, and avoids recommending failed workflow artifacts as the main Desktop download. It does not change Desktop binaries or authentication. Source/build regression is checked again on the closing commit.
