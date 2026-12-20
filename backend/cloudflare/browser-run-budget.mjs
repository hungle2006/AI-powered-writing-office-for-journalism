// Staged Cloudflare Browser Run Free budget. No binding, browser, network
// calls or public API. Only an approved server adapter may supply the proof.
const ACCOUNT = /^[a-f0-9]{32}$/;
const DAY = 86400;
const FREE_SECONDS = 600;
const MAX_PROOF_AGE = 60;

export function verifiedBrowserRunWindow(proof, expectedAccount, now) {
    if (typeof expectedAccount !== 'string' || !ACCOUNT.test(expectedAccount)
        || !Number.isSafeInteger(now) || now < 0 || now > Number.MAX_SAFE_INTEGER - DAY
        || proof?.accountId !== expectedAccount || proof.plan !== 'workers_free'
        || proof.hardStopVerified !== true || proof.activeSessions !== 0
        || !Number.isSafeInteger(proof.observedAt) || proof.observedAt > now
        || now - proof.observedAt >= MAX_PROOF_AGE
        || !Number.isSafeInteger(proof.usedMillis) || proof.usedMillis < 0) return null;
    const windowStart = now - (now % DAY);
    if (proof.observedAt < windowStart) return null; // Never use yesterday's usage.
    const windowEnd = windowStart + DAY;
    return {
        poolId:'cloudflare-browser-' + expectedAccount,
        windowStart, windowEnd, proofObserved:proof.observedAt,
        proofExpires:Math.min(windowEnd, proof.observedAt + MAX_PROOF_AGE),
        limit:Math.max(0, FREE_SECONDS - Math.ceil(proof.usedMillis / 1000)),
    };
}

const REFRESH = `
INSERT INTO cloud_resource_budget
    (pool_id, unit, window_start_s, window_end_s, proof_expires_s, hard_stop_verified,
     limit_units, proof_observed_s)
VALUES (?1, 'browser_seconds', ?2, ?3, ?4, 1, ?5, ?6)
ON CONFLICT (pool_id) DO UPDATE SET
    window_start_s=excluded.window_start_s, window_end_s=excluded.window_end_s,
    proof_observed_s=excluded.proof_observed_s, proof_expires_s=excluded.proof_expires_s,
    hard_stop_verified=excluded.hard_stop_verified,
    limit_units=CASE WHEN excluded.window_start_s = cloud_resource_budget.window_start_s
        THEN MIN(cloud_resource_budget.limit_units, excluded.limit_units)
        ELSE excluded.limit_units END
WHERE cloud_resource_budget.unit = 'browser_seconds'
  AND excluded.proof_observed_s > cloud_resource_budget.proof_observed_s
  AND ((excluded.window_start_s = cloud_resource_budget.window_start_s
        AND excluded.window_end_s = cloud_resource_budget.window_end_s)
       OR excluded.window_start_s >= cloud_resource_budget.window_end_s)
`;

// Provider usage may overlap with local reservations. Subtracting it as well
// is conservative; never create capacity from a falling usage counter.
export async function refreshBrowserRunBudget(db, proof, {
    enabled = false, expectedAccount, now = Math.floor(Date.now() / 1000),
} = {}) {
    if (enabled !== true) return {status:'held'};
    const record = verifiedBrowserRunWindow(proof, expectedAccount, now);
    if (!record) return {status:'held'};
    const {poolId, windowStart, windowEnd, proofExpires, limit, proofObserved} = record;
    try {
        const reply = await db.prepare(REFRESH)
            .bind(poolId, windowStart, windowEnd, proofExpires, limit, proofObserved).run();
        if (reply?.success === true) {
            if (reply.meta?.changes === 1) return {status:'refreshed', poolId};
            if (reply.meta?.changes === 0) return {status:'held'};
        }
    } catch {
        // Unknown write or no acknowledgement must not start a browser.
    }
    return {status:'unknown'};
}


// This accepts a server-verified terminal receipt, not a caller-supplied
// browser status. Never wire it to an untrusted API without independently
// reconciling the exact provider attempt and checking the durable job claim.
const RECORD_CLEANUP = `
UPDATE OR IGNORE cloud_resource_reservations
SET cleanup_receipt_sha256=?1, cleanup_at_s=?2
WHERE job_id=?3 AND pool_id=?4 AND node_id=?5
  AND cleanup_receipt_sha256 IS NULL AND reserved_at_s<=?2
`;

export async function recordBrowserRunCleanup(db, receipt, {
    enabled = false, expectedAccount, now = Math.floor(Date.now() / 1000),
} = {}) {
    const {accountId, jobId, nodeId, status, receiptSha256} = receipt ?? {};
    if (enabled !== true || typeof expectedAccount !== 'string' || !ACCOUNT.test(expectedAccount)
        || accountId !== expectedAccount || !['confirmed_closed','confirmed_no_session'].includes(status)
        || typeof jobId !== 'string' || !/^[a-f0-9]{64}$/.test(jobId)
        || typeof nodeId !== 'string' || !/^[a-z0-9][a-z0-9_-]{0,79}$/.test(nodeId)
        || typeof receiptSha256 !== 'string' || !/^[a-f0-9]{64}$/.test(receiptSha256)
        || !Number.isSafeInteger(now) || now < 0) return 'held';
    try {
        const reply = await db.prepare(RECORD_CLEANUP)
            .bind(receiptSha256, now, jobId, 'cloudflare-browser-' + expectedAccount, nodeId).run();
        if (reply?.success === true) {
            if (reply.meta?.changes === 1) return 'recorded';
            if (reply.meta?.changes === 0) return 'held';
        }
    } catch {
        // No assumed release after a dropped acknowledgement.
    }
    return 'unknown';
}
