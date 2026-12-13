# AI Writing Office maintenance and release runbook

## Where to make changes

| Concern | Source of truth |
| --- | --- |
| Same-origin browser API, OAuth and authorized Cloud bridge | `web/vercel-office/api/cloud.py` |
| Worker HTTP connection reuse and framing, not policy | `web/vercel-office/worker_transport.py` |
| Harness exact preview, claims and effect routing | `web/vercel-office/harness_runtime.py`, `harness_contract.py` |
| Model choice advice and context contracts | `harness_tool_advice.py`, `harness_context.py`, `harness_profiles.py` |
| Durable lifecycle, owner scope and SQL | `backend/cloudflare/workflow-runtime.mjs` and corresponding Worker tests |
| Browser controls vs. pure readiness and polling comparison | `public/harness-ui.mjs` vs. `public/harness-state.mjs` |
| Provider transport and request-local latency | `web/vercel-office/live_ai.py`, `harness_performance.py` |

Keep request data, routing and acceptance logic separate. Compare the provider-visible plan **before** approving a canary; consent and quote/evidence checks should not move into a transport or UI helper. Preserve saved workflows, deployments and published installers when deleting confirmed unused source.

## Before and after releasing

1. Verify the exact GitHub main SHA, canonical Vercel alias, Worker active version and D1 binding. Keep the two previous immutable releases; do not reset or migrate a database as part of a code rollback.
2. Run local engine and AI safety, Mobile WebKit and Hybrid source recovery when their files change, plus the focused transport and Harness fixtures. Keep the mobile manifest pinned; update only affected assets with deliberate cache-busting.
3. Verify public Cloud health and authenticated Harness list/get, inspect a completed previous workflow and confirm reopening does not dispatch. When acceptance needs a live model, use one exact Free Only preview, verify provider route/model, terminal signal, ledger and tokens when reported; reconcile an ambiguous outcome rather than retry.
4. After a regression in routing, owner scope, ledger, provider spend or checkpoint parity, stop new sends and restore the verified Vercel alias and/or Worker version. Keep D1 rows and original approvals. Confirm old checkpoint reads and reconcile any in-flight request.

## Warm connections and latency

`OFFICE_WORKER_KEEPALIVE_ENABLED=1` only opts in Vercel-to-Worker HTTPS reuse on a warm instance. Bound idle sockets to four per instance; a socket idle at least eight seconds is ineligible for reuse. No keep-warm resources, redirects, automatic reconnect-and-replay or provider connection changes. The only second POST remains the existing pre-dispatch OIDC verifier fallback, using the same body. If the flag is disabled or a previous Deployment is restored, the original transport is used. Python requires consuming the response before reuse ([Python HTTP client docs](https://docs.python.org/3.12/library/http.client.html)); warm instance reuse is conditional, not a claim about separate invocations ([Vercel connection pooling guidance](https://examples.vercel.com/kb/guide/connection-pooling-with-functions)).

The Gemini upstream first-text measurement is request-local `h_upstream_ttft_min`: first usable non-thought SSE text. If the same Harness request contains multiple model attempts, it is the minimum of their independently measured first-text durations. No metric if there is no usable text. It is not browser TTFT, not proof an interrupted stream completed, and not written into prompts, diagnostics or checkpoints. No provider mode, output, token caps or terminal validation changed.

## Not enabled by this release

P1-B is **not** a background executor yet. An owner-authorized browser request remains necessary to initiate new model work. A future wake should reuse D1 as authority, reserve quotas under the same atomic claim, and never replay an ambiguous provider request. Validate actual free-tier resources and four-axis per-provider limits: documented headers may expose fewer than RPM/TPM/RPD/TPD. Do not hard-code guessed quotas. New provider streaming and representative Production P50/P95 remain unverified.

### Harness memory deployment and retention

Release the Vercel caller that binds a memory viewer to the authenticated session
before deploying the corresponding Worker. The Worker scopes reads and atomic changes
by owner, project, data version, expiry and the persisted private-note session. It uses
its existing D1 table; no data migration or new storage service is needed. Roll back the
Worker before rolling back the Vercel caller to preserve legacy access.

Expiry is a visibility boundary. Reading the list does not physically delete expired
records, revive old IDs, or count expired records against the active-note limit.
Do not assume an archival or purge policy: define and approve physical retention
separately, without deleting existing project or research data.

### Safe styling cleanup

Compare under the same route, viewport and state (including focused controls and mobile navigation). In an existing stylesheet, an earlier declaration can be removed when a later declaration repeats the exact selector, media/supports context, property, value and importance. Leave fallbacks, layer/scope changes and candidate dead selectors alone until their behavior is verified. Bump only touched stylesheet URLs and update the pinned manifest.

Baseline `fd83275`: audited 699 tracked paths and 414 code-extension files (including tests and the pinned generated renderer). Removed 253 repeated declarations across five Production stylesheets, including 20 emptied rules. The 32 Production stylesheets fell from 649,753 to 645,068 bytes (4,685 bytes, 0.72%); the tracked code-extension group fell by 4,634 bytes, after HTML cache keys. This does not meet a 50% reduction. The two byte-identical cross-package files are intentional: the separate CSS release and Python preview/Vercel entry points each read their own copy. Do not delete assets, test fixtures or published artifacts to meet a source target.

### Retired 3D dock styles · 13 December 2026

Baseline: `a48414481de527754e616bf5e588d533d2217ebc`, after the smaller
3D dock shipped. A tracked-file inventory covered 720 paths. In the served
frontend, HTML and script references were checked for the retired dock
settings, groups and menu. The active light and roster controls remain.
Remove only selector branches that require an absent control, retaining
the declarations and ordering of the branches that still match. Do not
drop nested alternatives when doing so could change selector specificity.

This pass removes 49 unused rules and trims obsolete branches in six
other rules, from six loaded stylesheets. Public CSS decreases from
650,448 to 644,527 bytes (5,921 bytes; 0.91%). HTML changes are cache-key
updates only. The asset manifest must still verify exact output bytes.

Keep generators, historical 3D fixtures, archived themes, desktop assets,
migration files, and tests with a separate consumer outside this cleanup.
For any future removal, search not just imports but dynamic markup, CSS
composition, packaging, workflows and standalone tooling. If a candidate
has uncertain consumers, keep it until there is a specific proof.

Method references: [GitHub's surgical refactoring guide](https://github.com/github/awesome-copilot/blob/main/skills/refactor/SKILL.md)
and [Addy Osmani's review checkpoints](https://github.com/addyosmani/agent-skills/blob/main/skills/code-review-and-quality/SKILL.md).
Read as guidance, not installed as a dependency or run as a script.

### Project cleanup skill and orphaned stylesheet

Use [office-code-cleanup](../../.agents/skills/office-code-cleanup/SKILL.md) for
future behavior-preserving cleanup. The skill synthesizes the five linked
public references and project constraints; it runs no third-party installers.

On the `13fb13c` baseline, `craft-studio.css` had only one tracked
reference, its release-inventory entry. The active web entrypoints did not
request or load it in 22 browser views, including the three index modes.
A deliberate local request was detected by the capture. Desktop packaging
copies an explicit set of independent inputs and did not consume this
stylesheet. No release script loads it as CSS. Removing the unused asset
reduces the public package by 10,672 bytes and leaves one fewer manifest
entry. Other renderer and historical resources are unchanged.
