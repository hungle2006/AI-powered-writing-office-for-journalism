"""Build an isolated Cloudflare-connector probe from the actual Worker modules.

Prints JavaScript, never credentials. Execute only against a NEW disposable D1;
delete it after capturing the report. No deployed Worker or OAuth settings change.
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CF = ROOT / "backend/cloudflare"
NAME = "ai-writing-office-v1-acceptance-20261204"
PROTECTED = "95d596c3-af80-4a96-a446-047a7f846a93"


def build(database_id):
    import uuid
    if str(uuid.UUID(database_id)) != database_id or database_id == PROTECTED:
        raise ValueError("Only a new disposable database UUID is permitted")
    quota = (CF / "ai-quota.mjs").read_text(encoding="utf-8").replace("export async function", "async function")
    devices = (CF / "devices.mjs").read_text(encoding="utf-8").replace("export async function", "async function")
    worker = (CF / "worker.mjs").read_text(encoding="utf-8")
    worker = "\n".join(line for line in worker.splitlines() if not line.startswith("import "))
    worker = worker.split("export default {", 1)[0].replace("export function", "function")
    schemas = [(CF / n).read_text(encoding="utf-8") for n in ("schema.sql", "migration-ai-ledger.sql", "migration-devices.sql")]
    return "async () => {\n" + f"const databaseId={json.dumps(database_id)}, expectedName={json.dumps(NAME)};\n" + """
const path=`/accounts/${accountId}/d1/database/${databaseId}`;
const metadata=await cloudflare.request({method:'GET',path});
if(metadata.result.name!==expectedName)throw Error('Database identity guard failed');
async function query(sql,params=[]){const r=await cloudflare.request({method:'POST',path:path+'/query',body:{sql,params}});if(!r.success||r.result.some(x=>!x.success))throw Error('D1 query failed');return r.result;}
const before=await query("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE '_cf_%'");
if(before[0].results.length)throw Error('Requires an empty disposable database');
const checks=[];
function check(ok,name){if(!ok)throw Error(name);checks.push(name);}
async function rejects(fn,status,name){try{await fn()}catch(e){check(e.status===status,name);return}throw Error('Expected rejection: '+name);}
const db={prepare(sql){return {sql,args:[],bind(...args){this.args=args;return this},async first(){return (await query(this.sql,this.args))[0].results[0]||null},async all(){return (await query(this.sql,this.args))[0]},async run(){return (await query(this.sql,this.args))[0]}}},async batch(statements){const r=await cloudflare.request({method:'POST',path:path+'/query',body:{batch:statements.map(s=>({sql:s.sql,params:s.args}))}});if(!r.success)throw Error('D1 batch failed');return r.result;}};
""" + f"const aiQuota=(()=>{{{quota};return aiQuota;}})();\nconst deviceAction=(()=>{{{devices};return deviceAction;}})();\nconst dispatch=(()=>{{{worker};return dispatch;}})();\nconst schemas={json.dumps(schemas)};\n" + """
await query(schemas[0]);
const a='11111111-1111-4111-8111-111111111111',b='22222222-2222-4222-8222-222222222222',pid='33333333-3333-4333-8333-333333333333';
const ta='a'.repeat(64),tb='b'.repeat(64),expired='e'.repeat(64),now=Math.floor(Date.now()/1000);
await query('INSERT INTO users(id,email,password_hash) VALUES(?,?,?),(?,?,?)',[a,'acceptance-a@example.invalid','test',b,'acceptance-b@example.invalid','test']);
await query('INSERT INTO projects(id,owner_id,payload) VALUES(?,?,?)',[pid,a,JSON.stringify({topic:'Synthetic pre-migration project',status:'draft'})]);
const old=JSON.stringify((await query('SELECT * FROM projects'))[0].results);
for(let i=0;i<2;i++)for(const sql of schemas.slice(1))await query(sql);
check(JSON.stringify((await query('SELECT * FROM projects'))[0].results)===old,'migrations preserve existing project after reapplication');
check((await query('PRAGMA foreign_key_check'))[0].results.length===0,'foreign keys valid');
check(Object.values((await query('PRAGMA quick_check'))[0].results[0])[0]==='ok','D1 quick_check');
await query('INSERT INTO sessions(token_hash,user_id,expires) VALUES(?,?,?),(?,?,?),(?,?,?)',[ta,a,now+3600,tb,b,now+3600,expired,a,now-1]);
const call=(token,action,data={})=>dispatch({...data,action,token_hash:token},db);
check((await call(ta,'status')).user.id===a,'session resolves owner A');
check((await call(tb,'status')).user.id===b,'session resolves owner B');
await rejects(()=>call('', 'status'),401,'missing session rejected');
await rejects(()=>call(expired,'status'),401,'expired session rejected');
await rejects(()=>call(tb,'get',{id:pid,owner_id:a}),404,'forged owner cannot read project');
await rejects(()=>call(tb,'save',{id:pid,revision:1,project:{}}),404,'other owner cannot write project');
await call(ta,'save',{id:pid,revision:1,project:{topic:'Synthetic updated',status:'draft'}});
await rejects(()=>call(ta,'save',{id:pid,revision:1,project:{}}),409,'stale revision rejected');
const id=n=>String(n).padStart(8,'0')+'-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
const reservation=n=>({request_id:id(n),fingerprint:'c'.repeat(64),lease:'d'.repeat(64)});
const races=await Promise.all(Array.from({length:8},(_,i)=>call(ta,'ai_quota_reserve',reservation(i+1))));
check(races.filter(x=>x.granted).length===3,'concurrent D1 reservations respect owner cap');
const n=races.findIndex(x=>x.granted)+1;
check(!(await call(ta,'ai_quota_reserve',reservation(n))).granted,'duplicate reservation never reauthorizes inference');
check((await call(tb,'ai_quota_get',{request_id:id(n),owner_id:a})).status==='unknown','ledger isolated by authenticated owner');
await rejects(()=>call(ta,'ai_quota_finish',{...reservation(n),lease:'f'.repeat(64),status:'completed'}),409,'stale completion lease rejected');
await call(ta,'ai_quota_finish',{...reservation(n),status:'failed'});
check(!(await call(ta,'ai_quota_reserve',reservation(99))).granted,'failure never refunds quota');
const status=await call(ta,'ai_quota_status');check(status.own===6&&status.total===6&&status.ownCap===6&&status.totalCap===24,'durable quota status');
const did='44444444-4444-4444-8444-444444444444',code='1'.repeat(64),deviceToken='2'.repeat(64);
await call(ta,'device_begin',{id:did,label:'Synthetic acceptance desktop',code_hash:code});
check((await call(tb,'device_list')).devices.length===0,'device list owner isolation');
await rejects(()=>call(tb,'device_revoke',{id:did}),404,'cross-owner device revoke denied');
await dispatch({action:'device_redeem',code_hash:code,token_hash:deviceToken},db);
await rejects(()=>dispatch({action:'device_redeem',code_hash:code,token_hash:'3'.repeat(64)},db),401,'pairing code single use');
check((await dispatch({action:'device_heartbeat',device_token_hash:deviceToken,activity:'busy'},db)).device.activity==='busy','paired heartbeat');
await rejects(()=>dispatch({action:'get',id:pid,device_token_hash:deviceToken},db),401,'device token cannot access account data');
await call(ta,'device_revoke',{id:did});
await rejects(()=>dispatch({action:'device_heartbeat',device_token_hash:deviceToken,activity:'idle'},db),401,'revocation immediately rejects heartbeat');
await call(ta,'logout');await rejects(()=>call(ta,'status'),401,'logged-out session rejected');
// Validate global cap independently of session provisioning; identity checks above use dispatch.
await query('DELETE FROM ai_request_ledger');
const global=await Promise.all(Array.from({length:16},(_,i)=>aiQuota(db,id(100+i),{action:'ai_quota_reserve',...reservation(200+i)},now)));
check(global.filter(x=>x.granted).length===12,'concurrent D1 reservations respect global cap');
await query('DELETE FROM users WHERE id=?',[a]);
check((await query('SELECT id FROM projects WHERE id=?',[pid]))[0].results.length===0,'user delete cascades project');
check((await query('SELECT id FROM hybrid_devices WHERE id=?',[did]))[0].results.length===0,'user delete cascades device');
check((await query('PRAGMA foreign_key_check'))[0].results.length===0,'post-test foreign keys valid');
return {databaseId,name:expectedName,checks,count:checks.length,providerCalls:0,deployedWorkerChanged:false,scope:'actual dispatch/quota/device modules over isolated remote D1; synthetic sessions, not Google OAuth or public HTTP'};
}
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database_id")
    args = parser.parse_args()
    print(build(args.database_id))
