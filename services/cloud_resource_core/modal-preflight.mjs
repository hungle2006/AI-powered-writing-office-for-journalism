// Offline preflight for an already deployed browser candidate. Never calls
// Modal or creates planner admission. The serving runtime does not import it.
const ID = /^[a-z0-9][a-z0-9_-]{0,63}$/i;
const MODAL_BROWSER_NODES = new Set(['modal-01', 'modal-02']);
const MAX_SNAPSHOT_AGE_S = 300;
const MAX_RUNTIME_S = 30;
const MAX_SCALEDOWN_S = 30;
const safe = n => Number.isSafeInteger(n) && n >= 0;
const id = x => typeof x === 'string' && ID.test(x);

function current(observedS, validUntilS, nowS) {
    return [observedS, validUntilS, nowS].every(safe) && observedS <= nowS
        && nowS - observedS < MAX_SNAPSHOT_AGE_S && validUntilS > nowS;
}

// Both teams/services (if configured) must share one pinned workspace and
// one ledger pool; a per-app cap is not a substitute for the workspace cap.
// Inputs are independently verified operator observations, never client data.
export function assessModalBrowser({pin, deployment, billing, worstCaseCents, nowS} = {}) {
    if (!MODAL_BROWSER_NODES.has(pin?.nodeId) || !id(pin.workspaceId)
        || !id(pin.appId) || !id(pin.deploymentId)) return {status:'held', reason:'no_exact_pin'};
    if (!current(deployment?.observedS, deployment?.validUntilS, nowS)
        || deployment.workspaceId !== pin.workspaceId || deployment.appId !== pin.appId
        || deployment.deploymentId !== pin.deploymentId || deployment.capability !== 'browser'
        || deployment.ready !== true || deployment.privateInvocationVerified !== true
        || deployment.isDecider !== false || deployment.gpu !== false
        || deployment.minContainers !== 0 || deployment.maxContainers !== 1
        || deployment.maxConcurrentInputs !== 1 || deployment.automaticRetries !== 0
        || !safe(deployment.startupTimeoutS) || deployment.startupTimeoutS < 1 || deployment.startupTimeoutS > MAX_RUNTIME_S
        || !safe(deployment.timeoutS) || deployment.timeoutS < 1 || deployment.timeoutS > MAX_RUNTIME_S
        || !safe(deployment.scaledownS) || deployment.scaledownS > MAX_SCALEDOWN_S)
        return {status:'held', reason:'deployment_unverified'};

    // Plan and granted credits do not guarantee zero spend. Require an
    // explicitly verified net spend limit and workload-applicable credits.
    if (!current(billing?.observedS, billing?.validUntilS, nowS)
        || billing.workspaceId !== pin.workspaceId || billing.plan !== 'starter'
        || billing.enforcedNetLimitVerified !== true || billing.netSpendLimitCents !== 0
        || billing.creditsApplyToExactWorkload !== true
        || ![billing.cycleStartS, billing.cycleEndS, billing.applicableCreditsRemainingCents,
            billing.workspaceUsageRemainingCents, billing.unmeteredUpperCents, worstCaseCents].every(safe)
        || billing.cycleStartS > billing.observedS || billing.cycleEndS <= nowS
        || billing.validUntilS > billing.cycleEndS || worstCaseCents === 0)
        return {status:'held', reason:'free_only_unverified'};
    const remaining = Math.min(billing.applicableCreditsRemainingCents, billing.workspaceUsageRemainingCents)
        - billing.unmeteredUpperCents;
    const validUntilS = Math.min(deployment.validUntilS, billing.validUntilS, billing.cycleEndS,
        deployment.observedS + MAX_SNAPSHOT_AGE_S, billing.observedS + MAX_SNAPSHOT_AGE_S);
    // Cold start has its own timeout. Keep every phase inside both fresh
    // receipts, with one complete second for integer timestamp rounding.
    if (validUntilS - nowS <= deployment.startupTimeoutS + deployment.timeoutS + deployment.scaledownS)
        return {status:'held', reason:'window_too_short'};
    if (remaining < worstCaseCents) return {status:'held', reason:'quota_exhausted'};
    return {status:'preflight_only', poolId:'modal-workspace-' + pin.workspaceId,
        validUntilS, bookCents:worstCaseCents};
}

// Commission a configured pair as one unit, without authorizing execution.
// Distinct slots cannot alias the same deployed app or gain a second credit
// pool. A separate workspace needs a separate explicitly approved policy.
export function assessModalBrowserPair({primary, secondary, billing, nowS} = {}) {
    if (primary?.pin?.nodeId !== 'modal-01' || secondary?.pin?.nodeId !== 'modal-02')
        return {status:'held', reason:'pair_slots_unverified'};
    if (!billing || primary.pin.workspaceId !== secondary.pin.workspaceId
        || billing.workspaceId !== primary.pin.workspaceId)
        return {status:'held', reason:'workspace_mismatch'};
    if (primary.pin.appId === secondary.pin.appId || primary.pin.deploymentId === secondary.pin.deploymentId)
        return {status:'held', reason:'duplicate_deployment'};

    const results = [primary, secondary].map(input => assessModalBrowser({...input,billing,nowS}));
    const index = results.findIndex(x => x.status !== 'preflight_only');
    if (index !== -1) return {...results[index],nodeId:index === 0 ? 'modal-01' : 'modal-02'};
    // Offer the more conservative single-attempt ceiling; the serving
    // admission layer will still have to enforce one claim for the pool.
    return {status:'preflight_only', poolId:results[0].poolId, maxOutstanding:1,
        validUntilS:Math.min(...results.map(r=>r.validUntilS)),
        bookCents:Math.max(...results.map(r=>r.bookCents))};
}
