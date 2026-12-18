import assert from 'node:assert/strict';
import {mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {DatabaseSync} from 'node:sqlite';
import {test} from 'node:test';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

import * as capacity from './cloud-resource-budget.mjs';
const {authorizeBoundCloudDispatch, reserveCloudCapacity} = capacity;

const BALANCE = 'cloud_resource_budget';
const schema = readFileSync(new URL('./migration-cloud-resource-budget.sql', import.meta.url), 'utf8');
const env = {enabled: true, now: 120};
const first = {jobId:'a'.repeat(64), poolId:'browser-team', nodeId:'browser-01', unit:'browser_seconds', units:6};
const second = {...first, jobId:'b'.repeat(64), nodeId:'browser-02'};
const wrap = (db, failAfterWrite = false) => ({
    prepare(sql) {
        return {bind(...params) {
            return {async run() {
                const args = Object.fromEntries(params.map((value, i) => ['?' + (i + 1), value]));
                const {changes} = db.prepare(sql).run(args);
                if (failAfterWrite) throw Error('lost response');
                return {success:true, meta:{changes}};
            }, async first() {
                const args = Object.fromEntries(params.map((value, i) => ['?' + (i + 1), value]));
                const row = db.prepare(sql).get(args);
                if (failAfterWrite) throw Error('lost response');
                return row ?? null;
            }};
        }};
    },
});

if (!isMainThread) {
    const db = new DatabaseSync(workerData.file);
    db.exec('PRAGMA busy_timeout=5000');
    parentPort.postMessage('ready');
    parentPort.once('message', async () => {
        parentPort.postMessage(await reserveCloudCapacity(wrap(db), workerData.request, env));
        db.close();
    });
} else {
    function database(t, file = ':memory:') {
        const db = new DatabaseSync(file);
        t.after(() => db.close());
        db.exec(schema);
        db.exec(`INSERT INTO ${BALANCE} VALUES ('browser-team','browser_seconds',100,200,150,1,10,0),
          ('alternate-team','browser_seconds',100,200,150,1,10,0)`);
        return db;
    }

    test('disabled, expired, future, unavailable, mismatched units and invalid policy fail closed', async t => {
        const db = database(t), d1 = wrap(db);
        assert.equal(await reserveCloudCapacity({prepare(){assert.fail('disabled touched database');}}, first), 'held');
        for (const [req, now] of [[first, 150], [first, 99], [first, 200],
            [{...first, poolId:'missing'}, 120], [{...first, unit:'requests'}, 120],
            [{...first, units:-1}, 120], [{...first, jobId:'bad'}, 120]]) {
            assert.equal(await reserveCloudCapacity(d1, req, {...env, now}), 'held');
        }
        db.exec(`UPDATE ${BALANCE} SET hard_stop_verified = 0`);
        assert.equal(await reserveCloudCapacity(d1, first, env), 'held');
        assert.equal(db.prepare('SELECT COUNT(*) n FROM cloud_resource_reservations').get().n, 0);
    });

    test('two independent execution connections cannot oversubscribe one shared provider pool', async t => {
        const dir = mkdtempSync(join(tmpdir(), 'office-budget-'));
        const file = join(dir, 'state.sqlite');
        const db = database(t, file);
        t.after(() => rmSync(dir, {force:true, recursive:true}));
        db.exec('PRAGMA busy_timeout=5000; PRAGMA journal_mode=WAL');
        const workers = [first, second].map(request => new Worker(new URL(import.meta.url), {workerData:{file,request}}));
        const receive = worker => new Promise((resolve, reject) => {
            worker.once('message', resolve);
            worker.once('error', reject);
        });
        assert.deepEqual(await Promise.all(workers.map(receive)), ['ready','ready']);
        const exited = Promise.all(workers.map(worker => new Promise(resolve => worker.once('exit', resolve))));
        const results = Promise.all(workers.map(receive));
        workers.forEach(worker => worker.postMessage('go'));
        assert.deepEqual((await results).sort(), ['held','reserved']);
        assert.deepEqual(await exited, [0, 0]);
        assert.equal(db.prepare('SELECT SUM(units) units FROM cloud_resource_reservations').get().units, 6);
    });

    test('lost acknowledgement blocks replay on both the original and alternate providers', async t => {
        const db = database(t);
        assert.equal(await reserveCloudCapacity(wrap(db, true), first, env), 'unknown');
        assert.equal(await reserveCloudCapacity(wrap(db), first, env), 'held');
        assert.equal(await reserveCloudCapacity(wrap(db), {...first,poolId:'alternate-team'}, env), 'held');
        assert.equal(await reserveCloudCapacity(wrap(db), {...second, units:4}, env), 'reserved');
        assert.equal(db.prepare('SELECT SUM(units) units FROM cloud_resource_reservations').get().units, 10);
        db.exec(`UPDATE ${BALANCE} SET window_start_s=200, window_end_s=300, proof_expires_s=250`);
        assert.equal(await reserveCloudCapacity(wrap(db), first, {...env,now:201}), 'held');
        assert.equal(await reserveCloudCapacity(wrap(db), {...first,jobId:'c'.repeat(64),units:10}, {...env,now:201}), 'reserved');
    });
    test('an exact dispatch grant is consumed once across parallel calls and fallback', async t => {
        const db = database(t), d1 = wrap(db);
        const request = {...first, bindingSha256:'1'.repeat(64), deadlineS:140};
        const options = {enabled:true, clock:()=>120};
        assert.equal(await authorizeBoundCloudDispatch(d1, request), 'held');
        assert.equal(await authorizeBoundCloudDispatch(d1, {...request,bindingSha256:'invalid'}, options), 'held');
        assert.deepEqual((await Promise.all(Array.from({length:8},
            () => authorizeBoundCloudDispatch(d1, request, options)))).sort(),
            ['dispatch_granted', ...Array(7).fill('held')]);
        assert.equal(await authorizeBoundCloudDispatch(d1,{...request,poolId:'alternate-team',
            nodeId:'browser-two',bindingSha256:'2'.repeat(64)},options),'held');
        assert.deepEqual({...db.prepare('SELECT dispatch_binding_sha256,dispatch_granted_at_s FROM cloud_resource_reservations').get()},
            {dispatch_binding_sha256:request.bindingSha256,dispatch_granted_at_s:120});
    });

    test('expiry, budget shrink and mismatched binding between acknowledged writes never grant', async t => {
        const cases = [
            ['proof expiry',150,160,() => {}],
            ['approval deadline',135,135,() => {}],
            ['proof clock ahead',121,140,db => db.exec("UPDATE cloud_resource_budget SET proof_observed_s=122")],
            ['clock reversal',119,140,() => {}],
            ['budget shrink',121,140,db => db.exec("UPDATE cloud_resource_budget SET limit_units=5")],
            ['mismatched binding',121,140,db => db.prepare("UPDATE cloud_resource_reservations SET dispatch_binding_sha256=?").run('2'.repeat(64))],
            ['reset window',201,250,db => db.exec("UPDATE cloud_resource_budget SET window_start_s=200, window_end_s=300,proof_expires_s=250")],
        ];
        for(const [label, at, deadlineS, intervene] of cases){
            const db=database(t), options={enabled:true,clock:()=>120};
            const request={...first,bindingSha256:'1'.repeat(64),deadlineS};
            let reads=0;
            const result=await authorizeBoundCloudDispatch(wrap(db),request,{...options,clock:()=>{
                if(++reads===1)return 120;
                intervene(db);return at;
            }});
            assert.equal(result,'held',label);
            assert.equal(db.prepare('SELECT dispatch_granted_at_s FROM cloud_resource_reservations').get().dispatch_granted_at_s,null,label);
            assert.equal(await authorizeBoundCloudDispatch(wrap(db),request,options),'held',label);
        }
        const db=database(t), request={...first,bindingSha256:'1'.repeat(64),deadlineS:180};
        const times=[120,121,150]; // Acknowledgement arrived at the proof deadline.
        assert.equal(await authorizeBoundCloudDispatch(wrap(db),request,{enabled:true,clock:()=>times.shift()}),'held');
        assert.equal(db.prepare('SELECT dispatch_granted_at_s FROM cloud_resource_reservations').get().dispatch_granted_at_s,121);
        assert.equal(await authorizeBoundCloudDispatch(wrap(db),request,{enabled:true,clock:()=>121}),'held');
    });

    test('losing either writer acknowledgement never grants or permits a retry', async t => {
        const request={...first,bindingSha256:'1'.repeat(64),deadlineS:140};
        const options={enabled:true,clock:()=>120};
        for(const loseAt of [1,2]){
            const db=database(t);let writes=0;
            const d1={prepare(sql){return wrap(db,++writes===loseAt).prepare(sql)}};
            assert.equal(await authorizeBoundCloudDispatch(d1,request,options),'unknown');
            assert.equal(writes,loseAt);
            assert.equal(await authorizeBoundCloudDispatch(wrap(db),request,options),'held');
            assert.equal(await authorizeBoundCloudDispatch(wrap(db),{...request,poolId:'alternate-team'},options),'held');
        }
    });

}
