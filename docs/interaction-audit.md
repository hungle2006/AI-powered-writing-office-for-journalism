# Living office: measured interaction audit

Baseline: `db22067f08cb7e1d264fedc1cec109db1c815ec2`, branch `v0.20.1-coordinated-motion`.
Audit performed 2026-11-30. Production has not been changed.

## Verified baseline findings

| Symptom | Evidence and root cause | Work required |
| --- | --- | --- |
| Six people idle | Published agents.json declares idle for Sofia, Oliver, Leo, Mia, Noah, Eva. Authoring tries amplitudes 1/.65/.35, then idle .6/.25/0. | Fit actual interaction volumes; remove acceptance by fallback. |
| Reduced gestures | Candidate search in coordinated_motion.py accepts smaller amplitudes after collision. | Keep full intended envelope; relocate obstructing furniture. |
| No seated people | integrate_staff.py tests estimated pelvis ranges and fixed directions, then searches standing locations. | Bone-length-based seating, leg and hand IK, evaluated mesh checks. |
| Hands/body lack contact | Upper/lower arm direction blending has no prop grip or fingertip solve. | Wrist orientation, palm plane and fingertip targets, held-prop constraints. |
| Body/seat intersections | Original 86 cm desks, cabinets in the knee volume, underspecified palm roll; skirts have no seated drape correction. | Rebuild clear undersides, fit chairs; pose-only clothing corrective. |
| Apparent safety gate | collision(meshes, others) uses other agents' static trees, not simultaneous evaluated playback. Surface BVH also misses total containment. | Dynamic pair checks per playback frame, explicit remaining limitations. |
| Large first load | Published room GLB is over 5 MB; total GLBs are 184,144,584 bytes. Character files embed large PNG textures repeatedly. | Progressive loading already exists; add shared content-addressed textures, lossless compression and measured browser diagnostics. |
| Fixed clip per agent | Viewer starts one manifest clip; replay changes only clip playback speed. | Navigation, reservations, a real action state machine and multiple validated clips. |
| Rules instead of general AI | editorial.py constructs excerpts and notes through deterministic LangGraph nodes. Replay consumes completed notes, not live task events. | Preserve honest simulation/replay labels; separate live worker integration and provider credentials. |

## Current candidate scope

Eight measured workstations; skeletal leg/arm IK; palm-plane orientation; fingertip contacts; four full-amplitude standing discussions; original 12 identities, 53-bone skeletons and skin weights retained. This is a procedural candidate, not MoCap or the requested 60-clip library.

All generated geometry is subject to playback and visual review. A build/export is not acceptance. Intermediate failed reports must remain distinguishable from final reports. No automatic promotion to production is configured.

## Reproduce

Obtain `v018-integrated-blender` from Actions run `46425893531`, extract to `build/source`, then run the commands in `.github/workflows/interaction-rebuild.yml` in order. The workflow uploads Blender sources, GLBs, renders, browser recordings and reports, including on failure. It returns failure if physical playback checks fail.

Local authoring: Blender 4.3.2 (source saved by Blender 4.5; import warning recorded). CI uses pinned Blender 4.5.0. Browser measurements use headless Chromium/SwiftShader and viewport emulation; they cannot establish performance on physical desktop/mobile hardware. JavaScript heap and GPU object counts are not GPU byte usage.

## Remaining acceptance requirements

- Review all seated/standing poses in real playback and resolve every non-contact collision.
- Add full sit-down/stand-up transitions; no claim that these exist yet.
- Replace procedural candidates with verified, licensed human motion when selected and retargeted.
- Build and independently review 60 clips; no clip-count inflation from parameter variants.
- Add object ownership/grips, seat reservations, navigation and corridor recovery.
- Add dynamic self-collision and full-containment checks; test differing animation phases.
- Connect backend events, persistent projects and live provider execution without mislabeling replay.
- Establish real-device performance, slow-network behavior, context recovery and sustained GPU resource behavior.
- Review preview before any production release.
