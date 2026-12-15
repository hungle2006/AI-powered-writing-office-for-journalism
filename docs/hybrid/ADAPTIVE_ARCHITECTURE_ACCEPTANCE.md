# Unified Adaptive Agent Architecture — 15 December 2026

This is a bounded implementation and evidence register, not a declaration that every P0–P7 acceptance condition has passed.

## Current implementation

| Phase | Runtime path and actual scope | Acceptance still required |
|---|---|---|
| P0 Workspace | Existing 12 identities, server tool permissions, scoped memory, role context, budgets and owner overview; approved skill selection joins exact preview | Current full scientific workflow, each relevant scope boundary |
| P1 Communication | Stable owner/project/workflow/role session IDs; inbox rebuilt from explicit DAG dependencies; immutable message IDs bind source checkpoint version/hash; bounded, owner-approved tool delegation uses existing append/queue | Production session, delegation, reconnect and cross-session acceptance |
| P2 Events | Additive D1 journal records state transitions atomically through SQLite triggers; existing observe rules and scheduler remain authoritative | Production trigger receipts, event uniqueness and recovery |
| P3 Experience | Exact-checkpoint proposals; descriptive statistics rerun independently; source/version/hash; explicit save into seven-day agent memory | General experience remains an unverified candidate without a supported replay |
| P4 Registry | Real D1 versions, scope, bounded BM25 selection, SKILL.md export/import, explicit candidate/validate/approve/activate/revoke | Other procedural families remain candidates |
| P5 Evaluation | Real Scientific Runtime replays three fixed numeric samples; server/Worker permissions, provenance, epoch/expiry and exact hash approval fences | Live model comparison and evidence-quality evaluation; regex screening is not complete injection detection |
| P6 Integration | Existing Scientific Runtime, seven tool adapters, context compiler, Native Search and provider gateway; new metadata is opt-in for foreground execution | Atlas→Sofia→Oliver→Kai→Leo→Mia→Eva/Hugo current live workflow |
| P7 Intelligence | Real workbench, checkpoint experience, versioned skill administration, session inbox, bounded delegation and event monitor | Current mobile/desktop and authenticated Production acceptance |

## Communication and event boundaries

Session state lives in existing workflow nodes and checkpoints, rather than an independent conversation service. No message grants execution permission. Only declared dependencies enter the receiver context. An unrelated workflow, project, role memory or OAuth session cannot be selected by the session router. The owner management view can inspect its own sessions; that view is not model context.

The session protocol is `office.agent-message.v1`. A preview binds sender/receiver, project/workflow/task, source version and checkpoint SHA-256, objective, dependency, shared-data reference and an explicit exact-owner-approval requirement. The normal claim/lease/finish path records message IDs in the receiver checkpoint. Reopening reads saved work and never dispatches it.

Delegation adds one tool node to the existing graph under a workflow-version CAS. Sender identity must match the source task; the receiving role must already have that tool permission. The existing three-revision/eight-step append budget, cycle/duplicate checks, 18 KB plan limit and two-concurrent-claim limit remain. Model delegation and arbitrary code are not new execution paths.

`migration-runtime-events.sql` creates a metadata-only journal and retention counter. Triggers for task insert/update, experience memory and skill lifecycle changes run in the same transaction as the underlying write. IDs/idempotency keys bind workflow/task/version/event type. Retention is seven days and at most 20,000 rows per owner; expired rows are hidden on read and pruned on new writes. The event endpoint displays at most 200 rows. Historical state is not backfilled into invented events. Skill events without a workflow use project scope. There is no second broker, worker loop or scheduler.

Event classification is conservative: explicit provider `rate_limit` yields `provider.rate_limited`; explicit quota categories yield `quota.exhausted`; an unexplained HTTP 429 is only a failed task. Structural review failures do not establish scientific falsity. Read-only deterministic automation suggestions never approve a new API request. Existing dependency claims, scheduled wake and uncertainty handling perform recovery.

Disable `OFFICE_HARNESS_COMMUNICATION_ENABLED` to close the new management/delegation paths; keep additive tables and existing checkpoints. Ordinary/background tasks without the new foreground option retain their prior context contract. Keep the previous Vercel/Worker release for rollback; do not restore an old database over current research.

## Production evidence from PR #228

Vercel deployment `dpl_GXasm2G3cxsGVn6PeuvJcTbJeVxj` was READY for main `962c72733425675a65d0b83e81dbddb0e68370e5`. The canonical owner session created a skill from a retained replay-validated experience, saved Candidate, validated, approved, activated and then revoked it. D1 recorded all five corresponding skill events. Source data were explicitly marked synthetic public acceptance numbers.

The independent evaluator replayed [2,4,6], [-2,0,2] and [1,1,1], with means 4, 0 and 1; sample deviations 2, 2 and 0. A separate Production workflow ran one matched pair on [2,4,6]. Both checkpoints reported n=3, mean=4, median=4, sample_sd=2, zero AI calls/tokens and no scientific-network request. The skill-enabled checkpoint retained the exact skill ID/version/hash. After revocation, submitting a previously prepared third task left it waiting for approval with attempts unchanged. That UI hid the immediate hold reason; the following change surfaces the returned held receipt and prevents selection controls changing during dispatch.

This is n=1 live offline pair plus three deterministic validation samples. It is not a representative model-quality benchmark and establishes no speedup, token reduction or general improvement.

## Design sources

No upstream runtime or third-party implementation code is imported. References reviewed on 15 December 2026:

- [OpenClaw session management](https://docs.openclaw.ai/concepts/session): explicit session routing and isolation; implement within existing Harness, not an additional gateway. OpenClaw repository identifies MIT licensing.
- [Hermes skills](https://hermesagent.com/docs/user-guide/features/skills): reusable procedures and experience provenance; approval remains separate from self-authored content.
- [ReasoningBank v2](https://arxiv.org/abs/2509.25140v2) and [Agent Workflow Memory](https://proceedings.mlr.press/v267/wang25bx.html): strategies from outcomes and selective workflow reuse; their published performance is not an application benchmark.
- [Agent Skills specification](https://agentskills.io/specification): name/description frontmatter and declarative body export. Import supports only the exported safe subset; bundled scripts remain disabled.
- [NVIDIA SkillEvaluator](https://github.com/NVIDIA/SkillEvaluator): separate schema, security, provenance and controlled comparison gates. Its repository identifies Apache-2.0 licensing; no evaluator service is installed.
- [Letta](https://github.com/letta-ai/letta): stateful memory principles. The referenced repository now points to letta-code and identifies Apache-2.0 licensing; no retired server is installed.

D1 migration preflight initially rejected a nine-term compound SELECT. The entire transaction rolled back (no journal objects or existing-row changes). Event classification now uses a VALUES relation and CASE, and schema tests enforce D1’s five-term compound SELECT limit.
