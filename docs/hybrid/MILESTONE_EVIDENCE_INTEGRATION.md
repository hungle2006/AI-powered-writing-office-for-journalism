# Evidence integration development milestone

Extends existing POSIX capability with bounded OOXML DOCX/XLSX read-only extraction. No formulas, macros, external links, DTD or archive extraction. Excel cell values are text evidence, not recalculated statistics. CLI accepts --document relative path. Browser review validates schema and declared hashes, lets user select evidence and exports a deterministic Markdown draft; it does not verify source bytes or call AI. Preview retains existing production backend by Vercel source references. Windows/PDF, account auth, durable quota, live DAG, device sync, and full source parity remain blocked or unimplemented. No production promotion. Check CI and preview logs for actual results.

### Citation markup preserves token boundaries

Claim attribution normalizes an inline citation label as whitespace, not an
empty string. For example, `2[S1]0` cannot become `20` and receive verbatim
support. This is conservative: prose interrupted by citation markup can still
need human review. Standard trailing citations keep their original claim and
source offsets. The rule applies to saved source labels and indexed evidence
labels. It does not verify the underlying claim.
