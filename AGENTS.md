# AI Writing Office — repository instructions for coding agents

## Graph-first development

For every feature, bug fix, refactor or architecture question:

1. Read this file and relevant scoped instructions. Identify the exact branch and Git SHA.
2. Consult Graphify **before** broad source reads or edits. See [Graphify agent workflow](docs/hybrid/GRAPHIFY.md).
   - With a shell: refresh a missing/stale graph using `python scripts/graphify_context.py` in the dedicated development environment; use `graphify query "specific task" --no-tests --budget 2000`, `graphify explain "symbol"` and `graphify path "A" "B"`. Refresh after source edits, including uncommitted edits.
   - With GitHub-only access: inspect the [Graphify context workflow](https://github.com/hungle2006/AI-powered-writing-office-for-journalism/actions/workflows/graphify-context.yml). Select a successful run for the exact commit (PR runs map their merge snapshot), inspect its **Agent context** step or download the `office-graphify-<sha>` artifact. Start with AGENT_CONTEXT.md and FILE_DEPENDENCIES.json; read graph.json selectively.
   - If unavailable or stale, explicitly state that and inspect current source directly. Never treat the graph as a permission gate or an authoritative runtime trace.
3. Trace the entrypoint, direct callers, dependencies, tests and deployment boundary. Distinguish EXTRACTED edges from INFERRED edges. Verify the relevant source and dynamic routes before changing them.
4. Implement a small coherent change, run targeted tests and existing release checks, refresh the local graph when possible. Report affected modules, tests, graph SHA and gaps. GitHub Actions automatically rebuilds the graph on main pushes and same-repository PR changes.

## Boundaries and safety

- `web/vercel-office` is the single canonical web deployment. Do not overwrite its pinned 3D renderer from authoring sources without parity tests. Follow asset-manifest verification.
- `backend/cloudflare` owns the Worker and D1. Keep owner-only authentication, exact approvals, checkpoint/lease and Free Only guarantees. No automatic paid resource, retry of uncertain requests or migration.
- `services/local_engine`, `services/search_engine`, `services/ai` and `desktop` have distinct local/packaging responsibilities. Check dynamic references and packaging before removing anything.
- Consult [role instructions](docs/hybrid/AGENTS.md), [maintenance](docs/hybrid/MAINTENANCE.md), and the existing office-code-cleanup skill for relevant work.
- Graphify analysis is development-only; the owner-only website explorer reads published structural metadata, never runs Graphify. Do not index secrets, private research, credentials or user data; do not use semantic/API backends, send source to hosted Graphify, or add Graphify to Vercel/Worker/Desktop runtime dependencies. A graph is not proof of live functionality, security or dead code.
