# P1-B: durable background execution checkpoint

## Current acceptance boundary · 2026-12-16

This section supersedes status wording in the historical receipts below. It
does not replace those receipts or change any flags.

| Scenario | Evidence | What remains |
| --- | --- | --- |
| Offline background execution | Live: the original Statistics pilot completed after its tab closed and its saved result reopened without re-running. | Do not generalize to models, elapsed-time guarantees or other tools. |
| One model step | Historical live: one explicitly approved Free-only writing step completed after its tab closed, reported 310 total tokens and reopened read-only. | This was one step in one browser profile, not a two-stage workflow or full browser termination. |
| Dependent model approval and recovery | Isolated Workerd/D1: [#268](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/268), [#270](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/270), [#291](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/291). Exact grants are independent. After expiry and restart, the second step has zero attempts and no admission until re-preview plus new approval. After a simulated admission, pause/resume can recover one recorded result without replay. | Repeat with real, separately authorized calls after tab/browser closure; verify recovery from a separate device without reusing consent. No inference was performed in these fixtures. |
| Status on tab return | [#292](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/292): canonical release serves the refresh code. Browser fixtures read the active checkpoint once on return, none while hidden or after completion, and never dispatch a step. | A UI read is not an inference or a live background-runtime receipt. |

### Remaining live gate

1. Save an explicitly authorized synthetic two-step plan on the existing
   owner account. Saving does not authorize model use.
2. Preview and obtain separate, exact authorization for step 1. Close the
   tab before its claim, then record the single claim, admission, outcome,
   token usage and durable checkpoint. Verify the route remains Free Only.
3. Reopen read-only; use the actual saved result to preview step 2. Only a
   new exact authorization can start it. Close the browser before its claim,
   then recover from another authenticated device. Confirm one admission per
   authorized step, no replay, and an unchanged first checkpoint.
4. Verify live independent-session controls and recovery separately. Never
   resubmit an unknown outcome. Prefer reconciling the original request
   ledger. Record timing as a measured sample, not an SLA or benchmark.

The Scientific Writing Factory is a separate end-to-end gate. A synthetic
two-step success cannot establish source-backed draft, review, targeted
revision, human sign-off or export.

## Historical live Production receipt · 2026-12-13

- GitHub main and Vercel canonical alias: `8ebafd07c102b45246a091732fbd77fb00996c70`
  (READY `dpl_EKAzhTt8rbrcrS8d7MWdnQ4JEQ9H`, [PR #97](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/97)).
- Cloudflare active Worker `e4180916-bf90-4d37-957f-ec5beafdf37a`; one `*/5 * * * *`
  Cron on the existing Worker, existing D1, no added queue. Workers Free was confirmed
  for this account. No paid resources were enabled.
- Owner explicitly approved a single offline Statistics node with `[2,4,6]` and no
  model payload. Its app tab was closed at 00:51:30 UTC. Direct D1 read before
  dispatch showed zero attempts. A background claim appeared at 01:00:08 UTC and
  finished at 01:00:09 UTC: mean 4, one attempt, one background claim, zero AI calls
  and tokens. The authenticated UI reopened 1/1 with mean 4 without redispatch.
  The first wait includes Cron propagation; it is not a scheduler SLA.
- Exact main CI: Local engine and AI safety `49047645489`, Hybrid source recovery
  `49047645504`, Mobile WebKit `49047645463`, all passed. This live receipt
  proves the offline pilot only. Cross-device control, real Worker interruption,
  provider/model background and dependency-based continuation remain unaccepted.
- Rollback: remove the Cron and disable wake flags first. The disabled version
  `bc3fa630-4097-42db-a740-60f1ffec87e8` and Vercel
  `dpl_4vcB6JZzSmsVFALPcW9KS337SNvh` retain the merged code with the pilot off.
  Preserve all D1 grants/checkpoints. Never replay an uncertain effect.

Historical pre-pilot baseline: `103c5487a80626b79709c214ccf6ac8380cc81dc`.

## Immediate wake: second live offline receipt

On 2026-12-13 at 10:46 UTC, the released signed immediate wake handled one
independently approved Leo Statistics step, with fixture values `[7,11,15]`.
The receipt was approved at 10:46:40, claimed at 10:46:42, and saved at 10:46:43.
The Harness tab was closed after claim and before the checkpoint. A later
read-only check of the same D1 receipt confirmed mean 11, one attempt, one
background dispatch event, zero model calls and zero AI tokens. This did not
rerun the workflow. The existing Cron remained a fallback.

This is one measured immediate-wake sample, not a latency benchmark. It
does not establish claim after tab closure, whole-browser shutdown,
multi-device controls, provider execution or background continuation of
dependent nodes.

## Implemented in the offline pilot

An additive D1 approval receipt, keyed to an existing Harness node, records the
current owner, job/node versions, preview digest and a short absolute deadline.
Approval is not dispatch; it cannot grant a provider or mint a browser session.
Identical approvals do not extend expiry. A live exact receipt blocks
re-preview (including from a stale tab), while its checkpoint remains readable.
After expiry a fresh preview is available. Pause/cancel, a job version change
or a project revision change invalidate older approval.
The flag defaults off and the pilot accepts only independent offline statistics
without selected memory. Owner-scoped discovery returns at most two task IDs
and their exact preview digests. The background claim checks the live receipt
inside the same SQLite update and owner concurrency cap as manual execution;
a duplicate wake or racing manual request cannot acquire a second lease.
An expired lease still becomes `outcome_unknown` and does not auto-replay.
The authenticated Harness API accepts a distinct `background_approve` after
exact preview. A Worker Cron handler discovers bounded ready receipts and signs
the exact candidate list for the canonical Vercel ingress. Vercel reuses the
manual Python executor and existing service-authenticated bridge. The Worker
derives the sole eligible owner from the current Google allowlist and validates
the exact receipt and operation scope. It never sends a session, a payload or
vault data to the wake ingress. Duplicate wake delivery cannot acquire another
lease. The worker service can read only its approved node, not peer drafts or
checkpoints. It does not use the interactive workflow getter, which can
reconcile other tasks' leases. Returning a completed wake receipt needs no
extra workflow read. Flags are off by default in source; only the scoped pilot is enabled in Production.

Local integration tests run the JavaScript wake and scoped D1 adapter over
SQLite, verify its signature in Python, compute offline statistics and read
the saved checkpoint after a duplicate wake. This is not a live closed-tab
test or a verified Cloudflare trigger. The Vercel UI option applies only to
one explicit eligible offline Statistics step, not multi-step/model work.

## Release and expansion gates (historical checklist)

- Verify account plans and headroom independently before adding any Cron
  schedule. Validate migration on isolated D1, unchanged bindings and exact
  Worker module digests. Keep Production flags off until health gates pass.
- Generate one dedicated wake signing secret in the secure environments. Do
  not reuse the existing Vercel-to-Worker HMAC key. Verify valid and invalid
  service auth across canonical deployments without recording key material.
- Install the handler and verify live signed delivery, staged disabled by
  default. Use only one existing Worker schedule with a polling interval
  shorter than the 15-minute exact grant TTL. If the grant expired, re-preview
  and approve explicitly. Rollback: disable wake flags/schedule first, revert
  Vercel alias and Worker version, keep D1 grants/checkpoints and reconcile
  completed effects without replay.
- First prove the offline canary on existing free infrastructure with the tab
  closed. Extend effect scopes only after exact payload, quota, vault approval,
  cancellation and uncertain outcome recovery tests. Never replay an unknown
  provider result or silently approve a payload containing new dependencies.
- Check D1 migration and rollback in an isolated environment, verify unchanged
  P1-A+ workflows, free-only limits and a scoped Production canary. Record exact
  main/deployment/Worker identifiers and browser-close evidence before completion.

To test the receipt locally: `node --test backend/cloudflare/*.test.mjs` and
`python backend/cloudflare/test_schema.py`. Verify manual/worker execution
parity with `python -m unittest discover -s web/vercel-office -p test_harness_runtime.py`.

## Local workerd runtime rehearsal

The integration branch was synchronized with Production `8dd5f836`, while
leaving the production Worker, database, flags and schedule untouched.
`tests/harness/workerd_background_smoke.mjs` runs the actual
`worker-google.mjs` scheduled handler in workerd/Miniflare with a disposable
D1 binding. All outbound calls are intercepted locally. It proves no wake
before approval, one exact signed candidate after approval and one shared
lease across manual and background claims, with no further delivery after
claim. It also tests that a paused grant is not delivered, resume cannot reuse it, and cancellation suppresses a newly approved grant. D1 loads the real migrations and verifies the live grant index.

Keep the Production compatibility settings (`2026-11-01` and
`fetch_redirect_error`) in the release manifest: the rehearsal without the
flag failed at the no-redirect fetch before delivery. Do not remove the
redirect guard to make the probe pass. The rehearsal does not verify
production Cron propagation, Free plan headroom, Vercel receipt or
closed-browser completion.

Run with Node 24 and Python 3, installing the local-only test dependency into
a disposable directory (nothing added to the application dependencies):

```sh
workerd_test="$(mktemp -d)"
npm install --prefix "$workerd_test" --no-save --no-audit --no-fund miniflare@5.20261208.1
node tests/harness/workerd_background_smoke.mjs "$workerd_test"
```

### Recheck dependency reviews before selecting a wake candidate

With the background-model lane enabled, the Worker still selects at most one
candidate per wake. Its candidate query now excludes model steps whose
predecessor is missing, incomplete, rejected or marked for revision. A held
model no longer consumes the only slot ahead of independent approved work.
Discovery, model capsule creation and the atomic claim share this dependency
predicate. Discovery does not acquire a lease or weaken claim-time checks.

The local SQLite regression starts with both a model and an independent
Statistics step approved. After a predecessor is rejected or marked for
revision, discovery selects Statistics, and a stale model claim is denied
without incrementing attempts. An approved, completed predecessor restores
normal ordering; an incomplete predecessor remains held. No model was called.
This is source/fixture evidence only, not a deployed Worker or Production receipt.

### Late model receipt after an unknown outcome

An isolated workerd exercise expires a claimed model lease, then records a
completed draft through the already-admitted ledger request without saving a
Harness completion. After a Worker restart, two authenticated fixture sessions
recover the same draft, current state and review requirement from D1. The
current error is cleared, the historical timeout event is retained, and there
is still one attempt and one admission. No provider inference, production
approval, or production flag change is part of this rehearsal.

### Transient checkpoint read during a background wake

A signed wake still validates its complete candidate list before any effect.
When one candidate's scoped checkpoint read receives a transient HTTP error
(429, 502 or 503), it is held without taking a lease. Another already-approved
candidate in the same bounded wake can continue. If no candidate ran, the
Worker still sees the read failure. Claim and completion acknowledgments are
not treated as reads; a lost write reply is never retried by this path.
Tests exercise isolated receipts and make no model or live owner request.
