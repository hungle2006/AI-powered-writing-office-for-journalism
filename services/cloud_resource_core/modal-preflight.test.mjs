import assert from 'node:assert/strict';
import test from 'node:test';
import {assessModalBrowser} from './modal-preflight.mjs';
import {plan} from './core.mjs';

const pin={nodeId:'modal-01',workspaceId:'fixture-workspace',appId:'browser-a',deploymentId:'version-a'};
const d={...pin,capability:'browser',ready:true,privateInvocationVerified:true,isDecider:false,
    gpu:false,minContainers:0,maxContainers:1,maxConcurrentInputs:1,automaticRetries:0,timeoutS:20,scaledownS:10,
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
        {minContainers:1},{maxContainers:2},{maxConcurrentInputs:2},{automaticRetries:1},{timeoutS:31},{scaledownS:31}]){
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
