import assert from 'node:assert/strict';
import test from 'node:test';
import {assessModalPrimaryBootstrap as assess} from './modal-primary-bootstrap.mjs';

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
