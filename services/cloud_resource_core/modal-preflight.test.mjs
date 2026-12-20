import assert from 'node:assert/strict';
import test from 'node:test';
import {assessModalBrowser} from './modal-preflight.mjs';
import {plan} from './core.mjs';

const pin={nodeId:'modal-01',workspaceId:'fixture-workspace',appId:'browser-a',deploymentId:'version-a'};
const d={...pin,capability:'browser',ready:true,privateInvocationVerified:true,isDecider:false,
    gpu:false,minContainers:0,maxContainers:1,maxConcurrentInputs:1,automaticRetries:0,startupTimeoutS:30,timeoutS:20,scaledownS:10,
    observedS:150,validUntilS:240};
const b={workspaceId:pin.workspaceId,plan:'starter',enforcedNetLimitVerified:true,netSpendLimitCents:0,
    creditsApplyToExactWorkload:true,cycleStartS:100,cycleEndS:300,applicableCreditsRemainingCents:15,
    workspaceUsageRemainingCents:12,unmeteredUpperCents:2,observedS:150,validUntilS:240};
const valid={pin,deployment:d,billing:b,nowS:170,worstCaseCents:10};

test('two exact Modal deployment preflights share a workspace pool but permit no ongoing dispatch',()=>{
    const expect={status:'preflight_only',poolId:'modal-workspace-fixture-workspace',validUntilS:240,bookCents:10};
    assert.deepEqual(assessModalBrowser(valid),expect);
    const second={...pin,nodeId:'modal-02',appId:'browser-b',deploymentId:'version-b'};
    assert.deepEqual(assessModalBrowser({...valid,pin:second,deployment:{...d,...second}}),expect);
    assert.equal(plan({capability:'browser',unit:'browser_seconds',approved:{nodeId:pin.nodeId}},
        {now:170000}).status,'wait');
});

test('readiness, private access, exact deployment and bounded scale/retry must all be verified',()=>{
    for(const change of [{ready:false},{isDecider:true},{privateInvocationVerified:false},{workspaceId:'elsewhere'},
        {deploymentId:'changed'},{observedS:171},{validUntilS:170},{capability:'computer-use'},{gpu:true},
        {minContainers:1},{maxContainers:2},{maxConcurrentInputs:2},{automaticRetries:1},{startupTimeoutS:undefined},{startupTimeoutS:0},{startupTimeoutS:31},{timeoutS:31},{scaledownS:31}]){
        assert.deepEqual(assessModalBrowser({...valid,deployment:{...d,...change}}),
            {status:'held',reason:'deployment_unverified'});
    }
});

test('credits or a startup plan alone are not a zero-cost receipt; insufficient or expiring quota holds',()=>{
    for(const change of [{enforcedNetLimitVerified:false},{netSpendLimitCents:1},{netSpendLimitCents:null},{plan:'team'},
        {creditsApplyToExactWorkload:false},{workspaceId:'another'},{observedS:171},{cycleStartS:151},{cycleEndS:239}]){
        assert.equal(assessModalBrowser({...valid,billing:{...b,...change}}).reason,'free_only_unverified');
    }
    assert.equal(assessModalBrowser({...valid,billing:{...b,unmeteredUpperCents:3}}).reason,'quota_exhausted');
    assert.equal(assessModalBrowser({...valid,billing:{...b,validUntilS:200}}).reason,'window_too_short');
});

test('admission window covers cold start, run, and cleanup and cannot outlive fresh proof',()=>{
    for(const end of [200,229,230]){
        assert.deepEqual(assessModalBrowser({...valid,billing:{...b,validUntilS:end}}),
            {status:'held',reason:'window_too_short'});
    }
    assert.equal(assessModalBrowser({...valid,billing:{...b,validUntilS:231}}).status,'preflight_only');
    const delayed={...valid,nowS:400,deployment:{...d,observedS:150,validUntilS:900},
        billing:{...b,observedS:399,validUntilS:900,cycleEndS:950}};
    assert.equal(assessModalBrowser(delayed).reason,'window_too_short');
    const reverified={...delayed,deployment:{...delayed.deployment,observedS:390}};
    assert.equal(assessModalBrowser(reverified).validUntilS,690);
    assert.equal(assessModalBrowser({...reverified,billing:{...reverified.billing,observedS:385}}).validUntilS,685);
});

test('pair validates distinct deployments, binds one workspace limit and exposes at most one slot', async()=>{
    const {assessModalBrowserPair} = await import('./modal-preflight.mjs');
    const next={...pin,nodeId:'modal-02',appId:'browser-b',deploymentId:'version-b'};
    const secondary={pin:next,deployment:{...d,...next,validUntilS:235},worstCaseCents:8};
    // A caller cannot smuggle in a different billing snapshot per candidate.
    const pair={primary:valid,secondary:{...secondary,billing:{...b,netSpendLimitCents:1}},billing:b,nowS:170};
    assert.deepEqual(assessModalBrowserPair(pair),{status:'preflight_only',poolId:'modal-workspace-fixture-workspace',
        maxOutstanding:1,validUntilS:235,bookCents:10});
    assert.equal(assessModalBrowserPair({...pair,secondary:{...secondary,pin:{...next,appId:pin.appId}}}).reason,'duplicate_deployment');
    assert.equal(assessModalBrowserPair({...pair,secondary:{...secondary,pin:{...next,workspaceId:'other'}}}).reason,'workspace_mismatch');
    assert.equal(assessModalBrowserPair({...pair,primary:secondary}).reason,'pair_slots_unverified');
    assert.equal(assessModalBrowserPair({...pair,secondary:{...secondary,worstCaseCents:11}}).reason,'quota_exhausted');
    assert.deepEqual(assessModalBrowserPair({...pair,secondary:{...secondary,deployment:{...secondary.deployment,ready:false}}}),
        {status:'held',reason:'deployment_unverified',nodeId:'modal-02'});
});
