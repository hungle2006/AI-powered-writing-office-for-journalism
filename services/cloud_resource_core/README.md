# Cloud resource orchestration (staged)

`core.mjs` is a pure candidate planner for 14 **logical slots**, not ten
servers. It does not start a provider, send a query, make a model call, or
reserve quota. A planner result is not permission to execute.

| Provider | Existing role / boundary |
| --- | --- |
| Local Engine | Prefer an explicitly paired, fresh, enabled local observation; do not inspect cloud if it can serve the capability. |
| Appwrite | One staged statistics candidate; never route without verified organization-wide execution and compute. |
| Fermyon | Pure citation/knowledge candidates only; no entitlement or deployment assumed. |
| Cloudflare | Primary keeps the existing Worker/D1 queue, with Browser Run only an inactive Primary candidate. Second is intelligence advice only; not a queue, browser, or automatic fallback. |
| Render | Reuse the existing Free SearXNG deployment for the approved arXiv flow. The document slot is unprovisioned. |
| Northflank | Lightweight HTML reader and metadata connector candidates only. No separate queue or assumption that either runtime is available. |
| Modal | Both logical slots are in maintenance. Planning never consults Modal health or quota and cannot choose it, even if an old receipt says ready. Existing adapter configuration is unchanged. |
| GitHub Codespaces | Development and testing only; never a Production job target. |

## Staged Cloudflare Browser Run Free budget

Cloudflare documents a [600-second limit per UTC day](https://developers.cloudflare.com/browser-run/limits/).
`browser-run-budget.mjs` requires fresh usage and independent hard-stop proof
for the exact server-pinned Workers Free account. It does not collect that
proof itself. Missing data, active sessions, a paid plan and prior-day
observations cannot reserve compute. Refreshes may only shrink the same day's
local limit; reservations are indivisible and cannot span the reset. The next
day requires a fresh provider proof, not just a local clock change. Admission
uses one atomic write to reject snapshots observed after the admission clock and
to leave a whole-second margin before reset, since the clock is floored to
seconds. The future adapter must still check time again at dispatch and enforce
the session deadline. No binding,
credentials, browser calls or Production migration are included. One outstanding
reservation occupies the Browser Run account until a matching, independently
verified terminal receipt is recorded. This survives UTC rollover. Unknown
cleanup, incorrect scope and replayed cleanup receipts do not unblock it.
Confirmed cleanup never refunds booked seconds. A new reservation for the same
account waits 21 integer seconds from confirmed cleanup across UTC rollover.
That conservative floor accounts for timestamp rounding and the Free limit of
one new Browser Session every 20 seconds. It only coordinates this application's
own jobs, not launches elsewhere in the Cloudflare account. The future browser
adapter still needs verified provider rate-limit signals, exact durable claim
binding, one attempt per reservation and confirmed server-side session cleanup.
A cooldown result must not switch providers or retry an uncertain attempt.

## Non-AI admission

`backend/cloudflare/cloud-resource-budget.mjs` and its staged D1 migration
provide atomic, provider-pool capacity accounting. All nodes sharing an actual
account budget must map to the same pool and units. A single conditional write
prevents concurrent nodes from both consuming the last capacity. The admission
ledger is not a job queue, not an AI token budget, and stores no queries, URLs,
documents, credentials, or outputs. Its job IDs are opaque server-side digests.

Admission is off by default. `reserved` means one known durable reservation,
**not** a request dispatch, billing assurance, or instruction to use a provider.
`held` must not dispatch. `unknown` also must not dispatch, release, switch
provider or retry. The durable job ID must survive retries and route changes;
a new ID cannot be issued to bypass a held or uncertain receipt. There is no
automatic refund, release, quota refresh, expiry deletion, or schema activation.

Before wiring this to a live adapter: verify actual zero-cost hard stops, derive
pool/units on the server, validate monotonic provider windows, bind the same
exact approval and durable job claim to dispatch, reconcile unknown outcomes,
and define a retention policy that preserves replay protection. Do not apply
the migration or provision services until these gates and controlled live
acceptance pass. This branch does not alter Production configuration.

Run `node --test services/cloud_resource_core/core.test.mjs backend/cloudflare/cloud-resource-budget.test.mjs backend/cloudflare/browser-run-budget.test.mjs`.
The SQLite fixture runs two independent connections and a lost-write-ack case;
the Workerd regression suite repeats these checks on a local D1 instance.
Neither fixture is a Production or provider receipt.


### Staged one-shot outbound grant

`authorizeBoundCloudDispatch` is staged for already-claimed background
Statistics and request-unit capacity only. The trusted caller supplies exact
scope and the SHA-256 of the admitted outbound operation/body. Both capacity
reservation and the later one-shot grant check the current owner, workflow,
task, request, lease, prepared-input digest, and version in the same SQL
write as the effect. The existing Harness must still report an unexpired
background approval and a matching project revision, with the job queued
and the node computing. Foreground claims are ineligible. A server-derived
job key stays stable across provider or lease changes; only hashes are
stored in the capacity ledger, never task bodies or lease tokens.

Both writers fail closed on stale scope. The second writer also validates
current proof and remaining safe budget; its cutoff is checked after D1
replies. Only an acknowledged conditional write within that cutoff yields
`dispatch_granted`. A read-back, dropped response, expired grant, or duplicate
cannot grant again or authorize fallback. A cancellation before the grant
write prevents the grant; a cancellation after grant is not an instant
remote cancellation.

The helper does not call any provider, reconcile results, or change the
canonical Harness route. A future adapter still needs explicit permission
for the exact outbound bytes, a pinned service, verified provider quota
(including Appwrite compute, not only request count), an immediate and
bounded transport, and validated checkpoints/held outcomes. Do not apply
this schema to Production from this draft.

### Staged Appwrite organization budget

An internal test pool uses one `appwrite-org-<id>` key per organization, not
one per project or Function. The same D1 reservation must fit both the
execution count and the remaining compute allowance for the same billing
period. A missing compute allowance is not zero usage. The trusted proof
producer must conservatively account for all projects' usage and builds in
that organization, including in-flight and unconfirmed work not yet
reported. No proof producer or Appwrite credential is configured here.

Each one-shot Statistics fixture consumes one execution and reserves
30,720 decimal MB-seconds (1,024 MB × 30 seconds), above the provider's
documented 512 MB Free execution memory. The request must also fit before
the billing period rolls over. This is a conservative application hold,
not measured provider usage, a billable amount, or permission to build a
Function. Builds use a different Free specification and draw from the same
GB-hour pool; provision/build approval and headroom are separate gates.
Both meters are rechecked before grant. Uncertain or expired grants do not
release either meter. No Appwrite API is called by this helper.

Official references: [Appwrite Free plan](https://appwrite.io/docs/advanced/billing/free),
[Appwrite compute and build limits](https://appwrite.io/docs/advanced/billing/compute).


### Appwrite observation boundary (staged)

The offline normalizer accepts only the current organization aggregation,
bound to the organization and aggregation IDs of an already authenticated
reader and to independently known billing-cycle bounds. Required execution
and build counters must appear once as numerical observations. Missing,
duplicated, stale, externally conflicting, project-scoped or non-Free
inputs are held. The evaluation threshold is 75 minutes from actual
usage coverage (not the record's update time), bounded by the cycle end.
This is not a guarantee of metering freshness or a signed quota receipt.

The normalizer does not convert GB-hours to MB-seconds, publish a D1
budget, confer a dispatch grant, or contact a provider. A Workerd fixture
uses synthetic execution headroom to seed the existing D1 ledger and
explicitly proves dispatch remains held with unknown compute. Publishing
real remaining compute, verifying a hard stop and lifecycle, and authorizing
an exact private Function execution remain separate gates.

### Staged pool pause control

New budget rows start paused, even after a verified quota refresh. The
internal `setCloudResourcePaused` helper applies a compare-and-set on the
server-pinned pool and expected policy generation. Resume requires current
hard-stop/usage metadata; Appwrite additionally needs a compute limit.
No HTTP route or owner control is wired by this candidate.

Both atomic reservation and one-shot grant check the pool state. The grant
also requires the original reservation generation. A pause followed
immediately by a valid resume does not revive a pre-pause reservation.
Quota refresh and cycle rollover do not unpause the pool. A pause is not
a remote provider cancellation: already-issued attempts remain subject to
their original receipt and hold policy. No refund, alternate dispatch,
replay, new key, or Production migration is performed. Appwrite Server SDK
credentials must also be revoked or expired to stop their use at the
provider; a disabled Function is not a complete provider-side kill switch.

### Staged route → durable admission

The candidate planner accepts only server-pinned account and deployment
identities plus fresh health and matching Free quota observations. A
provider-wide balance does not authorize an account or the wrong unit. Split
providers are never polled by this pure function. If the task already has an
approved route, only that exact node, account, deployment, pool, unit and
size are considered; an unavailable route is held rather than switched.
Appwrite requires one execution and the conservative compute allowance for
the same organization, with room left before reset.

The internal `authorizePlannedAppwrite` helper is separate from the serving
Worker's entry point. The trusted caller provides the exact serialized
`[owner, preview]` already bound by the Harness prepared digest and grant.
The preview must carry the same owner/workflow/task/request, pinned account,
Function and deployment, wire digest, deadline, meter units and approved
execution time bound. It is not reserialized by the Worker. The helper
clamps the grant to current health/quota evidence and uses the existing
D1 lease and one-shot admission. The generic writer rejects Appwrite
pools and nodes; a scope mistake does not fall through to a grant.
A missing or changed preview makes no D1 write; a paused pool still fails
the atomic write even if the snapshot was ready. The Production preview
UI, credential and transport are not wired by this draft.
A provider call must additionally use the same pinned credentials, route,
bytes and hard deadlines. No call, fallback, retries, token, Function,
resource flag, endpoint, migration application or deployment is included.
The Workerd tests use hand-built observations and a disposable D1 only.

The additive migration test starts with an existing synthetic owner, draft,
workflow and saved Statistics checkpoint. Reapplying the SQL in disposable
SQLite leaves those rows identical and creates no budget or reservation.
The rollback posture is to keep the old Worker and leave the additive
ledger untouched; migration application on Production is a separate explicit
decision, not part of an application release.

### Guarded refresh of a staged Appwrite pool

The ledger writer accepts a validated organization observation only alongside
an independent, expiring upper bound on execution and compute usage, including
reporting lag, external activity and unconfirmed builds. The bound must cover
the exact organization, aggregation and cycle and must not fall below any
reported usage. No reader or automated attestor is configured. A read-only
console observation, even one reporting zero use, is not sufficient.

For each meter the write uses the lesser of the operator's cap and the unused
provider allowance after that upper bound. Local reservations then consume the
shared pool atomically. Same-cycle refreshes can only lower (never refill)
either ceiling, and stale or overlapping windows cannot replace the current
one. A fresh disjoint cycle invalidates the old pause generation and starts
paused. An unknown write is not an authorization or an excuse to re-dispatch.
Scheduling distinguishes a paused pool, exhausted quota, unverifiable capacity,
and too little time before reset. It leaves approval and dispatch with the
existing Harness and retains local-first and no automatic provider switching.

The Workerd fixture calls this writer before consuming the one eligible
reservation through the bound Harness route. Neither the writer nor the
fixtures deploy a Function, request provider credentials, change live config,
or apply the staged migration.

### Existing Modal deployments: read-only preflight, not admission

The preflight requires independently verified startup and execution timeouts.
The remaining window must cover cold start, execution and scale-down, with a
whole-second margin. A nominal receipt expiry cannot extend either observation
past its freshness limit. This validates time only; a separately verified
worst-case cost must still include all billable phases.


`modal-preflight.mjs` checks independently verified workspace, app and deployment
identity, a private browser-only route (never Jeeves), CPU, one container with
one input, zero warm containers, bounded runtime and no automatic retries.
It distinguishes Starter credits from a separately verified **$0 net spend
limit** using [Modal's budget model](https://modal.com/docs/guide/budgets).
Both browser candidates in one Workspace share a logical pool. The function
compares a conservatively rounded upper cost per run, including load/idle
and any relevant egress, with applicable credits and workspace usage remaining,
after separately bounded unmetered consumption. A workspace is not considered
eligible merely because a user can access its dashboard.

The result is **preflight-only**, not a D1 reservation, deployment receipt or
network authorization. It does not read credentials, contact a browser app,
merge queues, or change the serving planner's inactive Modal routes. The live
adapter still requires attested provider inputs, existing Harness approval,
atomic shared-pool admission and terminal receipt handling. No extra accounts
are created or used to enlarge a free allowance.

For a pair, `assessModalBrowserPair` also rejects duplicate Apps/deployments
and any attempt to combine credits from different workspaces. A validated
pair provides one pool, one outstanding capacity recommendation, the
earliest evidence expiry and the larger single-run booking estimate. The
planner still cannot dispatch; this is not a cross-account fallback or a
provider-side limit.

For a future **manual and reviewed** CI commissioning run, repository Actions
secret names already used by the operator can be mapped independently:
`MODAL_TOKEN_ID_01` / `MODAL_TOKEN_SECRET_01` for the first slot and
`MODAL_TOKEN_ID_02` / `MODAL_TOKEN_SECRET_02` for the second. The paired
preflight and normal PR checks do not inject these credentials. Secret
presence is not evidence of token rotation, workspace identity, deployment,
permission scope or a provider-enforced net spend limit.
