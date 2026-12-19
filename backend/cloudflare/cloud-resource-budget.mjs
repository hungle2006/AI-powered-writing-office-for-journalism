// Staged admission for non-AI capacity only; never starts or retries a provider.
// Caller must resolve the pool from trusted server config, hold the exact job
// approval and a durable execution claim, and use the same job ID on all routes.
import {verifiedAppwriteBudget} from '../../services/cloud_resource_core/appwrite-observation.mjs';
import {sha256} from './workflow-background-model.mjs';
import {boundedAppwriteRequest} from './resource-route-admission.mjs';
import {APPWRITE_PILOT_SECONDS as APPWRITE_RUNTIME_SECONDS,
    APPWRITE_PILOT_MB_SECONDS as APPWRITE_RUNTIME_MB_S} from '../../services/cloud_resource_core/core.mjs';

const UUID = /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/;
const TOKEN = /^[a-z0-9][a-z0-9_-]{0,79}$/;
const JOB_ID = /^[a-f0-9]{64}$/;
const APPWRITE_POOL = /^appwrite-org-[a-z0-9][a-z0-9_-]{0,63}$/;
const UNITS = new Set(['requests', 'browser_seconds']);
// Cloudflare Workers Free Browser Sessions permit one launch per 20 real
// seconds. Our timestamps are floored seconds: add one to cover rounding.
const BROWSER_CLEANUP_COOLDOWN_S = 21;

// Fixed SQL, never supplied by a caller. The existing durable background approval,
// exact claim, and unchanged project must still match in the same writer statement.
function currentStatisticsClaim(first, now, cutoff) {
    const [owner, workflow, task, request, version, lease, input] =
        Array.from({length:7}, (_, index) => '?' + (first + index));
    return `AND EXISTS (
      SELECT 1 FROM ai_workflow_runtime_nodes n
      JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id)
      JOIN projects p ON p.id=j.project_id AND p.owner_id=j.owner_id AND p.revision=j.project_revision
      JOIN ai_workflow_background_grants g ON g.owner_id=n.owner_id AND g.workflow_id=n.workflow_id AND g.task_id=n.task_id
      WHERE n.owner_id = ${owner} AND n.workflow_id = ${workflow} AND n.task_id = ${task}
        AND n.request_id = ${request} AND n.version = ${version} AND n.lease = ${lease}
        AND n.prepared_sha256 = ${input} AND n.kind = 'tool' AND n.tool = 'statistics'
        AND n.state = 'computing' AND n.result_json IS NULL AND n.attempts = 1 AND j.control = 'queued'
        AND json_extract(n.events_json,'$[#-1].dispatch') = 'background'
        AND json_extract(n.events_json,'$[#-1].claim_version') = n.version
        AND g.node_version = n.version-1 AND g.job_version = j.version
        AND g.input_sha256 = n.prepared_sha256 AND g.approved_at <= ${now}
        AND ${cutoff} <= MIN(n.expires_at, g.expires_at)
    )`;
}

// Browser duration must leave a whole-second margin because now is floored.
// Even valid-looking capacity cannot use observations in this worker's future.
const reserveStatement = claimGuard => `
INSERT INTO cloud_resource_reservations
    (job_id, pool_id, window_start_s, node_id, units, reserved_at_s, admission_epoch, dispatch_binding_sha256, compute_mb_s)
SELECT ?1, b.pool_id, b.window_start_s, ?3, ?5, ?6, b.admission_epoch, ?8,
    CASE WHEN b.pool_id GLOB 'appwrite-org-*' THEN ${APPWRITE_RUNTIME_MB_S} ELSE 0 END
FROM cloud_resource_budget AS b
WHERE b.pool_id = ?2 AND b.unit = ?4 AND b.hard_stop_verified = 1
  AND b.admission_paused = 0
  AND b.window_start_s <= ?6 AND b.proof_observed_s <= ?6
  AND ?6 < b.window_end_s AND ?6 < b.proof_expires_s
  AND (b.unit != 'browser_seconds' OR ?5 < b.window_end_s - ?6)
  AND (b.pool_id NOT GLOB 'cloudflare-browser-*' OR NOT EXISTS (
      SELECT 1 FROM cloud_resource_reservations AS recent
      WHERE recent.pool_id = b.pool_id AND recent.cleanup_at_s IS NOT NULL
        AND recent.cleanup_at_s > ?6 - ?7
  ))
  AND ?5 <= b.limit_units - COALESCE((
      SELECT SUM(r.units) FROM cloud_resource_reservations AS r
      WHERE r.pool_id = b.pool_id AND r.window_start_s = b.window_start_s
  ), 0)
  AND (b.pool_id NOT GLOB 'appwrite-org-*' OR (
      ?4 = 'requests' AND ?5 = 1 AND ${APPWRITE_RUNTIME_SECONDS} < b.window_end_s - ?6
      AND ${APPWRITE_RUNTIME_MB_S} <= b.compute_limit_mb_s - COALESCE((
          SELECT SUM(r.compute_mb_s) FROM cloud_resource_reservations AS r
          WHERE r.pool_id = b.pool_id AND r.window_start_s = b.window_start_s
      ), 0)
  ))
${claimGuard}
ON CONFLICT DO NOTHING
`;

// Same-window observations may only decrease either ceiling. The existing
// ledger also subtracts all local reservations, even if provider usage may
// already include them. Replacing a cycle is only possible after rollover
// and requires a new operator resume; pre-rollover controls are invalidated.
const REFRESH_APPWRITE = `
INSERT INTO cloud_resource_budget
    (pool_id, unit, window_start_s, window_end_s, proof_expires_s,
     hard_stop_verified, limit_units, proof_observed_s, compute_limit_mb_s)
VALUES (?1, 'requests', ?2, ?3, ?4, 1, ?5, ?6, ?7)
ON CONFLICT (pool_id) DO UPDATE SET
    window_start_s=excluded.window_start_s, window_end_s=excluded.window_end_s,
    proof_observed_s=excluded.proof_observed_s, proof_expires_s=excluded.proof_expires_s,
    hard_stop_verified=excluded.hard_stop_verified,
    limit_units=CASE WHEN excluded.window_start_s = cloud_resource_budget.window_start_s
        THEN MIN(cloud_resource_budget.limit_units, excluded.limit_units)
        ELSE excluded.limit_units END,
    compute_limit_mb_s=CASE WHEN excluded.window_start_s = cloud_resource_budget.window_start_s
        THEN MIN(COALESCE(cloud_resource_budget.compute_limit_mb_s, excluded.compute_limit_mb_s), excluded.compute_limit_mb_s)
        ELSE excluded.compute_limit_mb_s END,
    admission_paused=CASE WHEN excluded.window_start_s = cloud_resource_budget.window_start_s
        THEN cloud_resource_budget.admission_paused ELSE 1 END,
    admission_epoch=cloud_resource_budget.admission_epoch +
        (excluded.window_start_s != cloud_resource_budget.window_start_s)
WHERE cloud_resource_budget.unit = 'requests'
  AND excluded.proof_observed_s > cloud_resource_budget.proof_observed_s
  AND ((excluded.window_start_s = cloud_resource_budget.window_start_s
        AND excluded.window_end_s = cloud_resource_budget.window_end_s)
       OR (excluded.window_start_s >= cloud_resource_budget.window_end_s
           AND cloud_resource_budget.admission_epoch < 9007199254740991))
`;

// Staged, internal only. This writes a ceiling, never a dispatch permission.
// The independent policy and bound must come from trusted server inputs.
export async function refreshAppwriteBudget(db, source, {
    enabled = false, context, bound, policy,
} = {}) {
    if (enabled !== true) return 'held';
    const record = verifiedAppwriteBudget(source, context, bound, policy);
    if (!record) return 'held';
    const {poolId, windowStartS, windowEndS, observedThroughS, expiresS, executions, computeMbSeconds} = record;
    try {
        const reply = await db.prepare(REFRESH_APPWRITE)
            .bind(poolId, windowStartS, windowEndS, expiresS, executions, observedThroughS, computeMbSeconds).run();
        if (reply?.success === true && reply.meta?.changes === 1) return 'refreshed';
        if (reply?.success === true && reply.meta?.changes === 0) return 'held';
    } catch {
        // An uncertain acknowledgement cannot be used to resume or dispatch.
    }
    return 'unknown';
}

// Internal pool control, not a provider RPC or authorization endpoint. The
// caller must validate operator authority and a server-pinned pool before use.
// A budget refresh cannot unpause a pool or revalidate a prior reservation.
export async function setCloudResourcePaused(db, request, {
    enabled = false, now = Math.floor(Date.now() / 1000),
} = {}) {
    if (enabled !== true) return 'held';
    const {poolId, paused, expectedEpoch} = request ?? {};
    if (typeof poolId !== 'string' || !TOKEN.test(poolId) || typeof paused !== 'boolean'
        || !Number.isSafeInteger(expectedEpoch) || expectedEpoch < 0 || expectedEpoch >= Number.MAX_SAFE_INTEGER
        || !Number.isSafeInteger(now) || now < 0) return 'held';
    try {
        const reply = await db.prepare(`
UPDATE cloud_resource_budget
SET admission_paused = ?2, admission_epoch = admission_epoch + 1
WHERE pool_id = ?1 AND admission_epoch = ?3 AND admission_paused != ?2
  AND (?2 = 1 OR (hard_stop_verified = 1 AND limit_units > 0
    AND window_start_s <= ?4 AND proof_observed_s <= ?4
    AND ?4 < proof_expires_s AND ?4 < window_end_s
    AND (pool_id NOT GLOB 'appwrite-org-*' OR compute_limit_mb_s >= ${APPWRITE_RUNTIME_MB_S})))
`).bind(poolId, Number(paused), expectedEpoch, now).run();
        if (reply?.success === true && reply.meta?.changes === 1) return paused ? 'paused' : 'resumed';
        if (reply?.success === true && reply.meta?.changes === 0) return 'held';
    } catch {
        // The write may already be committed. A timeout is not permission
        // to unpause, to use another pool, or to change a saved grant.
    }
    return 'unknown';
}

export function reserveCloudCapacity(db, request, options) {
    return reserve(db, request, options, null);
}

async function reserve(db, request, {
    enabled = false, now = Math.floor(Date.now() / 1000),
} = {}, scope) {
    if (enabled !== true) return 'held';
    const {jobId, poolId, nodeId, unit, units, bindingSha256 = null} = request ?? {};
    if (typeof jobId !== 'string' || !JOB_ID.test(jobId)
        || typeof poolId !== 'string' || !TOKEN.test(poolId)
        || typeof nodeId !== 'string' || !TOKEN.test(nodeId)
        || !UNITS.has(unit) || !Number.isSafeInteger(units) || units < 1 || units > 1_000_000_000
        || (bindingSha256 !== null && (typeof bindingSha256 !== 'string' || !JOB_ID.test(bindingSha256)))
        || !Number.isSafeInteger(now) || now < 0) return 'held';

    if (poolId.startsWith('appwrite') && (!scope || !APPWRITE_POOL.test(poolId))) return 'held';

    try {
        // One atomic writer statement. A pre-read plus insert would allow two
        // nodes in the same pool to obtain its last units simultaneously.
        const reply = await db.prepare(reserveStatement(scope ? currentStatisticsClaim(10, '?6', '?9') : ''))
            .bind(jobId, poolId, nodeId, unit, units, now, BROWSER_CLEANUP_COOLDOWN_S, bindingSha256,
                ...(scope ? [scope.deadlineS, ...scope.claim] : [])).run();
        if (reply?.success !== true) return 'unknown';
        if (reply.meta?.changes === 1) return 'reserved';
        if (reply.meta?.changes === 0) return 'held';
    } catch {
        // A dropped response can follow a committed write. Do not dispatch,
        // release, or try another provider based on this result.
    }
    return 'unknown';
}


// Revalidate a confirmed reservation immediately before a one-shot grant.
// Reading a row is never authority to dispatch. A lost second acknowledgement
// conservatively burns the reservation and cannot be recovered as a grant.
const GRANT_DISPATCH = `
UPDATE cloud_resource_reservations AS r
SET dispatch_granted_at_s = ?6
WHERE r.job_id = ?1 AND r.pool_id = ?2 AND r.node_id = ?3
  AND r.dispatch_binding_sha256 = ?5 AND r.dispatch_granted_at_s IS NULL
  AND r.cleanup_at_s IS NULL AND r.reserved_at_s <= ?6 AND ?15 < ?7 - ?6
  AND EXISTS (
      SELECT 1 FROM cloud_resource_budget AS b
      WHERE b.pool_id = r.pool_id AND b.unit = ?4 AND b.hard_stop_verified = 1
        AND b.admission_paused = 0 AND b.admission_epoch = r.admission_epoch
        AND b.window_start_s = r.window_start_s AND b.window_start_s <= ?6
        AND b.proof_observed_s <= ?6 AND ?6 < b.proof_expires_s AND ?6 < b.window_end_s
        AND (b.unit != 'browser_seconds' OR r.units < b.window_end_s - ?6)
        AND (r.pool_id NOT GLOB 'appwrite-org-*' OR (
            r.compute_mb_s = ${APPWRITE_RUNTIME_MB_S} AND r.units = 1 AND b.unit = 'requests'
            AND ${APPWRITE_RUNTIME_SECONDS} < b.window_end_s - ?6
            AND ?15 < b.proof_expires_s - ?6
            AND b.compute_limit_mb_s >= (SELECT SUM(c.compute_mb_s)
                FROM cloud_resource_reservations AS c
                WHERE c.pool_id = r.pool_id AND c.window_start_s = b.window_start_s)
        ))
        AND b.limit_units >= (SELECT SUM(s.units)
            FROM cloud_resource_reservations AS s
            WHERE s.pool_id = b.pool_id AND s.window_start_s = b.window_start_s)
  )
${currentStatisticsClaim(8, '?6', '?7')}
RETURNING (
    SELECT MIN(?7, b.proof_expires_s, b.window_end_s -
        CASE WHEN b.unit = 'browser_seconds' THEN cloud_resource_reservations.units
             WHEN b.pool_id GLOB 'appwrite-org-*' THEN ${APPWRITE_RUNTIME_SECONDS} - ?15 ELSE 0 END)
    FROM cloud_resource_budget AS b WHERE b.pool_id = cloud_resource_reservations.pool_id
) AS deadline_s
`;

// Internal-only, staged Statistics admission. No provider, endpoint, Appwrite
// configuration, or dispatch. The trusted caller supplies authenticated scope;
// this function validates it against the authoritative existing D1 claim.
export async function authorizeBoundCloudDispatch(db, request, options) {
    // Appwrite requires the owner-preview binding below. The generic route
    // must not authorize it just because the original job lease still fits.
    if (typeof request?.poolId !== 'string' || request.poolId.startsWith('appwrite')
        || (typeof request.nodeId === 'string' && request.nodeId.startsWith('appwrite'))) return 'held';
    return authorizeBoundDispatch(db,request,options);
}

export async function authorizePlannedAppwrite(db, request, options = {}) {
    if (options.enabled !== true) return 'held';
    const bound = await boundedAppwriteRequest(request,options);
    return bound ? authorizeBoundDispatch(db,bound,options,bound.minRunS) : 'held';
}

async function authorizeBoundDispatch(db, request, {
    enabled = false, clock = () => Math.floor(Date.now() / 1000),
} = {}, minRunS = 0) {
    if (enabled !== true || typeof clock !== 'function') return 'held';
    const {poolId, nodeId, unit, units, bindingSha256, deadlineS, claim: raw} = request ?? {};
    const {ownerId, workflowId, taskId, requestId, version, lease, inputSha256} = raw ?? {};
    if (unit !== 'requests' || ![ownerId, workflowId, requestId].every(v => typeof v === 'string' && UUID.test(v))
        || typeof taskId !== 'string' || !/^[a-zA-Z0-9_-]{1,40}$/.test(taskId)
        || !Number.isSafeInteger(version) || version < 2
        || ![lease,inputSha256,bindingSha256].every(v => typeof v === 'string' && JOB_ID.test(v))
        || !Number.isSafeInteger(deadlineS) || deadlineS <= 0) return 'held';

    try {
        // Do not let a new provider, new lease, or changed bytes create another
        // execution key for the same canonical workflow request.
        const jobId = await sha256(JSON.stringify(['office.resource-statistics.v1', ownerId, workflowId, taskId, requestId]));
        const exactBinding = await sha256(JSON.stringify(['office.resource-dispatch.v1', inputSha256, bindingSha256, poolId, nodeId, unit, units]));
        const claim = [ownerId, workflowId, taskId, requestId, version, lease, inputSha256];
        const reservedAt = clock();
        if (!Number.isSafeInteger(reservedAt) || reservedAt < 0 || deadlineS - reservedAt <= minRunS) return 'held';
        const result = await reserve(db, {jobId, poolId, nodeId, unit, units, bindingSha256:exactBinding},
            {enabled, now:reservedAt}, {claim, deadlineS});
        if (result !== 'reserved') return result;
        const now = clock();
        if (!Number.isSafeInteger(now) || now < reservedAt || deadlineS - now <= minRunS) return 'held';
        const reply = await db.prepare(GRANT_DISPATCH)
            .bind(jobId, poolId, nodeId, unit, exactBinding, now, deadlineS, ...claim, minRunS).first();
        if (reply === null) return 'held';
        if (!Number.isSafeInteger(reply?.deadline_s) || reply.deadline_s <= now) return 'unknown';
        // The returned deadline plus this headroom check preserves both the
        // full-cycle 30-second accounting margin and the approved run window.
        const acknowledgedAt = clock();
        return Number.isSafeInteger(acknowledgedAt) && now <= acknowledgedAt && reply.deadline_s - acknowledgedAt > minRunS
            ? 'dispatch_granted' : 'held';
    } catch {
        // No provider has been contacted here. Do not infer that an unknown
        // write permits another reservation, another route, or rollback.
    }
    return 'unknown';
}
