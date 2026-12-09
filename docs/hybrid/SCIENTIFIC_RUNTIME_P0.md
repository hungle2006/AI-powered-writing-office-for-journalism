# Scientific Runtime P0 (algorithm first)

Cloud candidate, disabled by default via OFFICE_SCIENTIFIC_ENABLED. No new dependencies, model keys, D1 migrations or Windows installation. Existing role identity, orchestration and model vault remain unchanged. Call POST /api/cloud with same-origin authenticated session and action scientific_run, saved project id, exact revision, operation and parameters. The existing Worker validates access to the project before execution. Search and citation require explicit approved_public_value matching query or DOI, use a fixed Crossref endpoint only, and return registry metadata rather than evidence. No retries.

- search: query, limit (1–10), approved_public_value.
- citation: doi, approved_public_value; exact DOI match.
- evidence / knowledge: query; bounded lexical retrieval from saved source excerpts, exact offsets and hashes. No PDF ingest or persistent vector index in this phase.
- statistics: values (2–10000 finite numbers); descriptive only.
- review: structural checks, unknown source IDs, headings; no semantic verdict.
- publication: format markdown; exact draft and hash, no external submission.

Every successful response reports zero LLM calls and AI tokens. This is a backend P0 candidate, not the full seven engines. No automatic agent tool invocation, UI, persistence beyond existing project sources, inference, PDF/Word export, statistical inference or live search acceptance yet. Future semantic operations must reuse the existing authenticated model gateway with exact consent, quota and no automatic fallback after ambiguous results. No production enablement until tests and authenticated acceptance pass.
