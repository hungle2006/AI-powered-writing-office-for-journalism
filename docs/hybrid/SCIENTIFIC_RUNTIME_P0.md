# Scientific Runtime P0 (algorithm first)

Cloud candidate, disabled by default via OFFICE_SCIENTIFIC_ENABLED. No new dependencies, model keys, D1 migrations or Windows installation. Existing role identity, orchestration and model vault remain unchanged. Call POST /api/cloud with same-origin authenticated session and action scientific_run, saved project id, exact revision, operation and parameters. The existing Worker validates access to the project before execution. Search and citation require explicit approved_public_value matching query or DOI, use a fixed Crossref endpoint only, and return registry metadata rather than evidence. No retries.

- search: query, limit (1–10), approved_public_value.
- citation: doi, approved_public_value; exact DOI match.
- evidence / knowledge: query; bounded lexical retrieval from saved source excerpts, exact offsets and hashes. No PDF ingest or persistent vector index in this phase.
- statistics: values (2–10000 finite numbers); descriptive only.
- review: structural checks, unknown source IDs, headings; no semantic verdict.
- publication: format markdown; exact draft and hash, no external submission.

Every successful response reports zero LLM calls and AI tokens. This is a backend P0 candidate, not the full seven engines. No automatic agent tool invocation, UI, persistence beyond existing project sources, inference, PDF/Word export, statistical inference or live search acceptance yet. Future semantic operations must reuse the existing authenticated model gateway with exact consent, quota and no automatic fallback after ambiguous results. No production enablement until tests and authenticated acceptance pass.

## P1–P6 increment
P1: 12-role tool registry and optional scientific_context through exact workflow preview/consent. P2: Crossref enriched, optional OpenAlex key and enable flag; bounded POSIX PDF text parser, 300 KB input, no OCR. P3: exact paired sign test, Pearson correlation and linear regression. P4: IDF-weighted retrieval over durable saved project excerpts; no vector index. P5: structural review and role-specific reasoning context through existing model gateway; human evaluation required. P6: plain DOCX, escaped LaTeX, printable HTML and Markdown; no rendered PDF or journal templates. P7: gated, no production enablement; CI and authenticated live acceptance pending. No autonomous tool loop yet.

Cloud UI provides seven manual tools on saved projects, explicit public query approval, bounded PDF upload, statistics and draft download. The workflow UI can select a saved project and attach a role-allowed scientific context to the exact previewed provider payload. PDF pages can be added to the draft source list manually and saved through the existing project gateway. These are still candidates awaiting CI and live acceptance.

### Additional candidate scope
Bounded server-generated result records are stored in existing authenticated project payload/revision (max 8 records and 64 KB, no new schema), explicitly retained, deletable, preserved through ordinary edits, and selectable as historical model context with role permissions. Statistical inference adds paired/Welch t, one-way ANOVA and Pearson chi-square, with independent numeric fixtures and explicit assumptions. Actual PDF output uses pinned existing Open Sans font; rejects unsupported characters rather than silently substituting; generic draft formatting, not publisher-ready. No external AI call for these tools. No production enablement yet.

UI includes explicit retention, current-version deletion, historical result viewing, reuse in role workflow, direct PDF and added inference controls. Prior versions preserve records (deletion is not irreversible erasure). Acceptance still requires exact-SHA CI, Vercel deployment, authenticated project save/reopen, public registry and one consented existing-provider live research workflow. Do not report a completed production release until verified.

Separate public Crossref live smoke workflow uses a fixed bibliographic query and DOI; no secrets, no private data, no AI, no automatic retry. This is independent of authenticated application acceptance.

## Production evidence and review follow-up

The `a5b45eb` authenticated smoke passed all seven core actions with zero AI calls; Markdown, DOCX and PDF downloads completed. The same Production session rejected two independently readable, text-based PDFs with HTTP 422. Pass the installed PDF library location explicitly to the isolated child without inheriting the web worker environment; preserve time, memory, page and output limits. Parser setup failures are distinguished from document rejection without logging uploaded content. The worker has a regression test without standard site-package discovery. Do not report Production PDF acceptance until both controls are retested on the deployed fix.

Review now reports line numbers for unknown labels, citations with no saved excerpt, and numeric lines with no citation label. These are bounded editorial prompts, not claim verification. The detailed report stays out of model context. Crossref results are metadata only. Research outputs remain drafts requiring review; OCR, automated fact verification, and journal-ready submission are out of scope.

Evidence and Knowledge now preserve dots between digits in source excerpts (e.g. 101.112.656 or 1.03%) and include lines without trailing punctuation; source offsets still address the original text. Public population project uses two official measures from the same publisher and does not interpret the difference as population growth.

## Vietnamese scanned PDF intake and the next research milestones

OCR is opt-in under Bằng chứng / PDF. The isolated worker renders and reads
at most four pages per request, from a PDF up to 2 MB and 100 pages. Select
the reported next page to continue. It uses bundled Vietnamese Tesseract data,
not a paid service or generative AI. It does not automatically save pages.
Confirm numbers, Vietnamese accents, and scanned tables against the originals;
OCR confidence is not accuracy or evidence validation. Document text mode
keeps its existing 300 KB path. The end-to-end gate uses a raster-only file and
asserts the page number, accented text, and exact numeric output.

| Engine | Next capability | Evidence required |
|---|---|---|
| Search | Save the search date, precise query, filters, result provenance, and screening decisions; use [PRISMA](https://www.prisma-statement.org/prisma-2020-checklist) for systematic reviews, not for every article. | Replay the same selection trail without fabricating coverage. |
| Evidence | Review OCR against page images; add selective page import and bounding boxes. | Benchmarks on actual noisy Vietnamese scans and numeric/table controls. |
| Citation | Show [Crossref/Crossmark](https://www.crossref.org/documentation/crossmark/version-control-corrections-and-retractions) update/retraction relations separately from DOI match; missing status is unknown. | Verified updated, retracted and missing-metadata examples without false all-clear. |
| Statistics | Add effect sizes, [confidence intervals](https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm), assumptions and reproducible receipts. | Independent reference values, expected failure cases and clear limits on inference. |
| Knowledge | Index source revision, page, and hash; never present stale evidence as current. | Reopen and recompute after source edits, with project/owner isolation. |
| Review | Pair each key claim with a human-reviewed excerpt and contradiction status. | Deliberately swapped citations and unsupported claims must fail the review gate. |
| Publication | Start with a provenance export and a validated [JATS publishing](https://jats.nlm.nih.gov/publishing/index.html) profile where needed. | Reference order, multilingual text and identifiers survive export; no automatic submission. |

### Crossref editorial notices from an approved DOI lookup

Citation receipts keep a bounded list of Crossref editorial links from the
same, already approved DOI response. `updated-by` describes a notice about the
looked-up work; `update-to` describes a different work the looked-up notice is
about. Provenance distinguishes publisher and Retraction Watch when Crossref
provides it. Neither a DOI match nor absent or partial notice metadata confirms
a work's current status. Do not upgrade this to evidence or auto-follow a
related DOI. The Cloud/Harness displays and checkpoint projection retain this
distinction. See the [Crossref Retraction Watch API documentation](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/)
for the registry field definitions.

### Numeric trace: Evidence + Review

The manual Review result now locates literal number tokens in the excerpts
cited on the same line. Each match carries the source ID, SHA-256 and exact
character offsets. The checker detects a changed digit and a swapped valid
citation when the value does not exist in the cited excerpt. A number present
in the excerpt is **not** proof of the claim: units, time, direction, population
and interpretation still require human review. Missing or differently formatted
numbers are not contradictions. This bounded report never enters provider
context. Full human claim-to-page signoff is still a later milestone.
