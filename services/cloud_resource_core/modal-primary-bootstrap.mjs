// Staged, offline only. Pre-deploy evidence is separate from a live receipt.
// No provider client, serving import, credential lookup, or reservation here.
const REF = /^[a-zA-Z0-9][a-zA-Z0-9_-]{3,127}$/;
const SLUG = /^[a-z0-9][a-z0-9_-]{0,127}$/;
const SHA = /^[a-f0-9]{64}$/;
const MAX_AGE_S = 300;
const APPS = Object.freeze({'modal-01':'office-browser-01','modal-02':'office-browser-02'});
const PHASES = ['build_or_pull','startup','probe','cleanup'];
const safe = n => Number.isSafeInteger(n) && n >= 0;
const match = (v, pattern) => typeof v === 'string' && pattern.test(v);
const current = (proof, now) => [proof?.observedS,proof?.validUntilS,now].every(safe)
    && proof.observedS <= now && now - proof.observedS < MAX_AGE_S && proof.validUntilS > now;
const hold = reason => ({status:'held',reason});

function assessModalBootstrap({pin, scope, billing, bounds, nowS} = {}, expected = {workspaceSlug:'hungle2006',environment:'main'}) {
    if (!Object.hasOwn(APPS,pin?.nodeId) || pin.workspaceSlug !== expected.workspaceSlug
        || !match(pin.workspaceId, REF) || pin.environment !== expected.environment
        || pin.appName !== APPS[pin.nodeId] || !match(pin.artifactSha256, SHA))
        return hold('workspace_app_pin_required');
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
    return {status:'preflight_only',nodeId:pin.nodeId,maxOutstanding:1,validUntilS,bookCents:cents,seconds};
}


export function assessModalPrimaryBootstrap(input = {}) {
    if (input.pin?.nodeId !== 'modal-01') return hold('primary_pin_required');
    const {seconds, ...result}=assessModalBootstrap(input);
    return result.reason === 'workspace_app_pin_required' ? hold('primary_pin_required') : result;
}

// A paired commissioning review takes one workspace snapshot, not separate
// self-reported credits. The first attempt needs terminal cleanup before the
// second; the caller still needs a persisted single-slot grant for each.
export function assessModalSharedBootstrap({primary,secondary,billing,pairProof,nowS} = {}) {
    if (primary?.pin?.nodeId !== 'modal-01' || secondary?.pin?.nodeId !== 'modal-02'
        || primary.pin.workspaceId !== secondary.pin.workspaceId)
        return hold('pair_workspace_mismatch');
    const workspaceId=primary.pin.workspaceId;
    if (!current(pairProof,nowS) || pairProof.workspaceId !== workspaceId
        || pairProof.distinctCredentialPairsVerified !== true) return hold('pair_identity_unverified');
    const results=[primary,secondary].map(input=>assessModalBootstrap({...input,billing,nowS}));
    for(const [i,r] of results.entries())if(r.status !== 'preflight_only')
        return {...r,nodeId:i === 0 ? 'modal-01' : 'modal-02'};
    const validUntilS=Math.min(pairProof.validUntilS,pairProof.observedS+MAX_AGE_S,...results.map(r=>r.validUntilS));
    const seconds=results[0].seconds+results[1].seconds;
    const cents=results[0].bookCents+results[1].bookCents;
    if (!safe(seconds) || validUntilS-nowS <= seconds) return hold('pair_window_too_short');
    if (!safe(cents) || Math.min(billing.applicableCreditsRemainingCents,billing.workspaceUsageRemainingCents)
        - billing.unmeteredUpperCents < cents) return hold('pair_quota_exhausted');
    return {status:'preflight_only',poolId:'modal-workspace-'+workspaceId,validUntilS,bookCents:cents,
        maxOutstanding:1,order:['modal-01','modal-02'],requireConfirmedCleanup:true};
}


// An independent workspace is an explicit, fixed assignment, never a
// backup when another workspace runs out of credits or a dispatch is unknown.
// This helper evaluates just the one owner-approved route and its one billing
// observation. It cannot trigger jobs or expose credentials.
export function assessModalIndependentBootstrap({
    operatorPolicy, approval, pin, identity, scope, billing, bounds, nowS,
} = {}) {
    const selected=approval?.nodeId;
    if (!Object.hasOwn(APPS,selected) || selected !== pin?.nodeId
        || approval.purpose !== 'fixed_inline_fixture' || !current(approval,nowS))
        return hold('exact_slot_approval_required');
    const first=operatorPolicy?.primary;
    const second=operatorPolicy?.secondary;
    const validPin = v => match(v?.workspaceSlug,SLUG) && match(v?.workspaceId,REF) && match(v?.environment,SLUG);
    if (!validPin(first) || !validPin(second)
        || first.workspaceSlug !== 'hungle2006' || first.environment !== 'main'
        || first.workspaceSlug === second.workspaceSlug || first.workspaceId === second.workspaceId
        || operatorPolicy.mode !== 'two_independent_fixed_slots' || operatorPolicy.crossWorkspaceFallback !== false)
        return hold('independent_policy_unverified');
    const target=selected === 'modal-01' ? first : second;
    if (pin.workspaceSlug !== target.workspaceSlug || pin.workspaceId !== target.workspaceId
        || pin.environment !== target.environment || pin.appName !== APPS[selected]
        || approval.workspaceId !== target.workspaceId || approval.environment !== target.environment
        || approval.appName !== pin.appName || approval.artifactSha256 !== pin.artifactSha256)
        return hold('independent_assignment_mismatch');
    if (!current(identity,nowS) || identity.nodeId !== selected || identity.workspaceSlug !== target.workspaceSlug
        || identity.workspaceId !== target.workspaceId || identity.environment !== target.environment
        || identity.credentialBindingVerified !== true)
        return hold('independent_identity_unverified');
    const {seconds,...result}=assessModalBootstrap({pin,scope,billing,bounds,nowS},target);
    if (result.status !== 'preflight_only') return result;
    const validUntilS=Math.min(result.validUntilS,approval.validUntilS,identity.validUntilS,
        approval.observedS+MAX_AGE_S,identity.observedS+MAX_AGE_S);
    if(validUntilS-nowS <= seconds) return hold('window_too_short');
    return {...result,validUntilS,poolId:'modal-workspace-'+target.workspaceId,crossWorkspaceFallback:false};
}
