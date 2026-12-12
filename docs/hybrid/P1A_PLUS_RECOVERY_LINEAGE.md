# Assisted research recovery lineage candidate

The existing no-match recovery button can create a separately approved successor for the exact Sofia Native Search → Mia → Eva template. It does not advance a blocked original. The immutable parent link is stored as office.harness-recovery.v1 inside the existing ai_workflows.plan_json, visible when reopening the child. No data migration is needed.

Constraints: authenticated owner, unchanged project UUID/revision/SHA and plan goal, one currently saved empty Native Search checkpoint, exact replacement public query, no past model attempt, no reuse of prepared fingerprints, successor budget stays at three nodes. The SQL transaction binds parent version, plan, and result, permits one successor per parent, and caps recovery lineage depth at three in addition to the global workflow cap. The no-match checkpoint remains immutable; the successor starts at zero attempts with new request IDs and no consent or reservation.

OFFICE_HARNESS_RECOVERY_ENABLED defaults off on both Vercel and Worker. To roll out, first verify the Worker implementation with existing bindings and backups; enabled Vercel rejects a missing Worker protocol instead of silently dropping the linkage. Validate a true missing-source → explicit new plan → new exact search → explicit model flow, both reopened workflows, idempotent same-ID retry, and older mixed/legacy plan deserialization. Rollback: turn flags off (reads still show saved parent references), leaving unrelated behaviors and all rows untouched. Do not remove historical recovery metadata.

### Production Worker release preparation

The live canonical Vercel production configuration points to the existing Cloud Worker (despite its historical preview name). Before deployment, the active module digests were matched against the reviewed baseline; seven modules were kept byte-for-byte, with only `workflow-runtime.mjs` replaced. The read-only D1 quick check returned `ok`, and the staged version was verified to retain existing runtime settings and bindings except the additional recovery flag. The previous immutable Worker version is the rollback target. No D1 schema or paid resources were changed.
