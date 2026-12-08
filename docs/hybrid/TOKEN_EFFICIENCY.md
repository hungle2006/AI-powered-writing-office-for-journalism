# Provider token efficiency — 2026-12-08

Scope: existing 12 Agent calls and existing 9 provider adapters; independent of shared Office Intelligence naming PR and future memory engines.

- Stable short system instructions, preserve role boundaries, draft-only, source-as-untrusted, factual integrity, user-requested detail. Direct user content is not normalized, truncated or summarized by the optimization.
- Workflow handoffs keep the same predecessor and original-draft selection and same 1800/2500-character excerpt limits. Identical complete drafts are grouped with all source role labels; never deduplicate merely identical prefixes. Compact JSON and no internal task UUID in provider-visible context. The same exact user-previewed payload is still hashed and dispatched, and IDs remain in the ledger.
- Keep task output caps 4096 (chat) / 8192 (Gemini), and existing test caps 256 / 2048: lowering caps blindly could cause MAX_TOKENS. Test prompt is a short synthetic string; Groq GPT-OSS 20B/120B only use documented low effort for connection probes, not actual editorial tasks. Other models and provider parameters unchanged.
- Record reported cached input token count where valid; no explicit paid cache, extra token counting request, cached response reuse, extra model call, automatic retry, provider switch or new external data transmission. Cached token count is a subset of prompt tokens, not additional tokens. Actual savings vary by model/tokenizer, task, cache and response. No live benchmark yet.
- References: https://console.groq.com/docs/reasoning and https://console.groq.com/docs/prompt-caching ; https://openrouter.ai/docs/ ; https://ai.google.dev/gemini-api/docs/caching .
- Acceptance: offline unit tests across adapters; compare real prompt/completion/reasoning/cached usage only after a permitted representative set of tasks. No quality or percentage guarantee without paired test.
