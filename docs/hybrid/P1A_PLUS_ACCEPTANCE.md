# P1-A+ phase 1 Production acceptance

- Baseline: `22cbc8f7fbd140448c956cf5b92a2176a6a83727` (`dpl_GViRiyQdMcxX6HqFGmhmyVvuABeD`).
- Release: `350e9e2914dbfdf2062cfa5da1f42f5fe9722302` (`dpl_HT5GB2beDWkoGLHkJecHE9DojG5z`), canonical Production READY, [PR #91](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/pull/91). The preceding deployment remains the rollback candidate. No Cloudflare configuration, database migration, OAuth policy, paid infrastructure, or model fallback was enabled.
- CI on the PR: [Mobile WebKit](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48990055064), [Local engine and AI safety](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48990055085), [Hybrid source recovery](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/runs/48990055096), all passed. Chromium 320/390/844/1440 px also passed with isolated service fixtures.

## Direct acceptance, 12 December 2026

1. From the signed-in Agent UI, transfer a goal to the existing Harness plan form. Goal matched, no query or consent copied, and no plan save or dispatch happened until subsequent explicit actions.
2. Submit one deliberately non-matching public query through Sofia only. Workflow finished 1/3; Mia and Eva had zero attempts, and reopening the first workflow still showed the missing-evidence hold. The recovery button opened a new unsaved form with a blank query, leaving the old plan and approval unmodified.
3. In the new plan, select and separately approve the existing public query `tuoi tho viet nam 2024`. The same World Bank WDI indexed excerpt (`web-7652d1394bc99b79a32ca52e-0`) was used. Mia was pinned to Google Gemini `gemini-3.5-flash-lite`, Free Only, one call, no fallback. Eva used no model. All 3 steps completed; the citation matched with zero flagged lines; 2024 and 74.736 matched literally. Human review is required; no publication was performed. Reopening both saved workflows left attempts and token receipts unchanged.

| Same goal, project revision, query, excerpt and provider model | Provider input | Provider output | Provider total |
| --- | ---: | ---: | ---: |
| Prior saved pilot | 620 | 55 | 675 |
| Phase 1 Production | 501 | 55 | 556 |

One paired case showed 19.2% fewer input tokens and 17.6% fewer total tokens; provider versions beyond the recorded model ID and larger corpus performance are not inferred. The runtime's local comparison of serialized context was 1,321 to 894 UTF-8 bytes, which is not token usage. This is narrower than the 40–70% design target and does not establish cross-workflow quality equivalence.

## Not complete

Phase 1 is not a rollout to all 12 roles or a generalized model-selected tool loop. No durable successor lineage was stored beyond retaining both workflows; the recovery UI prefills a new local plan, not a mutation of the old plan. The second phase's legacy lossless guard remains a separately tested, default-off candidate. See [CONTEXT_ENGINEERING.md](CONTEXT_ENGINEERING.md) and [TOKEN_BENCHMARK.md](TOKEN_BENCHMARK.md).
