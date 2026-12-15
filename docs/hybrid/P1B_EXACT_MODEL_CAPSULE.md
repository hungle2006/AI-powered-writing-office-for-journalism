# Optional exact model background capsule

Status: IMPLEMENTED_NOT_VERIFIED on Production. Flags are absent/off by default.
No production provider inference, entitlement, deployment or closed-browser
model acceptance is implied by the isolated tests described here.

The existing Harness preview compiles the prompt after dependencies complete.
A separate background approval seals that exact preview, AccountAI payload
fingerprint, owner, project/node/job versions, primary provider/model and vault
revision. The additive capsule table extends the existing grant, not a queue.
The payload contains no API key. Source/system prompt hashes and the unchanged
output allowance are sealed so deployment drift requires fresh approval.

The service wake reads only its own capsule and explicitly selected completed
dependencies. It reuses AccountAI and the existing request ledger under a
primary-only, single-attempt capability. Vault reads expose only that role's
approved primary to the authenticated service. Arbitrary project/peer/vault
reads are rejected. Pause/cancel blocks further provider admission while a
legitimate late completion may still save its own outcome. Unknown requests
are never replayed and admissions are never refunded.

Foreground and background AccountAI attempts share optional atomic RPM, TPM,
RPD and TPD admission. An owner/provider/model bucket combines all that owner's
credentials and roles conservatively. Token reservations use UTF-8 byte upper
bounds for task/system text, the existing output allowance and 256 framing
units; these are conservative envelopes, not measured billing tokens. Windows
are rolling 60 seconds and 24 hours. External use of the same provider account
is not observed; an operator must account for it when assigning app budgets.

## Activation gates

Keep `OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED` and
`OFFICE_AI_PROVIDER_QUOTA_ENABLED` off until all gates below are met. Existing
Statistics background behavior remains compatible while these flags are off.

- Apply and independently verify `migration-workflow-background-model.sql`
  and `migration-ai-provider-admission.sql`; preserve prior projects, vault,
  ledgers, grants and checkpoints. Migration reapplication is idempotent.
- Configure the same model/shared-admission flags on Vercel and the existing
  Worker. The model path also requires the existing Harness/background flags.
- Configure expiring server `OFFICE_AI_PROVIDER_LIMITS` JSON entries with
  `provider`, `model`, positive `rpm`, `tpm`, `rpd`, `tpd`,
  `approved_until` and `free_confirmed:true`. No quota or entitlement is guessed.
  Missing, ambiguous or expired policy holds inference before network access.
- For one-model rollout, configure matching optional
  `OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE` on both Vercel and Worker as a JSON
  array containing the exact provider name and model ID. Only foreground calls
  to that pair use its quota; unrelated foreground routes keep their previous
  Free Only checks. Background calls outside the pair are held before claim.
  Omitting the setting retains all-route admission; malformed policy holds.
  Verify matching scope before activation.
- Validate current Free Only entitlement and remaining capacity independently.
  Flag-on admission currently requires a saved vault route; legacy environment
  key routes hold. Existing flag-off behavior is unchanged.
- Use the Agent's already configured primary connection and either a saved
  primary-only route or the plan's primary-only checkbox. The checkbox seals
  `auto:false` and no fallback only for that new plan; it does not edit the
  shared vault or start a request.
  This pilot does not accept selected memory or tool-advice model nodes.
  Dependencies must already be completed so the exact future payload is known.
  A plan approval never grants an unresolved later payload.
- Verify the existing scheduled event and Vercel function can finish the
  unchanged model budget (145 seconds) and save checkpoints. Model-enabled wake
  discovery returns one candidate; response wait is 170 seconds. Models use
  existing Cron, avoiding the shorter HTTP `waitUntil` lifecycle. Statistics
  retains immediate wake. No second schedule, queue or paid resource is added.
- Run live closed-browser model acceptance, duplicate-wake/no-replay,
  quota/cancel/unknown-outcome, saved result reopen and compatibility checks.
  Record current Git/Vercel/Worker identifiers and actual provider usage.

## Isolated verification

`background-model.test.mjs` exercises actual SQLite, AES vault data, exact
scope, stale revisions, cancellation, unknown outcomes, quota axes and combined
roles. `test_harness_runtime.py` exercises the actual Python/JavaScript bridge,
stored payload, completed dependency and AccountAI adapter fixtures; the fake
provider response is not live inference. The workerd rehearsal uses real local
D1/runtime modules with all outbound requests intercepted and checks capsule
persist/claim/shared quota without a provider call.

Rollback: disable model/shared-admission flags first, restore previously
verified Worker/web versions separately, retain all additive tables and data,
then reconcile already recorded outcomes without repeating unknown requests.
