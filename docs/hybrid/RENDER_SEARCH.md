# Optional Render arXiv discovery

Cloud → Live Search uses the existing owner-authenticated gateway. The Render
option is unchecked per query. Only an explicitly opted-in public search term
is sent, by POST to the fixed HTTPS service, then to arXiv. Results are canonical
arXiv links marked as discovery, not evidence. No automatic resend, read,
project data transfer, model call, or job dispatch is added.

The integration is off unless both `OFFICE_LIVE_RENDER_SEARCH_ENABLED=1` and
the server-only `OFFICE_LIVE_RENDER_SEARCH_TOKEN` are present on a new deploy.
Use a sensitive Vercel variable and do not expose it to the browser, Preview,
logs, or CI. Before activation, verify the linked Render service is on Free
with no billable overage path and the Vercel project remains within its Free
limits. Render's Free service can sleep and fail independently; do not use it
for required requests, background jobs, or a production uptime commitment.
Revert to the prior deployment or remove the enable variable and redeploy to
disable only this lane. Keep existing providers, account access and D1 intact.

A direct pilot smoke produced five arXiv results on the reviewed public query;
that test was not a Vercel or Harness end-to-end acceptance. For live acceptance,
check the protected Cloud UI and run one newly approved public query with
the option checked. Verify its provider receipt separately from other sources.

## Harness: one approval, two discovery steps

In Harness choose **Sofia · Tìm arXiv và Crossref (duyệt một lượt)**, select an
owned project, enter a public keyword and save the proposal. The two
independent search steps are prepared for review without issuing any search.
The existing `run_ready` action runs both shown payloads after one approval,
with the existing limit of two concurrent tasks and D1 version/lease checks.
Only the approved keyword is sent to the corresponding destinations displayed
in preview. The two checkpoints are independent; one provider failure does
not resend either query. Render stores the bounded title/URL candidates in the
owner's workflow checkpoint, not in an Internet corpus or evidence packet.

This is a foreground batch running in the existing Vercel function. It is not
durable background execution and does not follow any document URL, call an AI
model, or start a writing task. Those actions require their own exact inputs
and review; a discovery record is not full text or proof. Disabling the existing
Render flag also removes the Harness template and blocks new Render steps.
