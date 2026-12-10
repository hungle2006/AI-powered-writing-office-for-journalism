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
