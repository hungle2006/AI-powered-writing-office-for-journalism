// Offline normalization only. This object is not a signed quota proof, and this
// module must not write D1, call providers, or be exposed as a public endpoint.
const ID = /^[a-z0-9][a-z0-9_-]{0,63}$/;
const FREE_EXECUTIONS = 750_000;
const FREE_GB_HOURS = 100;
const MB_SECONDS_PER_GB_HOUR = 3_600_000;
const FREE_COMPUTE_MB_SECONDS = FREE_GB_HOURS * MB_SECONDS_PER_GB_HOUR;
const MAX_AGE_S = 75 * 60; // draft evaluation threshold, not a billing guarantee
const METRICS = new Set([
    'executions', 'GBHours', 'executionsMBSeconds', 'buildsMBSeconds',
    'functionsExecutions', 'functionsExecutionsMBSeconds', 'functionsBuildsMBSeconds',
    'videosEncodeMBSeconds', 'sandboxesMBSeconds',
]);
const SNAPSHOT_SCHEMA = 'office.appwrite-organization-observation.v1';

function utcMilliseconds(value) {
    if (typeof value !== 'string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{3})?(?:Z|\+00:00)$/.test(value)) return NaN;
    const stamp = Date.parse(value);
    const canonical = value.replace(/\+00:00$/, 'Z').replace(/(\d\d:\d\d:\d\d)Z$/, '$1.000Z');
    return Number.isFinite(stamp) && new Date(stamp).toISOString() === canonical ? stamp : NaN;
}

const count = n => Number.isSafeInteger(n) && n >= 0;

// Organization and aggregation identity must come from the authenticated
// console request context outside this function, not from a project snapshot.
export function normalizeAppwriteObservation(source, context) {
    const {organizationId, plan, aggregation} = source ?? {};
    const {expectedOrganizationId, expectedAggregationId, windowStartS, windowEndS, nowS} = context ?? {};
    if (organizationId !== expectedOrganizationId || typeof organizationId !== 'string' || !ID.test(organizationId)
        || typeof expectedAggregationId !== 'string' || !ID.test(expectedAggregationId)
        || aggregation?.$id !== expectedAggregationId || aggregation.plan !== 'tier-0'
        || plan?.$id !== 'tier-0' || plan.price !== 0 || plan.requiresPaymentMethod !== false
        || plan.usagePerProject !== false || plan.executions !== FREE_EXECUTIONS || plan.GBHours !== FREE_GB_HOURS
        || ![windowStartS, windowEndS, nowS].every(n => count(n) && Number.isSafeInteger(n * 1000))
        || windowStartS > nowS || nowS >= windowEndS || windowEndS - windowStartS > 32 * 86400)
        return null;

    const from = utcMilliseconds(aggregation.from), through = utcMilliseconds(aggregation.to);
    const updated = utcMilliseconds(aggregation.$updatedAt);
    // Expire from actual usage coverage; editing a stale record cannot refresh it.
    if (from !== windowStartS * 1000 || !(from <= through && through <= updated && updated <= nowS * 1000)
        || through >= windowEndS * 1000 || nowS >= Math.floor(through / 1000) + MAX_AGE_S
        || !Array.isArray(aggregation.resources) || aggregation.resources.length > 256)
        return null;

    const meters = new Map();
    for (const row of aggregation.resources) {
        if (!row || typeof row.resourceId !== 'string') return null;
        if (!METRICS.has(row.resourceId)) continue;
        const n = row.value;
        if (meters.has(row.resourceId)
            || (row.resourceId === 'GBHours' ? !Number.isFinite(n) || n < 0 : !count(n))) return null;
        meters.set(row.resourceId, n);
    }
    const at = id => meters.get(id);
    if (meters.size !== METRICS.size || aggregation.usageExecutions !== at('executions')
        || at('functionsExecutions') > at('executions')
        || at('functionsExecutionsMBSeconds') > at('executionsMBSeconds')
        || at('functionsBuildsMBSeconds') > at('buildsMBSeconds')) return null;

    return {
        schema: SNAPSHOT_SCHEMA,
        poolId: 'appwrite-org-' + organizationId,
        windowStartS, windowEndS,
        observedThroughS: Math.floor(through / 1000),
        expiresS: Math.min(windowEndS, Math.floor(through / 1000) + MAX_AGE_S),
        remainingExecutions: Math.max(0, FREE_EXECUTIONS - at('executions')),
        reportedGbHours: at('GBHours'),
        executionMbSeconds: at('executionsMBSeconds'),
        buildMbSeconds: at('buildsMBSeconds'),
        videoMbSeconds: at('videosEncodeMBSeconds'),
        sandboxMbSeconds: at('sandboxesMBSeconds'),
    };
}


// Require a separate verified upper bound on usage through its own short
// validity horizon (including lag, external jobs, and unconfirmed builds).
// A zero-valued aggregate alone cannot produce capacity. This function does
// not collect or attest the bound and is not a public admission endpoint.
export function verifiedAppwriteBudget(source, context, bound, policy) {
    const observed = normalizeAppwriteObservation(source, context);
    if (!observed || bound?.hardStopVerified !== true || bound.meterUnitsVerified !== true
        || bound.organizationId !== context.expectedOrganizationId
        || bound.aggregationId !== context.expectedAggregationId
        || bound.windowStartS !== observed.windowStartS || bound.windowEndS !== observed.windowEndS
        || bound.observedThroughS !== observed.observedThroughS
        || !count(bound.validUntilS) || bound.validUntilS <= context.nowS
        || ![bound.executionsUpper, bound.computeUpperMbSeconds,
            policy?.maxExecutions, policy?.maxComputeMbSeconds].every(count)
        || policy.organizationId !== context.expectedOrganizationId
        || policy.maxExecutions > FREE_EXECUTIONS || policy.maxComputeMbSeconds > FREE_COMPUTE_MB_SECONDS)
        return null;

    const rawCompute = observed.executionMbSeconds + observed.buildMbSeconds
        + observed.videoMbSeconds + observed.sandboxMbSeconds;
    const reportedCompute = Math.ceil(observed.reportedGbHours * MB_SECONDS_PER_GB_HOUR);
    const executionFloor = FREE_EXECUTIONS - observed.remainingExecutions;
    if (!count(rawCompute) || !count(reportedCompute)
        || bound.computeUpperMbSeconds < Math.max(rawCompute, reportedCompute)
        || bound.executionsUpper < executionFloor) return null;

    return {...observed, expiresS:Math.min(observed.expiresS, bound.validUntilS),
        executions:Math.min(policy.maxExecutions, Math.max(0, FREE_EXECUTIONS - bound.executionsUpper)),
        computeMbSeconds:Math.min(policy.maxComputeMbSeconds, Math.max(0, FREE_COMPUTE_MB_SECONDS - bound.computeUpperMbSeconds))};
}
