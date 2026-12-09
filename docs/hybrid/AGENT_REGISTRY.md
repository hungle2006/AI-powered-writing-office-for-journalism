# Agent Registry · H1 identity contract

`web/vercel-office/agent_registry.py` defines the immutable identities of the 12 existing editorial roles. It supplies the web inference and decision code with the existing role instructions, and the current sequential workflow with its existing order. This slice adds no runtime flags, model routing, tool permissions or user state.

- Display identity order stays independent from the order enforced by the sequential workflow.
- Legacy editorial replay keeps its own order (Emma before Kai). It is deliberately not converted to workflow order.
- 3D manifest asset order is asset data; compare the identifiers, do not rewrite the pinned renderer.
- Decision schema serializes an explicit copy of the read-only role rubric. The generated Second Worker contract must remain byte-identical.
- Vault provider approvals, quotas, per-task prompts, existing consent and owner checks remain in their current layers. Registry membership is not authorization to run a tool.

The Safety workflow tests all 12 IDs across the backend, vault, launcher, command state and 3D manifest; it checks Worker and browser workflow order, legacy replay order and role prompts. It does not stand in for live inference/test coverage. Any future skills or permissions registry must subclass neither the vault nor the existing queue: validate tool authority per task and keep the saved approval separate.

## First Sofia acceptance (offline only)

The existing local Sofia bridge now has a read-only reopen by owner and request key. It returns the saved evidence packet and draft/status without reading the current index, claiming work, or calling a provider. A timeout is still paused with no replay. A result carrying valid but swapped citation IDs remains explicitly subject to claim review. Tests use controlled excerpts for point-in-time versus annual-average population figures; they are fixtures, not a live web retrieval or a benchmark. Still open: one approved Free Only run with real indexed sources, independent claim review, approved export and a 3D status view based on persisted events.

The example facts were independently looked up for fixture design: [population at the 01/04/2024 reference time](https://www.nso.gov.vn/du-lieu-va-so-lieu-thong-ke/2025/01/thong-cao-bao-chi-ket-qua-dieu-tra-dan-so-va-nha-o-giua-ky-nam-2024/) versus [estimated 2024 annual average](https://www.nso.gov.vn/du-lieu-va-so-lieu-thong-ke/2025/01/bao-cao-tinh-hinh-kinh-te-xa-hoi-quy-iv-va-nam-2024/). They are two measures from the same official agency, not conflicting claims or independent corroboration. The tests use reserved example URLs; neither page was indexed or sent to an AI model in this acceptance.
