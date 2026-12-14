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
that tab and asks the owner to inspect GitHub. When durable checkpointing is
configured and its Worker/D1 routes are deployed, the owner can select the private
runner mode, check configuration, and click **Khôi phục mã job** on another device.
This reads the current owner checkpoint only; it neither dispatches a job nor
polls GitHub. A known checkpoint restores the owner ticket until its original
expiry; an unknown checkpoint keeps dispatch held. No checkpoint does not clear
an outstanding local hold. The owner must click **Lấy kết quả job** to check the
restored run. The queue check is advisory; workflow concurrency limits running jobs.
A configured workflow does not prove that a self-hosted machine is online.
This source repo does not provision a private repository, register a runner,
set secrets, or enable the adapter. Real acceptance is separate.
GitHub terms: https://docs.github.com/en/site-policy/github-terms/github-terms-for-additional-products-and-features

## Optional Sofia submission from Harness

Keep `OFFICE_HARNESS_RUNNER_ENABLED` off on Worker and Vercel until the
private runner and durable journal have passed live acceptance. This additional
switch does not register a machine. The Worker's capability, runner setup,
owner, public query and destination are checked before the standalone Sofia
submission. The approved payload uses the existing private runner dispatch
and journal; it never sends the task goal, project, model context or memory
to GitHub. The Harness checkpoint records that the job was queued, not that
research finished. For the result, open Cloud → Tìm nguồn công khai → Runner
riêng → Khôi phục mã job. An uncertain submission must be reconciled through
the existing recovery path; do not send it again.
