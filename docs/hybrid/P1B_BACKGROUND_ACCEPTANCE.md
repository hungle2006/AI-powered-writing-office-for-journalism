# P1-B: durable background execution checkpoint

Production baseline: repository main and the canonical Vercel alias were both at
`103c5487a80626b79709c214ccf6ac8380cc81dc`. The background feature is not enabled.

## Implemented in this candidate

An additive D1 approval receipt, keyed to an existing Harness node, records the
current owner, job/node versions, preview digest and a short absolute deadline.
Approval is not dispatch; it cannot grant a provider or mint a browser session.
Identical approvals do not extend expiry. An old receipt is invalid after a
new preview, pause/cancel, a job version change or a project revision change.
The flag defaults off and the pilot accepts only independent offline statistics
without selected memory. No public Vercel operation, scheduler, trigger,
subscription, production migration or provider change is included.

## Remaining release gates

- Reuse the current Vercel exact-payload computation and provider gateway. Add
  an owner-facing background opt-in separate from preview and manual Run.
- With a narrowly scoped internal wake, select only live grants. Claim through
  the existing owner concurrency/dependency CAS, binding the grant with the same
  atomic write. Never consume browser cookies or let a wake choose the owner,
  destination, parameters or credentials. Duplicate delivery must be a no-op.
- First prove the offline canary on existing free infrastructure with the tab
  closed. Extend effect scopes only after exact payload, quota, vault approval,
  cancellation and uncertain outcome recovery tests. Never replay an unknown
  provider result or silently approve a payload containing new dependencies.
- Check D1 migration and rollback in an isolated environment, verify unchanged
  P1-A+ workflows, free-only limits and a scoped Production canary. Record exact
  main/deployment/Worker identifiers and browser-close evidence before completion.

To test the receipt locally: `node --test backend/cloudflare/*.test.mjs` and
`python backend/cloudflare/test_schema.py`.
