# Private on-demand Actions backend (optional)

The Cloud mode “GitHub Actions · Runner riêng” can dispatch one explicit public
query and retrieve a small private result artifact using a signed, owner-bound
ticket. It is not a GitHub-hosted compute service. No automatic polling,
retries, public tunnels or corpus creation. The artifact contains at most five
candidate URLs and titles, expires after one day, and is not evidence.

Setup requires an operator-owned Linux Docker runner, a **separate private
repository** (never register a self-hosted runner to the public source repo),
the `office-private-research` runner label and a dedicated least-privilege
fine-grained GitHub token (Actions read/write, contents read, metadata read,
only that private repo). Copy `workflow.template.yml` to
`.github/workflows/office-research.yml` on private main and copy
`run_private_query.py`, plus the reviewed compose.yml and settings.yml from
../selfhost to its root. Create the reviewed lightweight tag
`office-runner-v1` pointing to that exact commit. No public PR triggers.
Use dedicated isolated compute without personal files, broad tokens or
unreviewed repositories. Review Docker image and enabled upstream engines.

Production server environment (not frontend):
- OFFICE_RUNNER_PRIVATE_REPO (owner/name)
- OFFICE_RUNNER_GITHUB_TOKEN (dedicated secret)
- OFFICE_RUNNER_TICKET_KEY (random 32-byte key as 64 lowercase hex characters)
- OFFICE_RUNNER_REF_SHA (exact private tag commit)
- OFFICE_RUNNER_OWNED_COMPUTE_CONFIRMED=1 only after verifying operator-owned compute
- OFFICE_RUNNER_ENABLED=1 only after actual owner acceptance

Before enabling Production, apply the additive
`backend/cloudflare/migration-research-runner-claims.sql` to the existing Google
Worker D1 and deploy the compatible Worker. The gateway requires a committed
owner-scoped claim before it can dispatch. Two tabs or devices cannot each
submit during the same 30-minute window. The slot stays held even if GitHub's
response is unclear; no automatic replay occurs and the owner should inspect
GitHub before submitting again. Only owner ID and expiry are stored, one row
per owner. The claim is a dispatch guard, not a shared job/result ledger.

No GitHub token is sent to external artifact hosts. Never send private research
data or credentials as workflow inputs; even private runs have retained event
metadata. An owner-bound ticket expires after 30 minutes. The Cloud panel
keeps only the ticket, expiry and owner binding in same-tab session storage
to survive reload; it never stores the query or candidate results. If the
dispatch receipt is lost, a temporary local marker prevents resending from
that tab and asks the owner to inspect GitHub. This is not a durable cross-device
job ledger. The queue check is advisory; workflow concurrency limits running jobs.
A configured workflow does not prove that a self-hosted machine is online.
This source repo does not provision a private repository, register a runner,
set secrets, or enable the adapter. Real acceptance is separate.
GitHub terms: https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features

### Optional durable tracking (default off)

Before enabling durable tracking, apply the reviewed checkpoint and cancel
intent migrations after the claims migration, and verify the active Worker
and its rollback still have the existing auth, Vault, and D1 bindings. The
`OFFICE_RESEARCH_RUNNER_JOURNAL_ENABLED=1` flag must be compatible on both
Worker and Vercel before admitting a new job. Do not switch modes while a
legacy ticket can still authorize an active job.

In durable mode, a single transaction writes the unknown receipt and holds
the existing dispatch slot before calling GitHub. A known run is returned
only after the exact receipt commits. The authenticated
`search_runner_recover` action can restore a short-lived ticket from another
session of the same owner for the same current repository and reviewed commit.
It makes no GitHub request. A recovered run ID is not proof the job is active;
read its current status separately. An unknown receipt never yields a ticket.

For an explicitly approved cancellation, the gateway checks the current run
and consumes one D1 cancellation permit before the normal GitHub cancel POST.
Another session cannot repeat it. A consumed permit or an ambiguous response
does not mean the job stopped; reconcile by reading its status, not by
resending. No cancellation attempt or checkpoint stores query text or results.
