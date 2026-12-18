// Staged admission for non-AI capacity only; never starts or retries a provider.
// Caller must resolve the pool from trusted server config, hold the exact job
// approval and a durable execution claim, and use the same job ID on all routes.
const TOKEN = /^[a-z0-9][a-z0-9_-]{0,79}$/;
const JOB_ID = /^[a-f0-9]{64}$/;
const UNITS = new Set(['requests', 'browser_seconds']);
// Cloudflare Workers Free Browser Sessions permit one launch per 20 real
// seconds. Our timestamps are floored seconds: add one to cover rounding.
const BROWSER_CLEANUP_COOLDOWN_S = 21;

// Browser duration must leave a whole-second margin because now is floored.
// Even valid-looking capacity cannot use observations in this worker's future.
const RESERVE = `
INSERT INTO cloud_resource_reservations
    (job_id, pool_id, window_start_s, node_id, units, reserved_at_s)
SELECT ?1, b.pool_id, b.window_start_s, ?3, ?5, ?6
FROM cloud_resource_budget AS b
WHERE b.pool_id = ?2 AND b.unit = ?4 AND b.hard_stop_verified = 1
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
ON CONFLICT DO NOTHING
`;

export async function reserveCloudCapacity(db, request, {
    enabled = false, now = Math.floor(Date.now() / 1000),
} = {}) {
    if (enabled !== true) return 'held';
    const {jobId, poolId, nodeId, unit, units} = request ?? {};
    if (typeof jobId !== 'string' || !JOB_ID.test(jobId)
        || typeof poolId !== 'string' || !TOKEN.test(poolId)
        || typeof nodeId !== 'string' || !TOKEN.test(nodeId)
        || !UNITS.has(unit) || !Number.isSafeInteger(units) || units < 1 || units > 1_000_000_000
        || !Number.isSafeInteger(now) || now < 0) return 'held';

    try {
        // One atomic writer statement. A pre-read plus insert would allow two
        // nodes in the same pool to obtain its last units simultaneously.
        const reply = await db.prepare(RESERVE)
            .bind(jobId, poolId, nodeId, unit, units, now, BROWSER_CLEANUP_COOLDOWN_S).run();
        if (reply?.success !== true) return 'unknown';
        if (reply.meta?.changes === 1) return 'reserved';
        if (reply.meta?.changes === 0) return 'held';
    } catch {
        // A dropped response can follow a committed write. Do not dispatch,
        // release, or try another provider based on this result.
    }
    return 'unknown';
}
