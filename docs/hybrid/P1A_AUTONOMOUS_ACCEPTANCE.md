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
- Full P1-A remains open: durable plan revisions, workflow/token/time budgets,
  bounded autonomous advancement, additional evaluation and test matrix.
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
