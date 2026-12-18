import assert from 'node:assert/strict';
import {mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {DatabaseSync} from 'node:sqlite';
import {test} from 'node:test';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

import {reserveCloudCapacity} from './cloud-resource-budget.mjs';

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
}
