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
without selected memory. Owner-scoped discovery returns at most two task IDs
and their exact preview digests. The background claim checks the live receipt
inside the same SQLite update and owner concurrency cap as manual execution;
a duplicate wake or racing manual request cannot acquire a second lease.
An expired lease still becomes `outcome_unknown` and does not auto-replay.
The authenticated Harness API can opt in via `background_approve`, gated
off by default, and recalculates the same preview hash instead of trusting
client input. The internal Python executor reuses the manual step path and
writes the same checkpoint, without forwarding a browser token or allowing
vault/model/tool-network operations. Its bridge must be a trusted, scoped service.
No UI opt-in, external wake endpoint, scheduler, production migration or
provider change is included. The closed-tab behavior is not yet verified.

## Remaining release gates

- Attach the owner-facing background opt-in separately from preview and manual Run.
  Connect a scoped wake to the trusted bridge. Keep the flag off on Production
  until the offline canary and rollback are ready.
- Bind discovery and the atomic background claim to a narrowly scoped internal
  wake. Never consume browser cookies or let a wake choose the owner, destination,
  parameters or credentials. Validate that duplicate delivery is an end-to-end no-op.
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
