---
name: office-graphify
description: Use the project's pinned upstream Graphify graph to understand AI Writing Office before adding features, fixing bugs, reviewing dependencies or refactoring.
---

Read root AGENTS.md and docs/hybrid/GRAPHIFY.md. Verify graph SHA against current checkout. Refresh via python scripts/graphify_context.py after source changes; it invokes the official Graphify CLI in code-only mode with backend none. Prefer small queries, explain and path commands; use AGENT_CONTEXT.md and FILE_DEPENDENCIES.json for orientation. For GitHub-only sessions read the exact-commit workflow artifact or Agent context logs. Verify inferred edges and dynamic routing in actual source. Respect all existing approvals and tests. Report affected paths and graph freshness. No AI API, runtime dependency or automatic deploy is authorized by this skill.
