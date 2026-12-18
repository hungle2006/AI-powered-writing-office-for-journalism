import assert from 'node:assert/strict';
import test from 'node:test';
import {normalizeAppwriteObservation as normalize} from './appwrite-observation.mjs';

const stamp = n => new Date(n * 1000).toISOString();
const start = 1800000000, end = start + 30 * 86400;
const context = {
    expectedOrganizationId:'fixture', expectedAggregationId:'fixture-current',
    windowStartS:start, windowEndS:end, nowS:start + 3700,
};
function source() {
    return {
        organizationId:'fixture',
        plan:{$id:'tier-0', price:0, requiresPaymentMethod:false, usagePerProject:false, executions:750000, GBHours:100},
        aggregation:{
            $id:'fixture-current', plan:'tier-0', from:stamp(start),
            to:stamp(start + 3600).replace(/Z$/, '+00:00'), $updatedAt:stamp(start + 3602),
            usageExecutions:20,
            resources:Object.entries({executions:20, GBHours:2.5,
                executionsMBSeconds:60000, buildsMBSeconds:125000,
                functionsExecutions:18, functionsExecutionsMBSeconds:51000,
                functionsBuildsMBSeconds:99000, videosEncodeMBSeconds:0,
                sandboxesMBSeconds:0, storage:123}).map(([resourceId,value])=>({resourceId,value})),
        },
    };
}
test('keeps a dated organization observation, both compute components and no grant',()=>{
    assert.deepEqual(normalize(source(),context), {
        schema:'office.appwrite-organization-observation.v1',poolId:'appwrite-org-fixture',
        windowStartS:start,windowEndS:end,observedThroughS:start+3600,expiresS:start+8100,
        remainingExecutions:749980,reportedGbHours:2.5,executionMbSeconds:60000,buildMbSeconds:125000,
        videoMbSeconds:0,sandboxMbSeconds:0,
    });
});
test('rejects wrong binding, priced, paid, changed or project-scoped plans',()=>{
    for(const edit of [
        x=>x.organizationId='wrong',x=>x.aggregation.$id='other',
        x=>x.plan.$id='tier-1',x=>x.plan.price=1,x=>x.plan.requiresPaymentMethod=true,
        x=>x.plan.usagePerProject=true,x=>x.plan.GBHours=101,x=>x.plan.executions=800000,
        x=>x.aggregation.plan='tier-1',
    ]) {const x=source();edit(x);assert.equal(normalize(x,context),null);}
    assert.equal(normalize(null,null),null);
});
test('rejects stale sample despite fresh record, future date, and wrong cycle',()=>{
    for(const edit of [
        x=>{x.aggregation.to=stamp(start);x.aggregation.$updatedAt=stamp(start+8200);},
        x=>x.aggregation.to=stamp(start+9999),x=>x.aggregation.$updatedAt=stamp(start+8299),
        x=>x.aggregation.from=stamp(start - 1),x=>x.aggregation.to='2027-02-30T00:00:00Z',
        x=>x.aggregation.to=stamp(start-1),
    ]) {const x=source();edit(x);assert.equal(normalize(x,{...context,nowS:start+8250}),null);}
    assert.equal(normalize(source(),{...context,nowS:start+8100}),null);
    assert.equal(normalize(source(),{...context,nowS:end}),null);
});
test('requires canonical explicit numbers, unique counters, and consistent subtotals',()=>{
    for(const edit of [
        x=>x.aggregation.resources.splice(3,1),
        x=>x.aggregation.resources.push({resourceId:'GBHours',value:0}),
        x=>x.aggregation.resources[1].value=NaN,
        x=>x.aggregation.resources[2].value='0',
        x=>x.aggregation.resources[3].value=-1,
        x=>x.aggregation.resources[4].value=21,
        x=>x.aggregation.resources[5].value=60001,
        x=>x.aggregation.resources[6].value=125001,
        x=>x.aggregation.usageExecutions=0,
        x=>x.aggregation.resources=Array(257).fill(x.aggregation.resources[0]),
    ]) {const x=source();edit(x);assert.equal(normalize(x,context),null);}
});
test('runs out of requests without restoring negative or excess headroom',()=>{
    const x=source();
    x.aggregation.resources[0].value=750001;
    x.aggregation.usageExecutions=750001;
    assert.equal(normalize(x,context).remainingExecutions,0);
});
