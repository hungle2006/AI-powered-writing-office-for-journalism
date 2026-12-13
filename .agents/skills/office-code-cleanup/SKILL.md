---
name: office-code-cleanup
description: Audit, remove dead code, or refactor AI Writing Office without changing product behavior. Use for unused assets, duplicate CSS and helpers, obsolete controls, or cleanup before a release. Not for feature work, changing provider policy, or deleting user data.
---

# Clean up AI Writing Office

1. **Freeze a reference.** Record the current Git SHA, relevant release configuration, and baseline checks. Read nearby instructions and consumers. List candidates by impact before editing: **Critical** (regression/security risk; stop or separate), **High** (verified removal or clear maintainability win), **Nice** (only if tightly related), **Skip** (uncertain dependency, separate build, or churn).
2. **Prove reachability.** A missing import is not evidence by itself. Search tracked code, route entrypoints, runtime-generated selectors/URLs, direct public paths, scheduled jobs, CI, manifests, Windows packaging, and recovery tooling, as applicable. For a frontend asset, observe actual requests and loaded styles or modules on the affected entrypoints. A manifest listing can be inventory rather than a consumer; verify both. Preserve independent or historical resources if their role is unclear.
3. **Edit one proven group.** Remove the smallest useful unit. Keep names and boundaries consistent with the project. Do not combine unrelated formatting, feature work, or new abstractions. Keep documented public routes, existing consent and owner isolation, verification markers, result bytes and model/provider settings intact. Do not delete saved data, Vault entries, migrations, rollback assets or tests to hit a size target.
4. **Verify before and after.** Use the same inputs and entrypoints. For public assets, update their entries in `web/vercel-office/asset-manifest.json`, then run `python web/vercel-office/build_ui.py` and `python scripts/recover_production_ui.py --verify`. For UI, check narrower and wider layouts, accessible controls and the last item reachable by keyboard or touch. For shared logic, check contract regressions, error behavior and packaging. When a test could pass vacuously, introduce a local, reversible negative control and confirm the test catches it; never commit the control.
5. **Report the evidence.** Record exactly what was removed, what was retained and why, measured savings, untested cases, and the PR or test receipt. If a Production release is already authorized, wait for relevant CI and confirm the canonical deployment matches main; keep the previous version for rollback. The skill does not grant new permissions.

## Project-specific boundaries

- The website consumes `web/vercel-office/public`. Desktop uses its own `desktop/ui` and explicitly copied web modules in `desktop/prepare.py`. Historical renderer sources and packaged copies may be separate even when bytes match.
- Keep the 3D light and roster controls. Hiding a scroll track must not break native vertical scrolling, the horizontal menu, or access to the end of a draft, list, or checkpoint.
- Never change task scope, configured model, reasoning effort, output allowance, input evidence, approvals or Free Only defaults to simplify a refactor.

## References

This is a project-specific synthesis, not an installer or a copy of source skills. Consult these only when useful to the current change:

- [GitHub Awesome Copilot: refactor](https://github.com/github/awesome-copilot/blob/main/skills/refactor/SKILL.md): small behavior-preserving changes and verification.
- [Addy Osmani: code review and quality](https://github.com/addyosmani/agent-skills/blob/main/skills/code-review-and-quality/SKILL.md): prioritize real regressions and check the evidence.
- [CityPaul: refactoring](https://raw.githubusercontent.com/citypaul/.dotfiles/main/claude/.claude/skills/refactoring/SKILL.md): recoverable baseline and priority decisions.
- [Amartuvshins0404: clean code](https://github.com/Amartuvshins0404/clean-code-skills/blob/main/skills/clean-code/SKILL.md): keep scope narrow and follow local idioms.
- [nghorbani: clean-code reference](https://github.com/nghorbani/clean-code-skill/blob/main/SKILL.md): use smells to investigate responsibilities, not as a mandate to rewrite.
