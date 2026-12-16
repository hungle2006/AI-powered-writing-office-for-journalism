# Optional second Native Search round

The existing assisted plan can take a separate, explicitly entered public
follow-up query. It never derives that query from a project, prompt, document,
model output, or the first round. This is a bounded search of the reviewed
Native Search index, not arbitrary Internet crawling.

- The plan contains at most two public Native Search nodes, at most one
  excerpt per round. Accent-only and same-token variants of the first query
  are not suggested as a second round.
- The second node cannot be prepared until round one has a saved checkpoint.
  Both queries require their own exact input preview and explicit approval.
  Drafting requires both checkpoints plus at least one valid excerpt; any
  empty round remains visible. Two empty rounds hold drafting without an AI
  call. Retrieved excerpts stay distinct by provenance; repeated excerpts
  are deduplicated in the existing projection.
- Reuses Sofia, the same D1 claims/checkpoints, Mia/Eva, and the existing
  optional Iris Markdown draft export. No automatic retries, new provider,
  registry fallback, model settings, secrets, migration, or paid service.
- Tests exercise two planned World Bank topic queries in SQLite with a
  simulated Native Search response, distinct consent, draft context, and
  empty-round outcomes. These are not live query measurements. Before
  Product acceptance, verify both distinct excerpts from the live index,
  separately approve each query, reopen without replay, and confirm that
  a single verified configured Free Only model call is the maximum on this plan.


## Production check: two publishers · 2026-12-13

On GitHub main and canonical Production `d4ab022` (Vercel deployment
`dpl_Hvs67Qp8kCpVzZqB2dDbkgP3SEx9`), Sofia ran separately approved public
queries `SP.POP.TOTL` and `dân số Việt Nam 1/4/2024` against the four-entry
index. The saved excerpts record World Bank WDI's 2024 figure of 100,987,686
people and the Government Portal's report of the GSO count of 101,112,656
people on 1 April 2024. They are different reference periods, not
independent corroboration of one measurement.

The workflow reached 5/5 with 1 attempt per node after reopening.
Mia made one Google Gemini `gemini-3.5-flash-lite` Free Only call (654 input
and 321 output tokens, as reported). Eva matched both cited counts and kept
one opening-line citation warning. Iris downloaded a Markdown draft
(SHA-256 `e0fcd579c4ce9028a809e78918de53e7e036e88ce456883099dc2b5eb79ac649`),
not an approved publication. This verifies the bounded two-round route,
not Internet-wide retrieval, autonomous follow-up, or claim-level verification.

---

# Native Search production update · 2026-12-11

The existing imported public index is now callable through Sofia Harness nodes with exact query approval, durable claims and source handoff. Real Native Search → Mia acceptance completed 2/2 nodes and survived reload on code `a0021c7`. Coverage is still the one-page pilot; broad Internet research, citation-format quality and runtime-driven mesh animation are not certified. See [Native Search Harness](NATIVE_SEARCH_HARNESS.md). Earlier deployment/pending statements below describe their historical checkpoints.

---

# Scientific Deep Research Orchestrator | separate branch

Base verified: Production and main `94f5eda`. The seven manual Scientific
Engines, OCR and numeric review remain in place. Original draft PR #61 has
container/backup/live IANA CI and no deployed remote service. The separate
orchestrator branch incorporates it with Search, Scientific and account route
tests preserved. Neither the original PR nor Production is merged or enabled
by this branch.

| Stage | Reused contract and acceptance boundary |
|---|---|
| Search Server | Native HTTPS crawler, robots, snapshots, FTS5, loopback authenticated HTTP, owner-checked Vercel gateway. Named host, private origin, TLS and service-only Access credentials are required for real remote Preview/Production. Do not use an anonymous public tunnel or an ephemeral workspace as a durable service. |
| Local planning and rounds | Exact consent digest covers one to three pre-reviewed public queries; each round reads the already indexed corpus, not arbitrary URLs. Queue persists one bounded task per round and a report task. Coverage is a hostname-count heuristic, not independent corroboration. Lack of coverage triggers only remaining approved queries and is explicitly reported. |
| Evidence and cancellation | Verify frozen native packet integrity and exact offsets against the native store; record conflicting snapshots and missing sources rather than proposing replacements. Cancel only deterministic jobs, fence late leases, preserve completed receipts. Reopening cannot run a query or AI. |
| Real Sofia | Pending. Do not expose a callable browser workflow until the vetted owner/current vault revision, exact provider-visible payload and single Free Only attempt are bound. Existing multi-agent cloud workflow expects at least Atlas plus one role; don't bypass it or pretend existing local bridge is Production-ready. |
| Tool selection, report and memory | Local exact-plan Tool Runtime reuses all seven Scientific Engines and exposes no public endpoint. Only exact approved public queries/DOIs may go to Crossref. Model selection and durable tool claims remain pending. OCR and statistics accept explicitly selected inputs, not arbitrary autonomously harvested private PDFs or inferred samples. Use existing memory approval/retention, don't auto-save provider output and don't label a provenance or citation check scientific verification. |
| Preview and Production | Pending remote TLS/Access, authenticated live queries and one Sofia research task with human claim-to-excerpt review. No paid service or key change authorized by this branch. |

The managed test workspace could not resolve the public IANA seed via the
native direct resolver (fixed live smoke reported `dns_failure`). No proxy
or network-policy bypass was attempted. Branch CI runs the same fixed live
seed and, on success, verifies a two-round deterministic job with a real
indexed page, zero model calls, and an explicitly reported second-origin gap.
A passing CI fixture does not meet remote service or Production acceptance.

## Compatibility with the Production Harness checkpoint

The integration was refreshed on `f3e44a0`, retaining the Production Harness
and 163 pinned UI assets. The Search Server gateway remains disabled when
`OFFICE_SEARCH_ENABLED` and its scoped settings are absent. A deployment with
this gate off ships the reviewed code foundation only; it does not expose a
full Deep Research workflow, configure a public Internet service, or prove a
live Sofia run.

### Opt-in DOAJ title metadata (candidate)

The Scientific Search Engine supports [DOAJ v4](https://doaj.org/api/v4/docs)
as an explicitly selected title-phrase source. The selected registry and exact
public phrase are shown before dispatch; changing either in Cloud clears
approval. The existing Harness consent hash binds destination and parameters.
Only one fixed HTTPS request, up to ten articles, is made; no key, redirect,
retry, automatic provider fallback, full-text fetch or model call. Rows
without a single valid DOI are omitted; metadata is not claim evidence.
Crossref remains the default. The local preset Tool Runtime and automatic
planner do not opt into DOAJ.

A direct public service check confirmed the versioned endpoint serves the
fixed title query `wind energy`. Mocked contract tests cover normalization,
approval, DOI filtering and no fallback. The isolated Python runtime's
configured direct outbound route could not reach DOAJ; this is not an
authenticated Preview or Production receipt. Do not claim deployment success
until a permitted live runtime path passes.

### DOAJ release gate

The deployed Cloud and Harness paths are default-off (`OFFICE_SCIENTIFIC_DOAJ_ENABLED=1` opts in). Cloud shows the provider only to the signed-in owner when both the general science flag and DOAJ are enabled. Harness checks the DOAJ flag before preparing or claiming a step, and the adapter repeats it before egress. GitHub-hosted runner success is not Vercel-function egress. Use an existing protected Preview and its configured Google owner path (never change protection or use a production session cookie). For an isolated candidate, enable the science/DOAJ flags only for that target, run **wind energy** without retaining results, and record the deployment SHA, positive DOI-metadata count and response digest. A 503 or an inaccessible Preview is not acceptance. Keep production off until that receipt exists.

### Optional reviewed Markdown draft in Harness

The existing assisted planner can include an explicit draft-download step.
Sofia must first produce exact excerpts from the saved project or the approved
Native Search index; registry metadata alone cannot start writing. Mia's
single configured Free Only route and Eva's review still require exact
approvals. Iris depends on both the draft and the review checkpoints, then
packages the exact draft as Markdown without a model call. Review results
do not grant publication approval. The file is an unapproved draft, no
external destination is called, and reopening it does not rerun the workflow.
This is a bounded four-step path, not general multi-round Internet research.

### Explicit NCBI follow-up after an empty Native Search result

When the reviewed plan already links an owner-entered PMCID to its Native
Search round, an empty first checkpoint remains visible but does not require
recreating the plan. Harness prompts the owner to review the second step's
exact NCBI request. It does not pick a PMCID, change providers, approve the
request, or run the read automatically. The NCBI excerpt still requires
review before drafting. The regression exercises both steps with controlled
responses, not a new live query or Production research receipt.


### Exact mirrors in local research plans

New deterministic local plans bind the v2 coverage heuristic to the exact
approval digest. Coverage pairs distinct hostnames with distinct normalized
body hashes verified from the trusted local index. Identical bodies on
other hosts keep their citations and provenance, but cannot trigger early
completion by themselves; only remaining approved local queries may run.
The report keeps the raw hostname count separately from the coverage count.
Previously approved v1 plans retain the old host-only behavior and checkpoint
format. This does not detect near-duplicates or establish editorial
independence. The Production Harness and live network routes are unchanged.
