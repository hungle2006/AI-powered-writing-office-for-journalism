# Proposed expansion · VGP 2024 population observation

Batch v3 keeps the three v2 URLs and adds one fixed
[VGP report](https://en.baochinhphu.vn/viet-nams-population-ranks-third-in-southeast-asia-111250107151701807.htm)
of the General Statistics Office population count on 1 April 2024. The collector
requires the exact date, subject and attribution in the fetched page; it emits
a short attributed factual paraphrase and the original-body SHA, not article
text. Existing pinned HTTPS, robots, pacing, no-redirect and noindex gates apply.
VGP and WDI present different reference periods; they are not interchangeable
or demonstrated to have independent underlying inputs.

The GitHub workflow produces a candidate, not live activation. Deploy the
reviewed Worker allowlist while v2 remains active; then review the v3 artifact
and activate it in the dedicated Native Search D1 using the validated atomic
batch. Do not change the Worker routing flag from 2. Keep the prior v2 packet;
on rollback restore the three active rows and FTS before reverting the Worker.
Test both old and new queries; preserve immutable snapshots.

---

# Current reviewed Production corpus · verified 2026-12-13

The dedicated Worker is serving corpus v2. A read-only deployment and D1
check found three active snapshots and three matching FTS rows:

- [World Bank WDI: Viet Nam population, 2024](https://api.worldbank.org/v2/country/VNM/indicator/SP.POP.TOTL?date=2024&format=json)
- [World Bank WDI: Viet Nam life expectancy, 2024](https://api.worldbank.org/v2/country/VNM/indicator/SP.DYN.LE00.IN?date=2024&format=json)
- [IANA Example Domain](https://example.org/), a connectivity fixture, not research evidence.

The active snapshots were captured December 10–11; results are indexed
snapshots rather than live query-time crawling. No import or flag change was
needed for this verification. Three sources are not broad web coverage.

---

# Native Search production update · 2026-12-11

The existing imported public index is now callable through Sofia Harness nodes with exact query approval, durable claims and source handoff. Real Native Search → Mia acceptance completed 2/2 nodes and survived reload on code `a0021c7`. Coverage is still the one-page pilot; broad Internet research, citation-format quality and runtime-driven mesh animation are not certified. See [Native Search Harness](NATIVE_SEARCH_HARNESS.md). Earlier deployment/pending statements below describe their historical checkpoints.

---

# Native Search: GitHub Actions → Cloudflare D1 → Product

This candidate does not deploy or enable search by itself. No secrets or private
project data enter GitHub Actions. It is not arbitrary web search.

The existing Python Native Search crawler collects one fixed public IANA
example page at depth zero, with existing network and robots/noindex checks.
GitHub Actions exports a bounded public snapshot with source URL, text digests
and UTC retrieval time. It fails rather than replacing the index with an empty
snapshot. The artifact is public test content retained for seven days. The pilot
is manually refreshed from a verified artifact; Product queries never crawl.

Use a fresh isolated D1 database with the schema from backend/native-search,
never the serving Cloud database. Run prepare_batch.py against the verified
GitHub artifact. Submit its parameterized command list atomically to the isolated
database. Do not modify the index after failed validation. No public ingest route.

Deploy the Worker as ai-writing-office-native-search over the existing account's
HTTPS workers.dev subdomain. Bind only the isolated D1 as SEARCH_DB and configure
the dedicated random OFFICE_SEARCH_TOKEN secret. Verify unauthorized calls
cannot read D1 and authorized calls return the exact public source. Do not enable
a paid plan, Workers AI, an unauthenticated tunnel, or a commercial search API.

Vercel's new opt-in OFFICE_SEARCH_TRANSPORT=workers-dev accepts only the
dedicated Worker hostname pattern and uses the Search token. Existing Cloudflare
Access mode remains unchanged. Set only a trusted HTTPS origin, the same
dedicated token and verified owner; keep OFFICE_SEARCH_ENABLED=0 until Preview
owner isolation and remote-source checks pass. Production acceptance requires an
actual owner-approved Cloud search, not just a passing runner or Worker probe.

The pilot covers one documentation source, not scientific coverage or an
always-on crawler. It does not call an Agent. Expand the allowlist and automated
refresh only after acceptance; keep the previous healthy release for rollback.
