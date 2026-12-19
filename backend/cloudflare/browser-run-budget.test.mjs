import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {DatabaseSync} from 'node:sqlite';
import {test} from 'node:test';
import {refreshBrowserRunBudget,recordBrowserRunCleanup,verifiedBrowserRunWindow} from './browser-run-budget.mjs';
import {reserveCloudCapacity,setCloudResourcePaused} from './cloud-resource-budget.mjs';

const account = 'a'.repeat(32), poolId = 'cloudflare-browser-' + account;
const day = 10 * 86400;
const proof = {accountId:account, plan:'workers_free', hardStopVerified:true,
    activeSessions:0, usedMillis:550001, observedAt:day+10};
const opts = {enabled:true, expectedAccount:account, now:day+11};

function localD1(t) {
    const sqlite = new DatabaseSync(':memory:');
    t.after(() => sqlite.close());
    sqlite.exec(readFileSync(new URL('./migration-cloud-resource-budget.sql',import.meta.url),'utf8'));
    return {prepare:sql=>({bind:(...params)=>({async run(){
        const bound=Object.fromEntries(params.map((v,i)=>['?'+(i+1),v]));
        return {success:true,meta:sqlite.prepare(sql).run(bound)};
    }})})};
}

test('same-day fresh verified Free account only; round usage up and cap at midnight', () => {
    assert.deepEqual(verifiedBrowserRunWindow(proof, account, opts.now), {
        poolId, windowStart:day, windowEnd:day+86400, proofExpires:day+70,
        proofObserved:day+10, limit:49,
    });
    for (const fields of [{plan:'workers_paid'}, {accountId:'b'.repeat(32)},
        {hardStopVerified:false}, {activeSessions:1}, {activeSessions:undefined},
        {usedMillis:undefined}, {usedMillis:-1}, {observedAt:day+12},
        {observedAt:day-1}, {observedAt:day-60}]) {
        assert.equal(verifiedBrowserRunWindow({...proof,...fields}, account, opts.now), null);
    }
    const close = day+86400;
    assert.equal(verifiedBrowserRunWindow({...proof,observedAt:close-5}, account, close-4).proofExpires, close);
    assert.equal(verifiedBrowserRunWindow({...proof,observedAt:close-1}, account, close), null);
    assert.equal(verifiedBrowserRunWindow(proof, account, proof.observedAt+60), null);
    assert.equal(verifiedBrowserRunWindow({...proof,usedMillis:600001}, account, opts.now).limit, 0);
});

test('a fresh proof cannot refill reserved capacity or move the account window backward', async t => {
    const db = localD1(t);
    const req={jobId:'b'.repeat(64),poolId,nodeId:'browser-one',unit:'browser_seconds',units:29};
    assert.deepEqual(await refreshBrowserRunBudget(db,proof,opts), {status:'refreshed',poolId});
    assert.equal(await reserveCloudCapacity(db,req,opts),'held');
    assert.equal(await setCloudResourcePaused(db,{poolId,paused:false,expectedEpoch:0},opts),'resumed');
    assert.equal(await reserveCloudCapacity(db,req,opts),'reserved');
    const next={...req,jobId:'c'.repeat(64),units:20};
    const receipt={accountId:account,jobId:req.jobId,nodeId:req.nodeId,
        status:'confirmed_closed',receiptSha256:'a'.repeat(64)};
    assert.equal(await reserveCloudCapacity(db,next,opts),'held');
    assert.equal(await recordBrowserRunCleanup(db,{...receipt,status:'unknown'},opts),'held');
    assert.equal(await recordBrowserRunCleanup(db,{...receipt,nodeId:'browser-two'},opts),'held');
    assert.equal(await reserveCloudCapacity(db,next,opts),'held');
    assert.equal(await recordBrowserRunCleanup(db,receipt,opts),'recorded');
    assert.equal(await recordBrowserRunCleanup(db,receipt,opts),'held');
    const refresh={...proof,observedAt:day+20,usedMillis:500000};
    const now={...opts,now:day+21};
    assert.equal((await refreshBrowserRunBudget(db,refresh,now)).status,'refreshed');
    assert.equal(await reserveCloudCapacity(db,{...req,jobId:'c'.repeat(64),units:21},now),'held');
    assert.equal((await refreshBrowserRunBudget(db,proof,now)).status,'held');
    assert.equal(await reserveCloudCapacity(db,next,now),'held');
    assert.equal(await reserveCloudCapacity(db,next,{...opts,now:day+31}),'held');
    assert.equal(await reserveCloudCapacity(db,next,{...opts,now:day+32}),'reserved');
    const tomorrow=day+86400;
    assert.equal((await refreshBrowserRunBudget(db,{...proof,observedAt:tomorrow,usedMillis:0},
        {...opts,now:tomorrow})).status,'refreshed');
    assert.equal((await refreshBrowserRunBudget(db,proof,opts)).status,'held');
    const tomorrowOpts={...opts,now:tomorrow};
    const newJob={...req,jobId:'d'.repeat(64),units:600};
    assert.equal(await reserveCloudCapacity(db,newJob,tomorrowOpts),'held'); // Occupancy survives midnight.
    assert.equal(await recordBrowserRunCleanup(db,{...receipt,jobId:next.jobId},tomorrowOpts),'held');
    assert.equal(await reserveCloudCapacity(db,newJob,tomorrowOpts),'held'); // Receipt replay cannot clear it.
    assert.equal(await recordBrowserRunCleanup(db,{...receipt,jobId:next.jobId,
        receiptSha256:'b'.repeat(64)},tomorrowOpts),'recorded');
    assert.equal(await reserveCloudCapacity(db,newJob,tomorrowOpts),'held');
    assert.equal(await reserveCloudCapacity(db,newJob,{...tomorrowOpts,now:tomorrow+20}),'held');
    assert.equal(await reserveCloudCapacity(db,newJob,{...tomorrowOpts,now:tomorrow+21}),'reserved');
    const lateProof={...proof,observedAt:tomorrow-2,usedMillis:0};
    const other='9'.repeat(32);
    const late={...opts,expectedAccount:other,now:tomorrow-2};
    const installed=await refreshBrowserRunBudget(db,{...lateProof,accountId:other},late);
    assert.equal(installed.status,'refreshed');
    assert.equal(await setCloudResourcePaused(db,{poolId:installed.poolId,paused:false,expectedEpoch:0},late),'resumed');
    const crossing={...req,poolId:installed.poolId,jobId:'e'.repeat(64),units:2};
    // Two floored seconds remaining can be less than two real seconds.
    assert.equal(await reserveCloudCapacity(db,crossing,late),'held');
    assert.equal(await reserveCloudCapacity(db,{...crossing,units:1},
        {...late,now:tomorrow-1}),'held');
    assert.equal(await reserveCloudCapacity(db,{...crossing,units:1},late),'reserved');
});

test('reserve rejects proof observed later than the admission clock', async t => {
    const db = localD1(t);
    assert.equal((await refreshBrowserRunBudget(db,proof,opts)).status,'refreshed');
    const req={jobId:'a'.repeat(64),poolId,nodeId:'browser-one',unit:'browser_seconds',units:1};
    assert.equal(await setCloudResourcePaused(db,{poolId,paused:false,expectedEpoch:0},opts),'resumed');
    assert.equal(await reserveCloudCapacity(db,req,{...opts,now:day+9}),'held');
    assert.equal(await reserveCloudCapacity(db,req,{...opts,now:day+10}),'reserved');
});

test('refresh and UTC rollover cannot undo a pause', async t => {
    const db=localD1(t), cmd={poolId,paused:false,expectedEpoch:0};
    assert.equal((await refreshBrowserRunBudget(db,proof,opts)).status,'refreshed');
    assert.equal(await setCloudResourcePaused(db,cmd,opts),'resumed');
    assert.equal(await setCloudResourcePaused(db,{...cmd,paused:true,expectedEpoch:1},opts),'paused');
    const midnight=day+86400, clock={...opts,now:midnight};
    assert.equal((await refreshBrowserRunBudget(db,{...proof,observedAt:midnight,usedMillis:0},clock)).status,'refreshed');
    const req={jobId:'7'.repeat(64),poolId,nodeId:'browser-one',unit:'browser_seconds',units:1};
    assert.equal(await reserveCloudCapacity(db,req,clock),'held');
    assert.equal(await setCloudResourcePaused(db,{...cmd,expectedEpoch:1},clock),'held');
    assert.equal(await setCloudResourcePaused(db,{...cmd,expectedEpoch:2},clock),'resumed');
    assert.equal(await reserveCloudCapacity(db,req,clock),'reserved');
});

test('disabled and unverified are held with no write; dropped write acknowledgement is unknown', async () => {
    const db={prepare(){assert.fail('unexpected write');}};
    assert.deepEqual(await refreshBrowserRunBudget(db,proof,{...opts,enabled:false}),{status:'held'});
    assert.deepEqual(await refreshBrowserRunBudget(db,{...proof,hardStopVerified:false},opts),{status:'held'});
    const failing={prepare:()=>({bind:()=>({run(){throw new Error('lost ack');}})})};
    assert.deepEqual(await refreshBrowserRunBudget(failing,proof,opts),{status:'unknown'});
});
