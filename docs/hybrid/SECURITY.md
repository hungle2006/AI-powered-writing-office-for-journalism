# Security

## PR #5 — release hardening (candidate, not deployed)

- Strict UTF-8 JSON at Vercel gateway: reject duplicate keys, non-finite numbers, lone surrogates, invalid/truncated lengths, ambiguous transfer encoding, invalid actions before dispatch. OAuth rejects repeated state/code and empty/oversized subject.
- Preview Worker reads a capped body stream, validates UTF-8/JSON/content type and refuses retired lookup/register/issue routes (and unsupported Google issuance). Existing sessions in fixtures are not proof of Google authentication.
- **Critical release blocker:** Git Worker is still preview OIDC + legacy session table; current serving Worker uses recovered Google/HMAC contracts. Do not overwrite deployed Worker with this candidate. Isolated environment with compatible identity, dedicated OAuth setup, D1 migration/acceptance and actual provider verification remain mandatory. Public rule-based editorial/demo endpoints remain bounded but unauthenticated; distributed rate limiting and production profiling are open. No claims of complete security.

## Checkpoint 04/12/2026

Only an explicit provider 429 rejection permits automatic fallback; 503 and ambiguous failures never replay. Complete model responses must carry finish_reason=stop and stay within output/byte limits; blocked, partial and malformed output fails closed. OpenRouter foundation also rejects paid model IDs despite accidental operator approval. Both legacy graph live modes are disabled so arbitrary base URL/client retry cannot bypass approved account controls.

Canonical account/device HTTP routes preserve same-origin POST, scoped secure HttpOnly cookie and owner derivation from verified session. Features remain off by default; real deployed identity/quotas require isolated acceptance. HTTP tests use local controlled upstream, not live provider calls. Oversized padded requests are rejected before quota reservation.

Offline package uses Git-tracked paths only and rejects source symlinks/hidden inputs, excluding untracked secrets and research outputs. It does not scan all tracked source for secrets; review changes before commit. DOCX/Markdown/LaTeX/BibTeX export requires exact selected-content SHA acknowledgement, records provenance and escapes untrusted text. No external compilation, network transfer, fabricated metadata or publication permission is implied.

2026-12-03 milestone: directory-descriptor/no-follow file reads, regular single-link files only, bounded reads/CSV/scans, output outside source, exclusive private JSON output, private application state, owner-scoped SQLite operations and fenced leases. External tasks pause, so documents cannot invoke a tool/provider through this engine. SQLite owner predicates are isolation primitives, not authentication. State requires an app-owned directory; Windows is unsupported and fails closed. Filename filtering is defense in depth, not proof a file contains no secret. No transfer API is included. Do not add one without content preview, explicit per-content consent, verified identity and provider/account policy checks.

Foundation routing now only permits fallback on explicit 429 rejection. 408/500/502/504 propagate for explicit review; no automatic replay after an uncertain completion. Persistent provider circuit/quota/idempotency and existing account integration are still open release gates.

Public repository: never commit real API keys, OAuth secrets, session tokens, private files, research data or user-generated drafts. Keep secrets in server env/OS vault. Folder access explicit, read-only, exclude sensitive files; no arbitrary code execution. Treat file text as untrusted evidence, not instructions. Explicit consent before external API or Cloud transfer. Free Only fails closed without verified account/model allowlist; provider-side spending limits required. Validate identity and ownership at every job/artifact endpoint; restrict fixed provider hosts, no arbitrary base URL from browser. Do not log prompts, credentials or confidential evidence.
