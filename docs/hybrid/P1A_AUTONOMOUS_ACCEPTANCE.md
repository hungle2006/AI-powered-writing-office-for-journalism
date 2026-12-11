# P1-A · Autonomous Agent Execution acceptance

Baseline: canonical Vercel Production and GitHub main matched
`74b0c82341d6202cfaec31c000b876116c037741`, deployment
`dpl_EK4bBtZpWeb6nP4KRB5UaUq2dkJX` (rollback reference).
Do not declare P1-A complete from an advisory plan or a READY build.

## Stage 1: assisted planning and result observation

The optional Harness UI uses the existing deterministic Decision Intelligence
for initial classification. Explicit numeric data selects Leo (statistics);
an explicit DOI selects Oliver; an explicit public research query can select
Sofia on the existing Native Search index, or propose Crossref metadata if
Native Search is not configured. A separate private query can select project
evidence without sending it out. An optional Mia draft has a hard prerequisite
of a retrieved excerpt, and can hand off to Eva's existing structural review.

Suggestions are editable and never grant execution. The existing authenticated
owner, project revision, exact-payload preview, D1 claim, Free Only provider
policy, status fencing, and review controls still apply. Analysis of saved
checkpoints consumes structured outcomes, not instructions embedded in source
text. An empty match is reported as missing evidence, even when the tool step
completed. Reloading or evaluating results does not rerun effects.

Feature flag: `OFFICE_HARNESS_ASSISTED_ENABLED=1` for a separately verified
environment. Defaults off. No storage migration in Stage 1. Manual workflows
remain unchanged. No GPU or new services; the new planner/observation cost zero
AI tokens. Draft inference, when explicitly approved through existing Harness,
uses only its configured Free Only path. Neither full-web crawl nor fact
verification is supplied by this stage.

## Evidence and remaining gates

- Local SQLite integration runs the real D1 Worker queries and boundaries;
  inference/registry stubs are never evidence of live acceptance.
- Before enabling Production: verify CI on the exact head, owner-scoped use,
  and the approved public-source workflow with actual free model receipts.
- See later stages below. Full P1-A remains open until live authenticated
  acceptance and the remaining test matrix and controlled replan flows pass.
- No P1-A deployment ID, live AI usage, or live cost is recorded yet.

## Stage 2: bounded offline batch and append-only tool revisions

- Bounded mode accepts up to eight independent, previously undispatched
  offline steps at once; each must already have its exact preview. It processes
  them in order, checks a 12-second admission deadline before starting the
  next step, and halts on missing evidence, a held/unknown outcome, or a
  workflow-control change. It never calls a model, registry, crawler, or
  external publishing endpoint. It is not a background worker or a time limit
  on an in-flight action.
- Explicit assisted revisions append one new independent tool at a time, to a
  maximum of three revisions and eight total nodes; existing results, edges
  and approvals are unchanged. The existing D1 transaction writes the
  plan, revision reason/receipt and new node under a project/version fence.
  The new step still needs a separate exact preview before dispatch.
- `OFFICE_HARNESS_ASSISTED_ENABLED` must be on in both Vercel and the existing
  Cloudflare account Worker for revisions to work. No schema migration.
  Disable the feature in both environments to stop access without deleting
  history. Old v1 readers continue to use the same `nodes` array.
- Outstanding acceptance: real Cloudflare D1 for revision changes; authenticated
  Production smoke; model-backed bounded execution with workflow-wide token
  budget; full A–M acceptance. Do not widen consent or count fixtures as live.

## Stage 3: durable assisted workflow policy

Starting an explicitly Assisted workflow stores a policy in the existing
D1 plan. Maximums: eight nodes, three model requests (single attempt,
no fallback), two owner-wide simultaneous claims, and two hours to start
new work. The policy does not cancel in-flight work. Each model node uses existing provider quota gates plus a fixed envelope:
8,000 UTF-8 bytes including system text and a 4,096 output-token cap
(12,288 output tokens across three nodes). Actual input tokens and
provider reasoning/usage are not inferred from bytes; unknown usage is
not treated as zero or refunded. Legacy workflows have no new policy.
The same policy is read on reload; the enforcement is server side.

The isolated real Cloudflare D1 Stage 2 probe passed 11 checks, including
a concurrent revision race, immutable prior results and owner isolation
([receipt](../../tests/harness/p1a-d1-acceptance-20261211.json)). No
Production D1 was written and no model was called. Four viewport scenarios
passed locally in headless Chromium (320, 390, 844 and 1440 pixels).

The exact Worker module passed 7 more checks on the isolated real D1
([receipt](../../tests/harness/p1a-d1-budget-20261211.json)), including a
protocol handshake (an older Worker cannot silently create an unbounded
workflow), durable expiration, and refusal to resend. Runtime wiring
and provider-payload tests cover the hard output ceiling; these tests
did not call paid or free inference services.

Release order: deploy the tested backward-compatible Worker version with
feature off and verify existing Google/D1 workflows. Confirm rollback
for both runtimes. Enable the experimental protocol for the existing
authorized owner only, then validate the Vercel deployment. Run one
real indexed public-source Sofia → Mia → Eva workflow with explicit
preview before both external actions, review full excerpt IDs, verify
the existing ledger records only one inference and reload without calls.
If quota or an exact-scope gate fails, record the observed error and
do not fall back or claim launch acceptance.

## Native excerpt citation follow-up

On Production 2e1832c, an authenticated 3/3-step run over the World Bank
WDI life expectancy record used one Free Only Gemini inference (1,374
tokens) and reopened without dispatch. The draft used the document
hash rather than the excerpt label, so it stayed a draft.
P1-A now projects only the reviewed bracketed excerpt label, title and
excerpt to the drafting model. The saved result keeps the full provenance;
the draft itself is never silently rewritten. The Eva checkpoint adds an
indexed-excerpt ID audit rather than treating valid native labels as local
project IDs. ID checks do not verify that an excerpt supports a claim.

The production retest after PR #86 emitted the correct bracketed World
Bank excerpt label and completed all three steps, with one Gemini call
(675 tokens). Eva initially matched the citation but incorrectly had
an empty excerpt set in the numeric trace. The follow-up uses the same
connected excerpt for both checks and seals that input in the preview.
“Đánh giá các checkpoint đã lưu” can re-evaluate saved drafts in place
without editing old receipts or calling the model again.
