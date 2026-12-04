# Local evidence engine — development CLI

## Reviewed evidence export — 04/12/2026

New POSIX CLI supports actual DOCX, Markdown, LaTeX and BibTeX evidence notes without network or new dependencies. Select evidence IDs explicitly; first emit and inspect review JSON, then acknowledge its exact review_sha256. This is a local content acknowledgement, not authentication or independently verified source approval. Output is new, private 0600, no-follow and never overwritten. Native Windows access remains unsupported in this Python module; the separate Windows browser File API parser has newer functionality documented in PROJECT_STATUS.md.

```sh
python -m services.local_engine.exports --pack /approved/evidence.json --title "Evidence notes" --evidence ev-... --output /separate/review.json
# Inspect content and copy its review_sha256, then use the same title/selection:
python -m services.local_engine.exports --pack /approved/evidence.json --title "Evidence notes" --evidence ev-... --format docx --approve-review-sha REVIEW_SHA256 --output /separate/notes.docx
```

Repeat --evidence for more facts. Other formats are markdown/.md, latex/.tex and bibtex/.bib. LaTeX requires a local Unicode engine for later compilation; this tool never compiles it. BibTeX records are explicitly local @misc evidence without invented authors/DOIs. DOCX contains text/provenance only, no active links. These notes do not complete an AI article, PDF export, source checking, UI integration or cloud workflow. Six new export tests include DOCX parse round-trip, content acknowledgement, untrusted text and exclusive permissions.

No network client, inference, archive extraction, arbitrary code execution, background watcher or web listener is included. No Ollama or model weights. POSIX only; Windows is explicitly blocked until reparse-point access is implemented and tested.

From the repository root, with Python 3.12, no third-party dependency is needed:

```sh
python -m services.local_engine --folder /absolute/approved-folder --output /absolute/separate-output/inventory.json
python -m services.local_engine --folder /absolute/approved-folder --csv results.csv --split validation --output /absolute/separate-output/evidence.json
```

The operator explicitly grants the folder for this invocation. Output parent must already exist. Output is a new real JSON file, mode 0600, outside the granted folder; an existing file is never overwritten. Sources remain unchanged. Exported evidence is private: do not commit it. No content is sent to an API or cloud.

FolderGrant opens directory ancestors and children with descriptor-relative `O_NOFOLLOW`, rejects traversal, symlinks, hardlinks, special files, hidden/sensitive paths and invalid UTF-8. Closing the capability revokes access in that process. This is not a persistent OS permission or desktop grant manager. Filename filters cannot identify every secret in an otherwise ordinary file; preview/selection and content classification are still required before any future transfer.

Default file budget: 2 MB (maximum configurable 8 MB); scan at most 1,000 entries (maximum 10,000), depth 8 (maximum 16). Entry-budget overflow fails; subfolders below the depth limit are not enumerated. Files above budget are rejected. CSV: 128 columns, 20,000 records, numeric precision/exponent bounds; no nonfinite numbers. csv.reader also applies Python's field-size bound. All CSV content fits within the file budget; arbitrary large-file streaming is pending.

CSV metrics are Decimal min/max/mean over nonempty cells with a 100-digit arithmetic context. A column containing nonnumeric cells has no reported numeric summary. Each column has an evidence ID bound to relative source path, complete-file SHA256, column and declared split; source header, logical CSV record range, counts, extraction timestamp, method and limits are recorded. Logical CSV records are not necessarily physical lines. Units remain unspecified; the user must declare them. Dataset split is explicit, not inferred. Statistics are descriptive and do not establish causal or model-quality conclusions. The pack stays `waiting_approval`.

Text/code/log/XML/YAML/JSON are read as UTF-8 evidence only; no evaluation/import/parser tools are run. Binary checkpoints and archives are rejected. PDF/DOCX/XLSX/images/Notebook/ONNX need dedicated parsers in a later milestone.

`services.local_engine.queue.Queue` offers transactional SQLite DAG scheduling, checkpoints and idempotency. All 12 canonical role IDs are accepted, but no role-to-LLM routing/UI activity is enabled. Independent tasks can receive separate claims, fan-in waits for all dependencies, and a random lease token fences stale workers. Expired code tasks can be claimed again up to three attempts; then the job pauses. Checkpoint writes require an active, unexpired lease. Explicit resume resets the retry budget. External tasks are always paused in this milestone. Completion holds the job at `waiting_approval`; there is no publish operation.

Use an application-owned, non-shared-writable state directory and a private 0600 database. The local OS account/state directory is the trust boundary; owner strings are not user authentication. The embedding authenticated service must derive owner IDs from verified sessions. Do not expose this library directly to web requests. SQLite content is not encrypted; choose a protected user profile directory. No Cloudflare/D1 replication or device pairing is implemented.

Tests:

```sh
python -m unittest discover -s tests/local_engine -v
python -m unittest discover -s services/ai -p test_api_router_foundation.py -v
python -m unittest discover -s web/vercel-office -p test_live_ai.py -v
python scripts/prepare_offline_preview.py --output build/offline-office
```
