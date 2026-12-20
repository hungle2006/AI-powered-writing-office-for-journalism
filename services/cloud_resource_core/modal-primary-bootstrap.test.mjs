import assert from 'node:assert/strict';
import test from 'node:test';
import {assessModalPrimaryBootstrap as assess, assessModalSharedBootstrap as assessPair,
    assessModalIndependentBootstrap as assessIndependent} from './modal-primary-bootstrap.mjs';

const pin={nodeId:'modal-01',workspaceSlug:'hungle2006',workspaceId:'fixture-workspace',environment:'main',
    appName:'office-browser-01',artifactSha256:'a'.repeat(64)};
const time={observedS:100,validUntilS:290};
const scope={...pin,...time,role:'contributor',execution:'fixed_inline_fixture',maxDeployments:1,maxProbes:1,
    cpuOnly:true,noVolumes:true,privateOnly:true,probeNoEgress:true,noWarmContainers:true,noAutomaticRetry:true};
const billing={...time,workspaceId:pin.workspaceId,plan:'starter',enforcedNetLimitVerified:true,
    netSpendLimitCents:0,creditsApplyToExactWorkload:true,cycleStartS:90,cycleEndS:300,
    applicableCreditsRemainingCents:9,workspaceUsageRemainingCents:7,unmeteredUpperCents:1};
const phases=[
    {name:'build_or_pull',centsUpper:3,secondsUpper:60},
    {name:'startup',centsUpper:1,secondsUpper:30},
    {name:'probe',centsUpper:1,secondsUpper:30},
    {name:'cleanup',centsUpper:1,secondsUpper:15},
];
const bounds={...time,workspaceId:pin.workspaceId,artifactSha256:pin.artifactSha256,upperBoundVerified:true,phases};
const input={pin,scope,billing,bounds,nowS:140};

test('exact primary and all four phases produce only a bounded estimate',()=>{
    assert.deepEqual(assess(input),{status:'preflight_only',nodeId:'modal-01',maxOutstanding:1,validUntilS:290,bookCents:6});
});
test('no slot 02, other workspace, unpinned artifact or other environment',()=>{
    for(const change of [{nodeId:'modal-02'},{workspaceSlug:'different'},{environment:'dev'},
        {appName:'office-jeeves'},{artifactSha256:'unverified'}])
        assert.equal(assess({...input,pin:{...pin,...change}}).reason,'primary_pin_required');
    for(const change of [{role:'viewer'},{workspaceId:'different'},{maxDeployments:2},{maxProbes:2},{cpuOnly:false},
        {noVolumes:false},{privateOnly:false},{probeNoEgress:false},{noWarmContainers:false},{noAutomaticRetry:false}])
        assert.equal(assess({...input,scope:{...scope,...change}}).reason,'scope_unverified');
});
test('Starter credits do not substitute for the exact verified $0 cap and available headroom',()=>{
    for(const change of [{netSpendLimitCents:1},{enforcedNetLimitVerified:false},{workspaceId:'other'},
        {creditsApplyToExactWorkload:false},{observedS:141},{cycleEndS:280}])
        assert.equal(assess({...input,billing:{...billing,...change}}).reason,'free_only_unverified');
    assert.equal(assess({...input,billing:{...billing,unmeteredUpperCents:2}}).reason,'quota_exhausted');
});
test('a build without independent cost/time bounds cannot start',()=>{
    for(const bad of [undefined,{...bounds,upperBoundVerified:false},{...bounds,phases:phases.slice(1)},
        {...bounds,artifactSha256:'b'.repeat(64)},{...bounds,phases:[{...phases[0],secondsUpper:0},...phases.slice(1)]},
        {...bounds,phases:[{...phases[0],centsUpper:Number.MAX_SAFE_INTEGER},...phases.slice(1)]}])
        assert.equal(assess({...input,bounds:bad}).reason,'cost_unbounded');
    assert.equal(assess({...input,bounds:{...bounds,validUntilS:275}}).reason,'window_too_short');
    assert.equal(assess({...input,bounds:{...bounds,validUntilS:276}}).status,'preflight_only');
});


test('02 uses the identical requirements on one shared budget and starts only after 01 clears',()=>{
    const phaseBudget=phases.map(phase=>({...phase,secondsUpper:phase.secondsUpper/5}));
    const second={...pin,nodeId:'modal-02',appName:'office-browser-02',artifactSha256:'b'.repeat(64)};
    const pair={
        primary:{pin,scope,bounds:{...bounds,phases:phaseBudget}},
        secondary:{pin:second,scope:{...scope,...second},bounds:{...bounds,artifactSha256:second.artifactSha256,phases:phaseBudget}},
        billing:{...billing,applicableCreditsRemainingCents:13,workspaceUsageRemainingCents:13},
        pairProof:{...time,workspaceId:pin.workspaceId,distinctCredentialPairsVerified:true},nowS:140,
    };
    assert.deepEqual(assessPair(pair),{status:'preflight_only',poolId:'modal-workspace-fixture-workspace',
        validUntilS:290,bookCents:12,maxOutstanding:1,order:['modal-01','modal-02'],requireConfirmedCleanup:true});
    // Each app individually fits six cents. The pair must not count the
    // same six cents twice, even with a separate billing object on slot 02.
    assert.equal(assessPair({...pair,billing,secondary:{...pair.secondary,billing:pair.billing}}).reason,'pair_quota_exhausted');
    assert.equal(assessPair({...pair,secondary:{...pair.secondary,pin:{...second,workspaceId:'other'}}}).reason,'pair_workspace_mismatch');
    assert.equal(assessPair({...pair,pairProof:{...pair.pairProof,distinctCredentialPairsVerified:false}}).reason,'pair_identity_unverified');
    assert.equal(assessPair({...pair,pairProof:{...pair.pairProof,validUntilS:194}}).reason,'pair_window_too_short');
    assert.deepEqual(assessPair({...pair,secondary:{...pair.secondary,scope:{...pair.secondary.scope,role:'viewer'}}}),
        {status:'held',reason:'scope_unverified',nodeId:'modal-02'});
    assert.equal(assessPair({...pair,secondary:{...pair.secondary,pin:{...second,appName:'office-browser-01'}}}).reason,
        'workspace_app_pin_required');
});


test('independent slot uses only its owner-pinned workspace and never borrows quota',()=>{
    const second={workspaceSlug:'fixture-secondary',workspaceId:'fixture-workspace-02',environment:'qa'};
    const operatorPolicy={mode:'two_independent_fixed_slots',crossWorkspaceFallback:false,
        primary:{workspaceSlug:pin.workspaceSlug,workspaceId:pin.workspaceId,environment:'main'},secondary:second};
    const secondPin={...pin,...second,nodeId:'modal-02',appName:'office-browser-02'};
    const approval={...time,...secondPin,purpose:'fixed_inline_fixture'};
    const identity={...time,...second,nodeId:'modal-02',credentialBindingVerified:true};
    const isolated={pin:secondPin,operatorPolicy,approval,identity,scope:{...scope,...secondPin},
        billing:{...billing,workspaceId:second.workspaceId},bounds:{...bounds,workspaceId:second.workspaceId},nowS:140};
    assert.deepEqual(assessIndependent(isolated),{status:'preflight_only',nodeId:'modal-02',maxOutstanding:1,
        validUntilS:290,bookCents:6,poolId:'modal-workspace-fixture-workspace-02',crossWorkspaceFallback:false});
    assert.equal(assessIndependent({...isolated,billing}).reason,'free_only_unverified');
    assert.equal(assessIndependent({...isolated,billing:{...isolated.billing,unmeteredUpperCents:2},backup:{billing}}).reason,'quota_exhausted');
    assert.equal(assessIndependent({...isolated,operatorPolicy:{...operatorPolicy,crossWorkspaceFallback:true}}).reason,'independent_policy_unverified');
    assert.equal(assessIndependent({...isolated,operatorPolicy:{...operatorPolicy,secondary:{...second,workspaceId:pin.workspaceId}}}).reason,
        'independent_policy_unverified');
    assert.equal(assessIndependent({...isolated,approval:{...approval,workspaceId:pin.workspaceId}}).reason,'independent_assignment_mismatch');
    assert.equal(assessIndependent({...isolated,identity:{...identity,workspaceSlug:pin.workspaceSlug}}).reason,'independent_identity_unverified');
    assert.equal(assessIndependent({...isolated,identity:{...identity,validUntilS:275}}).reason,'window_too_short');
    assert.equal(assessIndependent({...isolated,approval:{...approval,nodeId:'modal-01'}}).reason,'exact_slot_approval_required');
    assert.equal(assessIndependent({...isolated,bounds:{...bounds}}).reason,'cost_unbounded');
});

test('315-second cold build holds; a verified prebuilt image is separately pinned and time-bounded',()=>{
    const fresh={observedS:100,validUntilS:500};
    const nowS=100;
    const operatorPolicy={mode:'two_independent_fixed_slots',crossWorkspaceFallback:false,
        primary:pin,secondary:{workspaceSlug:'fixture-secondary',workspaceId:'fixture-workspace-02',environment:'main'}};
    const approval={...pin,...fresh,purpose:'fixed_inline_fixture'};
    const identity={...pin,...fresh,credentialBindingVerified:true};
    const cold={pin,operatorPolicy,approval,identity,scope:{...scope,...fresh},nowS,
        billing:{...billing,...fresh,cycleEndS:600},
        bounds:{...bounds,...fresh,phases:[{...phases[0],secondsUpper:240},...phases.slice(1)]}};
    assert.deepEqual(assessIndependent(cold),{status:'held',reason:'window_too_short'});

    const imageId='im-Fixture1234';
    const reuse={...cold,pin:{...pin,imageMode:'prebuilt',imageId},approval:{...approval,imageId},
        scope:{...cold.scope,imageId},
        bounds:{...cold.bounds,imageId,phases:[{...phases[0],name:'reuse_image',secondsUpper:5},...phases.slice(1)]},
        prebuilt:{...fresh,workspaceId:pin.workspaceId,environment:pin.environment,imageId,
            artifactSha256:pin.artifactSha256,state:'ready',provisioningClosed:true,reuseWithoutBuildVerified:true}};
    assert.deepEqual(assessIndependent(reuse),{status:'preflight_only',nodeId:pin.nodeId,maxOutstanding:1,
        validUntilS:400,bookCents:6,poolId:'modal-workspace-fixture-workspace',crossWorkspaceFallback:false,imageId,
        environment:pin.environment,artifactSha256:pin.artifactSha256});
    for (const patch of [{imageId:'im-Another1234'},{workspaceId:'another-workspace'},{environment:'qa'},
        {artifactSha256:'a'.repeat(63)+'b'},{observedS:99,validUntilS:99},{state:'building'},
        {provisioningClosed:false},{reuseWithoutBuildVerified:false}])
        assert.equal(assessIndependent({...reuse,prebuilt:{...reuse.prebuilt,...patch}}).reason,'prebuilt_image_unverified');
    assert.equal(assessIndependent({...reuse,prebuilt:undefined}).reason,'prebuilt_image_unverified');
    assert.equal(assessIndependent({...reuse,approval:{...reuse.approval,imageId:undefined}}).reason,'prebuilt_image_unverified');
    assert.equal(assessIndependent({...reuse,scope:{...reuse.scope,imageId:undefined}}).reason,'prebuilt_image_unverified');
    assert.equal(assessIndependent({...reuse,bounds:{...reuse.bounds,imageId:undefined}}).reason,'prebuilt_image_unverified');
    assert.equal(assessIndependent({...reuse,bounds:{...cold.bounds,imageId}}).reason,'cost_unbounded');
    assert.equal(assessIndependent({...reuse,prebuilt:{...reuse.prebuilt,validUntilS:180}}).reason,'window_too_short');
    assert.equal(assessIndependent({...reuse,prebuilt:{...reuse.prebuilt,validUntilS:181}}).validUntilS,181);
    assert.equal(assessIndependent({...cold,bounds:reuse.bounds}).reason,'prebuilt_image_unverified');
});
