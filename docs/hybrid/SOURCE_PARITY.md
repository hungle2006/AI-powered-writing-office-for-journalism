# P0.2 — reproducible authoring build and renderer drift

Baseline: PR #4 at `b5a929b83ff641fe1c52e31c7aca7f957cfccdd9`.
This investigation does not replace the pinned renderer or establish visual equivalence.

## Reproduced evidence

In a separate checkout, `npm ci --ignore-scripts --no-audit --no-fund` installed
the committed lock. Node v24.22.3 and esbuild 0.25.12 produced identical bytes on
two independent in-memory builds with the existing build:3d options.

| Artifact | Bytes | SHA256 |
| --- | --- | --- |
| Authoring candidate | 664741 | `9bd64f05c94cb5417508baadd3e5b779fbfb18ae60509c6f334a54866b102475` |
| Pinned public/app.mjs | 664766 | `8b184f23d99549881b68ba7670c494e815ebb6c4d7bd12964b4a4e0583b49352` |
| agents.json | — | `00637769ce69c99625e45fb442cf44b37bf902c3894b121fe2464da630c91a19` |

The build succeeds reproducibly. Different bytes reflect application/source
drift as well as bundler naming and module boundaries; they are not evidence
of a broken npm install or of equivalent rendering.

## Concrete source differences

| Concern | Authoring entry | Pinned runtime |
| --- | --- | --- |
| Camera reset | Fixed distance and target `(0,.65,0)` | Exported `roomCameraFrame`/`fitOfficeCamera`, measured room bounds, cached fit |
| Canvas/background | Opaque scene color `#263449` | `scene.background=null` and renderer `alpha:true`, preserving CSS blush/navy backdrop |
| Day/night | Changes opaque scene color | Sets `.stage` `data-night` and transparent clear color |
| Scheduler packaging | esbuild inlines runtime-performance.mjs | Keeps `./runtime-performance.mjs?v=2` external |

These are verified source observations, not exhaustive semantic analysis.
Commit `6a36864` recovered already-patched public renderer bytes without all
equivalent authoring edits. Subsequent runtime fixes were mirrored into both
representations at selected anchors. The trailing comment "Galaxy Craft
renderer patch 20261203" is only a provenance marker; it is not a standalone
material module to rebuild.

The twelve canonical manifest identities, model paths and animation names are
preserved. `public/app.mjs`, `agents.json` and asset-manifest.json remained
byte-for-byte equal to baseline throughout this investigation.

## Repeatable audit

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm run audit:3d -- --output build/authoring/source-audit.json
npm run audit:3d -- --strict
```

The audit builds twice in memory, records toolchain/lock and all sixteen input
hashes, validates twelve canonical IDs and checks the pinned runtime and agent
manifest were not modified. It never writes a candidate into public. JSON
output must be new, and public destinations are rejected. The default audit
reports drift without failing; `--strict` exits 1 while byte parity is false.
Textual drift indicators are deliberately not described as render acceptance.

## Merge and release gates

PR #4 does not replace the renderer. Its green Safety CI, exact-head Preview,
review and conflict checks govern merging those scoped fixes; P0.2 is not an
additional blocker for that merge. Preserve its no-Production/no-migration
boundary.

Before replacing the renderer, port the missing camera, transparency and
day/night behavior to readable authoring modules, choose a single documented
external-versus-bundled scheduler policy, and produce a new candidate with its
lock/input manifest. Keep the current public bundle until that candidate has
passed desktop/mobile camera framing, day/night backdrop, all twelve identity
and rig checks, tailoring, pause/resume, reduced motion and navigation visual
comparison. Existing browser results for the pinned runtime do not validate
a rebuilt candidate. Physical-device profiling and V1 live AI/backend/Windows
acceptance remain separate release gates.

## Follow-up source port, without replacing the runtime

Readable authoring now includes room-camera.mjs copied from the pinned camera
helper, the transparent canvas/background and CSS stage day/night behavior.
The candidate/audit share scripts/3d_build_options.mjs, which keeps the scheduler
external as ./runtime-performance.mjs?v=2. No shader, material, model, tailoring,
identity or animation files were changed.

The candidate is 663580 bytes, SHA256
`be189d22d17c1b1af8a2a492a96d5045a0e8b4081481e5db6edb6ed73227069f`.
Two in-memory builds agree; all five recorded textual drift indicators now
match the pinned representation. Byte parity remains false. Two focused tests
compare camera framing at six aspect ratios plus transformed geometry, cached
bounds, position and orientation against the exact pinned helper and pass.
These results do not establish full semantic or visual equivalence.

The existing WebGL browser test accepts OFFICE_3D_CANDIDATE_PATH and substitutes
only the /app.mjs HTTP response. Other assets, CSS, identities and routes come
from the pinned public directory. It reports the actual candidate hash. Safety
CI adds a separate Windows candidate job using this mode and uploads the
candidate/metafile/audit for review; it neither repins nor deploys the candidate.
The existing pinned-renderer browser job remains independent.

```sh
npm run build:3d
node --test tests/room-camera.test.mjs
# From desktop/, with its existing Playwright dependency and Windows Edge:
OFFICE_REQUIRE_WEBGL=1 OFFICE_3D_CANDIDATE_PATH=../build/authoring/app.mjs node test_real_3d_browser.mjs
```

A local candidate browser launch was attempted but could not start: the
container's /usr/bin/chromium wrapper points to a missing binary. No candidate
rendering result is claimed. The new Windows CI job must pass, and camera/rig/
palette/navigation visual comparison remains required before any public bundle
replacement. The pinned runtime, agents and asset manifest remain byte-identical.


## Verified CI and merge checkpoint

Candidate job144980098866 in Safety push47315132198 at4e82c3e succeeded.
It exercised the exact be189d22… candidate in Windows software WebGL, verified
desktop/mobile day/night blush/navy, twelve identities/rigs and pause/resume,
and confirmed pinned public assets were unchanged. Both camera tests passed.
PR Safety47315140981 and post-merge main Safety47316820301 also succeeded.
PR4 merged at ea6fa1d. These results supersede the earlier pending-CI note;
the local missing-browser observation remains historical. No public bundle
replacement or full pixel/physical-device equivalence is claimed.
