import assert from 'node:assert/strict';
import {mkdtempSync, readFileSync, rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {DatabaseSync} from 'node:sqlite';
import {test} from 'node:test';
import {randomUUID} from 'node:crypto';
import {isMainThread, parentPort, Worker, workerData} from 'node:worker_threads';

import * as capacity from './cloud-resource-budget.mjs';
import {sha256} from './workflow-background-model.mjs';
const {authorizeBoundCloudDispatch, authorizePlannedAppwrite, reserveCloudCapacity, setCloudResourcePaused, refreshAppwriteBudget} = capacity;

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
        db.exec(`INSERT INTO ${BALANCE} (pool_id,unit,window_start_s,window_end_s,proof_expires_s,hard_stop_verified,limit_units,proof_observed_s,admission_paused) VALUES ('browser-team','browser_seconds',100,200,150,1,10,0,0),
          ('alternate-team','browser_seconds',100,200,150,1,10,0,0)`);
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

    test('staged migration preserves a populated office and can be reapplied', t => {
        const db=new DatabaseSync(':memory:');
        t.after(()=>db.close());
        db.exec('PRAGMA foreign_keys=ON');
        for(const file of ['schema','migration-ai-workflows','migration-workflow-runtime','migration-workflow-background']){
            db.exec(readFileSync(new URL('./'+file+'.sql',import.meta.url),'utf8'));
        }
        const owner=randomUUID(),project=randomUUID(),workflow=randomUUID(),request=randomUUID();
        db.prepare("INSERT INTO users(id,email,password_hash) VALUES(?,'fixture@example.invalid','fixture')").run(owner);
        db.prepare('INSERT INTO projects(id,owner_id,payload) VALUES(?,?,?)')
            .run(project,owner,'{"draft":"Bản gốc 🧪"}');
        db.prepare("INSERT INTO ai_workflows VALUES(?,?,'Saved office','{}',90)").run(owner,workflow);
        db.prepare(`INSERT INTO ai_workflow_runtime_jobs(owner_id,workflow_id,project_id,project_revision,project_sha256,updated_at)
                     VALUES(?,?,?,1,?,100)`).run(owner,workflow,project,'b'.repeat(64));
        db.prepare(`INSERT INTO ai_workflow_runtime_nodes(owner_id,workflow_id,task_id,request_id,role,kind,tool,
                     deps_json,input_json,state,result_json,updated_at,attempts)
                     VALUES(?,?,'stat',?,'leo','tool','statistics','[]','{}','completed',?,100,1)`)
            .run(owner,workflow,request,'{"scientific":{"mean":3.25}}');
        const snapshot=()=>JSON.stringify(['users','projects','ai_workflows','ai_workflow_runtime_jobs',
            'ai_workflow_runtime_nodes','ai_workflow_background_grants'].map(table=>db.prepare('SELECT * FROM '+table).all()));
        const before=snapshot();
        db.exec(schema);db.exec(schema);
        assert.equal(snapshot(),before);
        assert.equal(db.prepare('SELECT COUNT(*) AS n FROM cloud_resource_budget').get().n,0);
        assert.equal(db.prepare('SELECT COUNT(*) AS n FROM cloud_resource_reservations').get().n,0);
        assert.deepEqual(db.prepare('PRAGMA foreign_key_check').all(),[]);
    });

    test('fresh pools are paused and resume needs exact generation and trusted proof', async t => {
        const db=database(t), d1=wrap(db), poolId='new-pool';
        db.exec("INSERT INTO cloud_resource_budget (pool_id,unit,window_start_s,window_end_s,proof_expires_s,hard_stop_verified,limit_units,proof_observed_s) VALUES ('new-pool','browser_seconds',100,200,150,1,10,110)");
        const req={...first,poolId};
        assert.equal(await reserveCloudCapacity(d1,req,env),'held');
        const cmd={poolId,paused:false,expectedEpoch:0};
        assert.equal(await setCloudResourcePaused(d1,cmd),'held');
        assert.equal(await setCloudResourcePaused(d1,{...cmd,expectedEpoch:1},env),'held');
        assert.equal(await setCloudResourcePaused(d1,cmd,{...env,now:109}),'held');
        assert.equal(await setCloudResourcePaused(d1,cmd,{...env,now:150}),'held');
        assert.equal(await setCloudResourcePaused(d1,cmd,env),'resumed');
        assert.equal(await setCloudResourcePaused(d1,{...cmd,paused:true},env),'held');
        assert.equal(await reserveCloudCapacity(d1,req,env),'reserved');
        assert.equal(await setCloudResourcePaused(wrap(db,true),{...cmd,paused:true,expectedEpoch:1},env),'unknown');
        assert.equal(await reserveCloudCapacity(d1,{...second,poolId},env),'held');
        assert.equal(await setCloudResourcePaused(d1,{...cmd,paused:true,expectedEpoch:1},env),'held');
        assert.equal(await reserveCloudCapacity(d1,second,env),'reserved'); // Other pool untouched.
        assert.deepEqual({...db.prepare("SELECT admission_paused,admission_epoch FROM cloud_resource_budget WHERE pool_id='new-pool'").get()},
            {admission_paused:1,admission_epoch:2});
    });

    test('Appwrite ceilings require independent bounds, never refill in-cycle and re-pause on rollover', async t => {
        const db=database(t), d1=wrap(db), poolId='appwrite-org-fixture';
        const current=()=>({...db.prepare(`SELECT window_start_s,limit_units,compute_limit_mb_s,admission_paused,
            admission_epoch FROM cloud_resource_budget WHERE pool_id=?`).get(poolId)});
        const utc=s=>new Date(s*1000).toISOString();
        const record=(start,end,at,upper,mb)=>({
            source:{organizationId:'fixture',plan:{$id:'tier-0',price:0,requiresPaymentMethod:false,
                usagePerProject:false,executions:750000,GBHours:100},aggregation:{$id:'record',plan:'tier-0',
                from:utc(start),to:utc(at),$updatedAt:utc(at),usageExecutions:10,
                resources:Object.entries({executions:10,GBHours:1,executionsMBSeconds:1000,buildsMBSeconds:2000,
                    functionsExecutions:10,functionsExecutionsMBSeconds:1000,functionsBuildsMBSeconds:2000,
                    videosEncodeMBSeconds:0,sandboxesMBSeconds:0}).map(([resourceId,value])=>({resourceId,value}))}},
            options:{enabled:true,context:{expectedOrganizationId:'fixture',expectedAggregationId:'record',
                windowStartS:start,windowEndS:end,nowS:at+1},
                policy:{organizationId:'fixture',maxExecutions:4,maxComputeMbSeconds:100000},
                bound:{organizationId:'fixture',aggregationId:'record',windowStartS:start,windowEndS:end,
                    observedThroughS:at,validUntilS:at+2,hardStopVerified:true,meterUnitsVerified:true,
                    executionsUpper:upper,computeUpperMbSeconds:mb}}
        });
        const write=({source,options},adapter=d1)=>refreshAppwriteBudget(adapter,source,options);
        const first=record(100,200,119,749998,359930000);
        for(const bad of [{hardStopVerified:false},{meterUnitsVerified:false},{computeUpperMbSeconds:3599999},
            {executionsUpper:9},{aggregationId:'other'},{observedThroughS:118},{validUntilS:120}]){
            const options={...first.options,bound:{...first.options.bound,...bad}};
            assert.equal(await write({...first,options},{prepare(){assert.fail('unproved bound touches D1');}}),'held');
        }
        assert.equal(await write(first),'refreshed');
        assert.deepEqual(current(),{window_start_s:100,limit_units:2,compute_limit_mb_s:70000,admission_paused:1,admission_epoch:0});
        assert.equal(await setCloudResourcePaused(d1,{poolId,paused:false,expectedEpoch:0},env),'resumed');
        assert.equal(await write(record(100,200,121,749999,359969280)),'refreshed');
        assert.equal(await write(record(100,200,122,10,3600000)),'refreshed');
        assert.deepEqual(current(),{window_start_s:100,limit_units:1,compute_limit_mb_s:30720,admission_paused:0,admission_epoch:1});
        assert.equal(await write(record(101,201,123,10,3600000)),'held'); // Overlapping cycle.
        assert.equal(await write(first),'held'); // A stale receipt cannot overwrite a newer one.
        const next=record(200,300,219,10,3600000);
        assert.equal(await write(next,wrap(db,true)),'unknown');
        assert.deepEqual(current(),{window_start_s:200,limit_units:4,compute_limit_mb_s:100000,admission_paused:1,admission_epoch:2});
        assert.equal(await write(next),'held'); // Readback/replay cannot convert a lost ack into success.
        assert.equal(await setCloudResourcePaused(d1,{poolId,paused:false,expectedEpoch:1},{...env,now:220}),'held');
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
    function claimed(db, deadlineS=140) {
        const ownerId=randomUUID(), project=randomUUID(), workflowId=randomUUID(), requestId=randomUUID();
        const claim={ownerId,workflowId,taskId:'stat',requestId,version:3,lease:'3'.repeat(64),inputSha256:'4'.repeat(64)};
        db.exec(`INSERT INTO cloud_resource_budget (pool_id,unit,window_start_s,window_end_s,proof_expires_s,hard_stop_verified,limit_units,proof_observed_s,admission_paused) VALUES ('stat-pool','requests',100,200,150,1,10,0,0),
          ('alternate-stat','requests',100,200,150,1,10,0,0)`);
        for (const file of ['schema','migration-ai-workflows','migration-workflow-runtime','migration-workflow-background'])
            db.exec(readFileSync(new URL('./'+file+'.sql', import.meta.url),'utf8'));
        db.prepare("INSERT INTO users(id,email,password_hash) VALUES(?,'fixture@example.invalid','fixture')").run(ownerId);
        db.prepare("INSERT INTO projects(id,owner_id,payload) VALUES(?,?,'{}')").run(project,ownerId);
        db.prepare("INSERT INTO ai_workflows VALUES(?,?,'Statistics','{}',90)").run(ownerId,workflowId);
        db.prepare(`INSERT INTO ai_workflow_runtime_jobs(owner_id,workflow_id,project_id,project_revision,project_sha256,updated_at)
          VALUES(?,?,?,1,?,100)`).run(ownerId,workflowId,project,claim.inputSha256);
        db.prepare(`INSERT INTO ai_workflow_runtime_nodes(owner_id,workflow_id,task_id,request_id,role,kind,tool,
          deps_json,input_json,state,version,lease,expires_at,prepared_sha256,updated_at,events_json,attempts)
          VALUES(?,?,'stat',?,'leo','tool','statistics','[]','{}','computing',3,?,300,?,110,
              '[{"dispatch":"background","claim_version":3}]',1)`).run(ownerId,workflowId,requestId,claim.lease,claim.inputSha256);
        db.prepare("INSERT INTO ai_workflow_background_grants VALUES(?,?,'stat',2,1,?,100,300)")
            .run(ownerId,workflowId,claim.inputSha256);
        return {poolId:'stat-pool',nodeId:'statistics-fixture',unit:'requests',units:6,claim,
            bindingSha256:'1'.repeat(64),deadlineS};
    }

    test('only the claimed owner, workflow, node, prepared input and lease may reserve', async t => {
        const db=database(t), request=claimed(db), options={enabled:true,clock:()=>120};
        for(const altered of [{ownerId:randomUUID()}, {workflowId:randomUUID()}, {taskId:'another'},
            {requestId:randomUUID()}, {version:4}, {lease:'9'.repeat(64)}, {inputSha256:'9'.repeat(64)}]){
            assert.equal(await authorizeBoundCloudDispatch(wrap(db),{...request,claim:{...request.claim,...altered}},options),'held');
        }
        assert.equal(await authorizeBoundCloudDispatch(wrap(db),{...request,deadlineS:301},options),'held');
        assert.equal(db.prepare('SELECT COUNT(*) n FROM cloud_resource_reservations').get().n,0);
    });

    test('an exact dispatch grant is consumed once across parallel calls and fallback', async t => {
        const db = database(t), d1 = wrap(db);
        const request = claimed(db);
        const options = {enabled:true, clock:()=>120};
        assert.equal(await authorizeBoundCloudDispatch(d1, request), 'held');
        assert.equal(await authorizeBoundCloudDispatch(d1, {...request,bindingSha256:'invalid'}, options), 'held');
        assert.deepEqual((await Promise.all(Array.from({length:8},
            () => authorizeBoundCloudDispatch(d1, request, options)))).sort(),
            ['dispatch_granted', ...Array(7).fill('held')]);
        assert.equal(await authorizeBoundCloudDispatch(d1,{...request,poolId:'alternate-stat',
            nodeId:'statistics-two',bindingSha256:'2'.repeat(64)},options),'held');
        const row=db.prepare('SELECT dispatch_binding_sha256,dispatch_granted_at_s FROM cloud_resource_reservations').get();
        assert.match(row.dispatch_binding_sha256,/^[a-f0-9]{64}$/);
        assert.notEqual(row.dispatch_binding_sha256,request.bindingSha256);
        assert.equal(row.dispatch_granted_at_s,120);
    });

    test('expiry, budget shrink and mismatched binding between acknowledged writes never grant', async t => {
        const cases = [
            ['proof expiry',150,160,() => {}],
            ['approval deadline',135,135,() => {}],
            ['proof clock ahead',121,140,db => db.exec("UPDATE cloud_resource_budget SET proof_observed_s=122")],
            ['clock reversal',119,140,() => {}],
            ['budget shrink',121,140,db => db.exec("UPDATE cloud_resource_budget SET limit_units=5")],
            ['mismatched binding',121,140,db => db.prepare("UPDATE cloud_resource_reservations SET dispatch_binding_sha256=?").run('2'.repeat(64))],
            ['paused',121,140,db => db.exec("UPDATE ai_workflow_runtime_jobs SET control='paused'")],
            ['cancelled',121,140,db => db.exec("UPDATE ai_workflow_runtime_jobs SET control='cancelled'")],
            ['stale job receipt',121,140,db => db.exec("UPDATE ai_workflow_runtime_jobs SET version=2")],
            ['different project revision',121,140,db => db.exec("UPDATE projects SET revision=2")],
            ['stale prepared input',121,140,db => db.exec("UPDATE ai_workflow_runtime_nodes SET prepared_sha256=lease")],
            ['shortened claim',121,140,db => db.exec("UPDATE ai_workflow_runtime_nodes SET expires_at=130")],
            ['lost approval',121,140,db => db.exec("DELETE FROM ai_workflow_background_grants")],
            ['foreground claim',121,140,db => db.exec("UPDATE ai_workflow_runtime_nodes SET events_json='[]'")],
            ['reset window',201,250,db => db.exec("UPDATE cloud_resource_budget SET window_start_s=200, window_end_s=300,proof_expires_s=250")],
        ];
        for(const [label, at, deadlineS, intervene] of cases){
            const db=database(t), options={enabled:true,clock:()=>120};
            const request=claimed(db,deadlineS);
            let reads=0;
            const result=await authorizeBoundCloudDispatch(wrap(db),request,{...options,clock:()=>{
                if(++reads===1)return 120;
                intervene(db);return at;
            }});
            assert.equal(result,'held',label);
            assert.equal(db.prepare('SELECT dispatch_granted_at_s FROM cloud_resource_reservations').get().dispatch_granted_at_s,null,label);
            assert.equal(await authorizeBoundCloudDispatch(wrap(db),request,options),'held',label);
        }
        const db=database(t), request=claimed(db,180);
        const times=[120,121,150]; // Acknowledgement arrived at the proof deadline.
        assert.equal(await authorizeBoundCloudDispatch(wrap(db),request,{enabled:true,clock:()=>times.shift()}),'held');
        assert.equal(db.prepare('SELECT dispatch_granted_at_s FROM cloud_resource_reservations').get().dispatch_granted_at_s,121);
        assert.equal(await authorizeBoundCloudDispatch(wrap(db),request,{enabled:true,clock:()=>121}),'held');
    });

    test('pause blocks a committed reservation even after an immediate verified resume', async t => {
        for(const resumed of [false,true]){
            const db=database(t), d1=wrap(db), request=claimed(db);
            let write=0;
            const between={prepare(sql){const p=d1.prepare(sql);if(++write!==1)return p;
                return {bind(...params){return {async run(){
                    const receipt=await p.bind(...params).run();
                    const control={poolId:request.poolId,paused:true,expectedEpoch:0};
                    assert.equal(await setCloudResourcePaused(d1,control,env),'paused');
                    if(resumed)assert.equal(await setCloudResourcePaused(d1,{...control,paused:false,expectedEpoch:1},env),'resumed');
                    return receipt;
                }}}};
            }};
            assert.equal(await authorizeBoundCloudDispatch(between,request,{enabled:true,clock:()=>120}),'held');
            assert.deepEqual({...db.prepare('SELECT admission_epoch,dispatch_granted_at_s,units FROM cloud_resource_reservations').get()},
                {admission_epoch:0,dispatch_granted_at_s:null,units:6});
            assert.equal(await authorizeBoundCloudDispatch(d1,request,{enabled:true,clock:()=>120}),'held');
            assert.equal(await authorizeBoundCloudDispatch(d1,{...request,poolId:'alternate-stat'},{enabled:true,clock:()=>120}),'held');
        }
    });

    function appwriteBudget(db, compute=null, expires=149, end=200, executions=3) {
        db.prepare(`INSERT INTO cloud_resource_budget (pool_id,unit,window_start_s,window_end_s,
            proof_expires_s,hard_stop_verified,limit_units,proof_observed_s,compute_limit_mb_s,admission_paused)
            VALUES('appwrite-org-fixture','requests',100,?,?,1,?,110,?,0)`).run(end,expires,executions,compute);
    }

    async function approvedAppwrite(db, request, clock=()=>120) {
        const approved={nodeId:'appwrite-01',poolId:'appwrite-org-fixture',accountScope:'fixture',
            functionId:'fixture-function',deploymentId:'fixture-deployment',unit:'requests',units:1,maxDurationS:15};
        const {nodeId,poolId,accountScope,functionId,deploymentId}=approved;
        const {ownerId,workflowId,taskId,requestId}=request.claim;
        // Exact serialized owner traffic is represented locally, never sent.
        const approvedPreview=JSON.stringify([ownerId,{schema:'office.harness.v1',kind:'tool',tool:'statistics',
            workflow_id:workflowId,task_id:taskId,request_id:requestId,
            execution_route:{schema:'office.appwrite-route.v1',node_id:nodeId,pool_id:poolId,account_scope:accountScope,
                function_id:functionId,deployment_id:deploymentId,wire_sha256:request.bindingSha256,
                deadline_s:request.deadlineS,max_duration_s:approved.maxDurationS,unit:'requests',units:1}}]);
        const hash=await sha256(approvedPreview);
        const bound={...request,nodeId,poolId,claim:{...request.claim,inputSha256:hash}};
        db.prepare('UPDATE ai_workflow_runtime_nodes SET prepared_sha256=? WHERE owner_id=? AND workflow_id=? AND task_id=?')
            .run(hash,ownerId,workflowId,taskId);
        db.prepare('UPDATE ai_workflow_background_grants SET input_sha256=? WHERE owner_id=? AND workflow_id=? AND task_id=?')
            .run(hash,ownerId,workflowId,taskId);
        const planning={pins:{[nodeId]:{accountScope,poolId,functionId,deploymentId}},
            states:{[nodeId]:{accountScope,deploymentId,enabled:true,healthy:true,busy:false,observedAt:119000,validUntil:149000}},
            quotas:{[poolId]:{accountScope,provider:'appwrite',unit:'requests',paused:false,freeEntitled:true,hardStopVerified:true,
                observedAt:119000,validUntil:149000,resetAt:200000,remaining:3,computeRemainingMbSeconds:30720}}};
        return {request:bound,options:{enabled:true,clock,approved,approvedPreview,planning}};
    }

    test('Appwrite runs require both meters and cannot use the unscoped capacity helper', async t => {
        for(const [compute, executions, end] of [[null,3,200],[30719,3,200],[30720,0,200],[30720,3,150]]){
            const db=database(t), request={...claimed(db),poolId:'appwrite-org-fixture',units:1};
            appwriteBudget(db,compute,149,end,executions);
            const ready=await approvedAppwrite(db,request);
            assert.equal(await authorizePlannedAppwrite(wrap(db),ready.request,ready.options),'held');
            assert.equal(db.prepare('SELECT COUNT(*) n FROM cloud_resource_reservations').get().n,0);
        }
        const db=database(t), request={...claimed(db),poolId:'appwrite-org-fixture',units:1};
        appwriteBudget(db,30720);
        const ready=await approvedAppwrite(db,request);
        assert.equal(await reserveCloudCapacity(wrap(db),{...request,jobId:'e'.repeat(64)},env),'held');
        assert.equal(await authorizeBoundCloudDispatch({prepare(){assert.fail('generic Appwrite touched D1');}},ready.request,ready.options),'held');
        assert.equal(await authorizePlannedAppwrite(wrap(db),{...ready.request,units:2},ready.options),'held');
        assert.equal(await authorizePlannedAppwrite(wrap(db),ready.request,ready.options),'dispatch_granted');
        assert.deepEqual({...db.prepare('SELECT units,compute_mb_s FROM cloud_resource_reservations').get()},
            {units:1,compute_mb_s:30720});
        assert.equal(await authorizePlannedAppwrite(wrap(db),ready.request,ready.options),'held');
    });

    test('Appwrite compute is checked again at grant, with a cutoff for remaining runtime', async t => {
        for(const [label, change, times, end, expiry] of [
            ['lowered compute', "UPDATE cloud_resource_budget SET compute_limit_mb_s=30719 WHERE pool_id='appwrite-org-fixture'", [120,120,121],200,149],
            ['late ack at period margin', null, [120,120,121,130],160,149],
        ]){
            const db=database(t), request={...claimed(db),poolId:'appwrite-org-fixture',units:1};
            appwriteBudget(db,30720,expiry,end);
            let count=0;
            const d1={prepare(sql){if(++count===2&&change)db.exec(change);return wrap(db).prepare(sql)}};
            const ready=await approvedAppwrite(db,request,()=>times.shift());
            assert.equal(await authorizePlannedAppwrite(d1,ready.request,ready.options),'held',label);
            assert.equal(db.prepare('SELECT compute_mb_s FROM cloud_resource_reservations').get().compute_mb_s,30720);
            assert.equal(await authorizePlannedAppwrite(wrap(db),ready.request,{...ready.options,clock:()=>121}),'held');
        }
    });

    test('losing either writer acknowledgement never grants or permits a retry', async t => {
        const options={enabled:true,clock:()=>120};
        for(const loseAt of [1,2]){
            const db=database(t),request=claimed(db);let writes=0;
            const d1={prepare(sql){return wrap(db,++writes===loseAt).prepare(sql)}};
            assert.equal(await authorizeBoundCloudDispatch(d1,request,options),'unknown');
            assert.equal(writes,loseAt);
            assert.equal(await authorizeBoundCloudDispatch(wrap(db),request,options),'held');
            assert.equal(await authorizeBoundCloudDispatch(wrap(db),{...request,poolId:'alternate-stat'},options),'held');
        }
    });

}
