// Staged, offline only. Pre-deploy evidence is separate from a live receipt.
// No provider client, serving import, credential lookup, or reservation here.
const REF = /^[a-zA-Z0-9][a-zA-Z0-9_-]{3,127}$/;
const SHA = /^[a-f0-9]{64}$/;
const MAX_AGE_S = 300;
const PHASES = ['build_or_pull','startup','probe','cleanup'];
const safe = n => Number.isSafeInteger(n) && n >= 0;
const match = (v, pattern) => typeof v === 'string' && pattern.test(v);
const current = (proof, now) => [proof?.observedS,proof?.validUntilS,now].every(safe)
    && proof.observedS <= now && now - proof.observedS < MAX_AGE_S && proof.validUntilS > now;
const hold = reason => ({status:'held',reason});

export function assessModalPrimaryBootstrap({pin, scope, billing, bounds, nowS} = {}) {
    if (pin?.nodeId !== 'modal-01' || pin.workspaceSlug !== 'hungle2006'
        || !match(pin.workspaceId, REF) || pin.environment !== 'main'
        || pin.appName !== 'office-browser-01' || !match(pin.artifactSha256, SHA))
        return hold('primary_pin_required');
    // The operator must verify role and exact no-egress recipe separately.
    if (!current(scope,nowS) || scope.workspaceId !== pin.workspaceId
        || scope.environment !== pin.environment || scope.appName !== pin.appName
        || scope.artifactSha256 !== pin.artifactSha256 || scope.role !== 'contributor'
        || scope.execution !== 'fixed_inline_fixture' || scope.maxDeployments !== 1
        || scope.maxProbes !== 1 || scope.cpuOnly !== true || scope.noVolumes !== true
        || scope.privateOnly !== true || scope.probeNoEgress !== true
        || scope.noWarmContainers !== true || scope.noAutomaticRetry !== true)
        return hold('scope_unverified');
    if (!current(billing,nowS) || billing.workspaceId !== pin.workspaceId
        || billing.plan !== 'starter' || billing.enforcedNetLimitVerified !== true
        || billing.netSpendLimitCents !== 0 || billing.creditsApplyToExactWorkload !== true
        || ![billing.cycleStartS,billing.cycleEndS,billing.applicableCreditsRemainingCents,
            billing.workspaceUsageRemainingCents,billing.unmeteredUpperCents].every(safe)
        || billing.cycleStartS > billing.observedS || billing.validUntilS > billing.cycleEndS)
        return hold('free_only_unverified');
    if (!current(bounds,nowS) || bounds.workspaceId !== pin.workspaceId
        || bounds.artifactSha256 !== pin.artifactSha256 || bounds.upperBoundVerified !== true
        || !Array.isArray(bounds.phases) || bounds.phases.length !== PHASES.length)
        return hold('cost_unbounded');

    let cents=0, seconds=0;
    for (const [i, phase] of bounds.phases.entries()){
        if (phase?.name !== PHASES[i] || !safe(phase.centsUpper) || !safe(phase.secondsUpper)
            || phase.secondsUpper === 0) return hold('cost_unbounded');
        cents += phase.centsUpper;
        seconds += phase.secondsUpper;
    }
    if (!safe(cents) || cents === 0 || !safe(seconds)) return hold('cost_unbounded');
    const validUntilS = Math.min(...[scope,billing,bounds].flatMap(p=>[p.validUntilS,p.observedS+MAX_AGE_S]));
    if (validUntilS-nowS <= seconds) return hold('window_too_short');
    if (Math.min(billing.applicableCreditsRemainingCents,billing.workspaceUsageRemainingCents)
        - billing.unmeteredUpperCents < cents) return hold('quota_exhausted');
    // Passing is not a grant, a deployment, or permission to retry.
    return {status:'preflight_only',nodeId:pin.nodeId,maxOutstanding:1,validUntilS,bookCents:cents};
}
