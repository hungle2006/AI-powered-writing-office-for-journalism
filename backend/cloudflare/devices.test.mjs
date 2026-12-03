import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {deviceAction} from './devices.mjs';
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',id='33333333-3333-3333-3333-333333333333',now=1796300000;
const code='a'.repeat(64),token='b'.repeat(64);
function setup(){const sql=new DatabaseSync(':memory:');sql.exec('CREATE TABLE users(id TEXT PRIMARY KEY)');sql.prepare('INSERT INTO users VALUES(?),(?)').run(owner,other);sql.exec(readFileSync(new URL('./migration-devices.sql',import.meta.url),'utf8'));return {prepare(s){return {bind(...a){return {async first(){return sql.prepare(s).get(...a)||null},async all(){return {results:sql.prepare(s).all(...a)}}}}}}}}
const begin={action:'device_begin',id,label:'Laptop',code_hash:code};
const redeem={action:'device_redeem',code_hash:code,token_hash:token};
const hb={action:'device_heartbeat',device_token_hash:token,activity:'idle'};
test('one-use pairing and scoped heartbeat',async()=>{const db=setup();await deviceAction(db,owner,begin,now);await deviceAction(db,null,redeem,now+1);await assert.rejects(deviceAction(db,null,redeem,now+2),{status:401});assert.equal((await deviceAction(db,null,hb,now+3)).device.id,id);await assert.rejects(deviceAction(db,null,{action:'device_list'},now),{status:401})});
test('owner isolation, online window and revoke',async()=>{const db=setup();await deviceAction(db,owner,begin,now);await deviceAction(db,null,redeem,now);assert.equal((await deviceAction(db,other,{action:'device_list'},now)).devices.length,0);await assert.rejects(deviceAction(db,other,{action:'device_revoke',id},now),{status:404});const list=await deviceAction(db,owner,{action:'device_list'},now+10);assert.equal(list.devices[0].online,true);assert.ok(!('token_hash' in list.devices[0]));assert.equal((await deviceAction(db,owner,{action:'device_list'},now+121)).devices[0].online,false);await deviceAction(db,owner,{action:'device_revoke',id},now+122);await assert.rejects(deviceAction(db,null,hb,now+123),{status:401})});
test('expiry and disconnect',async()=>{let db=setup();await deviceAction(db,owner,begin,now);await assert.rejects(deviceAction(db,null,redeem,now+600),{status:401});db=setup();await deviceAction(db,owner,begin,now);await deviceAction(db,null,redeem,now);await assert.rejects(deviceAction(db,null,hb,now+604800),{status:401});await deviceAction(db,null,{action:'device_disconnect',device_token_hash:token},now+1);await assert.rejects(deviceAction(db,null,hb,now+2),{status:401})});
test('device limit and invalid activity',async()=>{const db=setup();for(let i=0;i<5;i++)await deviceAction(db,owner,{...begin,id:'0000000'+i+'-3333-3333-3333-333333333333',code_hash:String(i).repeat(64)},now);await assert.rejects(deviceAction(db,owner,begin,now),{status:429});await assert.rejects(deviceAction(db,null,{...hb,activity:'run-shell'},now),{status:400})});
