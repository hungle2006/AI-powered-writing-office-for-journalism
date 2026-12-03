# Hybrid Device Engine and Windows Desktop preview

## Source and verification
- Registry/gateway commit 58badc79dd5af3c7d8f5856dca168f625ed0ff4e; CI https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47148584643 completed successfully.
- Device web UI commit 5dd04682c38e93d6ce7d49fda939aa85ec799f5a.
- Desktop source commit f2910cf6f676a6eb1118fc6b94a108476b7dda00; Windows build https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/47149065117 (check status and artifacts; build triggered, no clean-machine install acceptance).
- Vercel device preview https://ai-writing-office-qci8bptpt-hope-1091.vercel.app/devices.html; build tested existing gateway/AI/evidence regression. No production promotion.

## Design and limits
Pair code 256-bit random, stored SHA256 only, expires after 10 minutes, single atomic redemption. Device token also 256-bit, hashed in D1, seven-day expiry, limited to pair/heartbeat/disconnect; owner list/revoke through existing cookie-scoped Cloud route. Heartbeat online window 120 seconds; desktop sends idle heartbeat only every 60 seconds after explicit consent. No cloud command to read or execute local files. Device limit five active/pending, twelve creates per owner per rolling day. Migration is additive, not deployed. OFFICE_DEVICE_ENABLED defaults off. Review existing Cloud Worker OIDC configuration and migration compatibility in isolation before enabling; no new remote resources or production data mutations.

Desktop uses Tauri 2 packaged frontend with File API explicit picker, no arbitrary native folder permissions; CSV summary (floating point, not scientific Decimal evidence) and validated Evidence Pack JSON draft review run locally. No automatic file upload. Native client fixed to production host, cannot pair to preview or existing production until compatible server is released. Device token only in process memory, re-pair after restart. No remote webview, fs plugin, shell plugin, arbitrary URL command, Ollama or local model. Installer workflow builds unsigned NSIS x64, checksum and upload artifact; check artifact availability. Windows native folder grants, reparse-point safe traversal, Windows document parsing, task synchronization, offline conflict handling and keychain persistence are not implemented. Need clean Windows installation and interactive file permission tests, dependency locking, code signing before release.

References: https://v2.tauri.app/distribute/windows-installer/ ; https://v2.tauri.app/security/capabilities/ ; https://developers.cloudflare.com/d1/worker-api/d1-database/ ; https://learn.microsoft.com/en-us/windows/win32/fileio/reparse-points-and-file-operations .
