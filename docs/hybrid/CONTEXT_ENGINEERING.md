# Context engineering: P1-A+ first slice

Baseline deployed before this change: `22cbc8f7fbd140448c956cf5b92a2176a6a83727`.

The first slice covers the assisted Sofia indexed-search → Mia draft → Eva review workflow. The existing owner-scoped D1 workflow already holds the authoritative checkpoint; no new store, D1 migration, dependencies or scheduler are added. The existing assisted rollout flag, Free Only policy, signed-in owner, exact payload approval and durable claims remain required. Neither a plan suggestion nor a draft transfer starts an external request.

- Sofia results stay intact in the checkpoint. Mia receives a separate compact JSON projection of the exact indexed excerpts, canonical bracketed citations, task goal, distinct instruction/topic, and explicitly selected memory content. IDs, versions and other bookkeeping stay in the internal receipt. Exact duplicate memory title/content pairs are sent once. Distinct evidence is not merged based on text similarity; a conflicting excerpt under the same identifier fails closed.
- Eva opens the original cited evidence server-side to compare IDs and literal numeric matches. Neither a matching ID nor a matched number is sufficient for factual or editorial approval.
- An empty source checkpoint blocks the draft. The UI can copy the current goal into a new local plan form for an explicitly entered replacement query. It does not change dependencies in the original workflow, inherit approval, or dispatch a replacement query. Saving and running the new plan still require the existing checks.
- Agent's optional **Lập quy trình nhiều bước** copies only the goal into the existing Harness plan form. Same-tab transfer is consumed once, bound to the signed-in owner, and expires after one minute. It is not in the URL; project selection, public query and confirmation remain separate.

## Technical references

The implementation uses ordinary Python/JavaScript, not these packages or their code:

- [LangGraph state projection, MIT](https://github.com/langchain-ai/langgraph/blob/288f4046d72b2af31b1c5a9b3b8f5ce6a97ed0db/libs/langgraph/langgraph/graph/state.py#L133-L160) and [OpenAI Agents explicit handoff filters, MIT](https://github.com/openai/openai-agents-python/blob/f6a4ffba148ffb5383be51f3e37232db67352e0c/docs/handoffs.md#L110-L128).
- [Bounded handoffs and lean delegation, MIT](https://github.com/RichradsY/token-efficient-subagent-decomposition/blob/540e424a4563e95b803973cdd523707f22522d21/README.md) and [anchored state reference, MIT](https://github.com/muratcankoylan/Agent-Skills-for-Context-Engineering/tree/9f062cad10b9d2d46c0aa4206b025be6bb5a85b1/skills/context-compression). Anchored semantic summaries are not enabled.
- [TOON spec](https://github.com/toon-format/spec/blob/2a4e00291ff7e99d0343d7ba54a977f8c83bf227/SPEC.md#L89-L119) and [ESON primer and benchmark](https://github.com/Green-PT/honey-eson/blob/d6809a131067e84faad6cc1ff47026664dcca988/README.md#L35-L59): leave experimental encodings off until round trips, prompt primer overhead, and provider comprehension are measured.

## Limits and next acceptance gate

Other dependency types and the old sequential workflow retain their existing contracts. This is not 12-Agent projection, generic artifact retrieval, durable successor lineage, model-driven calls, or background execution. The next gate is measured provider A/B quality on the same pinned source and model, then role-specific review for additional dependency types. See [TOKEN_BENCHMARK.md](TOKEN_BENCHMARK.md).

## Exact duplicate Native Search excerpts in role-context handoffs

When the same saved excerpt ID, source identity, body digest, URL, title and
verbatim text occur in more than one approved Native Search checkpoint,
the first selected dependency supplies the text. Later dependencies keep their
task/agent context and reference that exact citation in `duplicate_citations`.
A repeated citation is not another source. Distinct IDs and their text remain
separate, conflicting evidence under one ID still blocks the projection, and
a genuinely empty selected Native Search checkpoint is not treated as a repeat.
Full checkpoints and exact approval remain unchanged.

In a local paired fixture with three selected checkpoints returning the same
three Vietnamese excerpts, the request message decreased from 10,099 to 4,587
UTF-8 bytes (7,797 to 3,797 UTF-16 code units). A separate SQLite Harness fixture
reproduced the old 6,000-unit budget failure and completed after the fix with
one mock model call, no additional search, and the same three complete excerpts.
240 no-duplicate comparisons were byte-identical; 180 duplicate cases retained
all unique citations and pointers. These are synthetic measurements, not
provider token usage, live output quality, or a new input allowance.
