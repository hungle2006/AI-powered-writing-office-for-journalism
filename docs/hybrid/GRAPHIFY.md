# Graphify — persistent coding-agent context

This is the official [Graphify-Labs/graphify](https://github.com/Graphify-Labs/graphify) CLI, pinned to upstream commit `8eb5e25e13da200fd8bef51aa07a45626f690acc` (0.9.130). The project-specific adapter is intentionally code-only; it does not install an external hosted service or call LLMs.

## Automatic updates on GitHub

[Graphify agent context](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/workflows/graphify-context.yml) runs after every main push, same-repository PR open/update/reopen, or manual dispatch. It maps the exact checked-out commit (the PR merge snapshot), not a hard-coded old SHA. A newer run for the same ref cancels obsolete work. The graph build uses standard public-repository GitHub-hosted Linux runners, read-only permissions, no persisted credentials and a seven-day artifact retention. A separate main-only publisher has job-scoped contents write permission and uses checkout's short-lived GitHub Actions token solely to push the validated structural metadata to `graphify-data`. Pull requests cannot publish. No scheduled job, automatic commits to main or deployment loop.

The downloadable artifact `office-graphify-<sha>` contains:

- AGENT_CONTEXT.md — compact revision, hubs, changed-file impact (last commit vs first parent), limits.
- FILE_DEPENDENCIES.json — directional cross-file edges from Graphify, with extracted/inferred counts.
- GRAPH_REPORT.md — upstream report; graph.json — full upstream graph; graph.html — upstream interactive viewer (may require internet for CDN assets).
- SOURCE_REVISION.json — exact checkout revision and dirty status.

Start with AGENT_CONTEXT.md. GitHub-only agents can read the Agent context step logs and fetch the artifact via the GitHub connector. Find the correct SHA, not merely the most recent run. If a run is still pending, expired, or failed, read source directly or rebuild locally; do not assert freshness.

## Local / Windows / Codex

Use Python 3.12 and a separate development environment from the repository root:

```powershell
py -3.12 -m venv .venv-graphify
.\.venv-graphify\Scripts\python.exe -m pip install -r tools/graphify/requirements.txt
.\.venv-graphify\Scripts\python.exe scripts/graphify_context.py
```

On Linux/macOS replace the Python executable with `.venv-graphify/bin/python` after creating the venv using Python 3.12. For scoped CLI queries, activate that environment or use its graphify executable.

```sh
graphify query "where does an approved research job enter the Harness?" --no-tests --budget 2000
graphify explain "ncbi_pmc_oai.py"
graphify path "search_gateway.py" "scientific_fulltext.py"
```

The root AGENTS.md and .agents/skills/office-graphify/SKILL.md guide compatible coding assistants. No automatic installation is required in their global settings. The upstream optional `graphify hook install` is not installed by CI; a local developer may opt in separately, with GRAPHIFY_BACKEND=none, and run the project adapter to regenerate the compact context after edits. Local graph output is ignored by Git; don't commit it or upload a private working tree.

## Limitations

Static AST links are not live execution, full semantic understanding, or proof of unused code. Tests and bundled code can dominate hubs. SQL parser is included; unsupported file formats and files without symbols can be skipped. Use exact source, tests, deployment receipts and the existing release gates. The wrapper never enables a provider, modifies runtime code or applies migrations.

## Owner website explorer

Open `/graphify.html` from the authenticated Cloud workspace. The graph workflow publishes only bounded tracked public symbol/path/edge metadata (`website.json`) to the separate `graphify-data` branch after successful main builds. The existing Cloud gateway checks the owner session before reading a single fixed raw GitHub URL. The website shows graph SHA versus deployment SHA, search, neighborhood links, changed paths, context copy and JSON download. Reload reads the published snapshot; the GitHub Actions link lets an authorized operator start a new run. No GitHub token is installed in the website and no automatic AI prompt is sent. The graph branch is public metadata from public code, not private research; it is not a deployment source. Do not merge it into main.
