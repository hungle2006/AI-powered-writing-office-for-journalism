import assert from 'node:assert/strict';
import {validatePack,draft} from './public/evidence-review-core.mjs';
const sha='a'.repeat(64),id='ev-'+'b'.repeat(64);
const f={id,source:'a.docx',sha256:sha,location:{document:'paragraph:1'},method:'OOXML',text:'<script>sample</script>'};
const p={schema:'office.evidence.v1',status:'waiting_approval',network_used:false,source_sha256:sha,facts:[f]};
const facts=validatePack(p);
assert.throws(()=>draft(facts,'academic','Test',new Set()));
assert.throws(()=>validatePack({...p,facts:[f,f]}));
assert.throws(()=>validatePack({...p,network_used:true}));
assert.throws(()=>validatePack({...p,facts:[{...f,sha256:'wrong'}]}));
assert.throws(()=>validatePack({...p,facts:[{...f,text:'x'.repeat(4001)}]}));
for(const k of ['academic','journalism']){const s=draft(facts,k,'Test',new Set([id]));assert.ok(s.includes(id)&&s.includes(sha)&&!s.includes('<script>')&&s.includes('CHƯA DUYỆT'));}
const csv={id,source:'a.csv',sha256:sha,location:{csv_record_start:2,csv_record_end:4},method:'Decimal',header:'loss',column:1,rows:3,split:'training',numeric_count:3,min:'0.1',max:'0.9',mean:'0.5'};
assert.ok(draft(validatePack({...p,facts:[csv]}),'academic','Test',new Set([id])).includes('mean=0.5'));
console.log('Evidence review: 8 assertions passed');
