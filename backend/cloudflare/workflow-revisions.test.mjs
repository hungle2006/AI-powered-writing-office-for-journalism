import test from 'node:test';
import assert from 'node:assert/strict';
import {paragraphRows,applyRevision,strictPatchJSON} from './workflow-revisions.mjs';
import {sha256} from './workflow-background-model.mjs';
test('Unicode offsets preserve unselected UTF-8 text and Windows separators',async()=>{
 const text='Tiêu đề 🧪\r\n\r\n25 people [S1].\r\n\r\nKết luận nguyên vẹn.\r\n',parts=await paragraphRows(text);
 const receipt={expected_draft_sha256:await sha256(text),paragraphs:[parts[1]]};
 const patch={schema:'office.paragraph-patch.v1',expected_draft_sha256:receipt.expected_draft_sha256,
  patches:[{paragraph_id:'p0002',expected_sha256:parts[1].sha256,text:'24 people [S1].'}]};
 const out=await applyRevision(text,receipt,JSON.stringify(patch));assert.equal(out.text,text.replace('25 people','24 people'));
 for(const change of [{paragraph_id:'p0001'},{expected_sha256:'0'.repeat(64)},{text:'two\n\nparagraphs'},{text:'bad\ud800'}]){
  await assert.rejects(applyRevision(text,receipt,JSON.stringify({...patch,patches:[{...patch.patches[0],...change}]})));
 }
 for (const ch of ['\x01','\b','\x0b','\x0c','\x1f','\uFFFE','\uFFFF']) {
  await assert.rejects(applyRevision(text,receipt,JSON.stringify({...patch,
   patches:[{...patch.patches[0],text:'24'+ch+' people [S1].'}]})),/Patch outside approved paragraph/);
 }
 const supported='24\tpeople [S1].\r\nGhi chú 🧪';
 const unchanged=await applyRevision(text,receipt,JSON.stringify({...patch,
  patches:[{...patch.patches[0],text:supported}]}));
 assert.equal(unchanged.text,text.replace(parts[1].text,supported));
 await assert.rejects(applyRevision(text+'stale',receipt,JSON.stringify(patch)));
});
test('strict JSON rejects duplicate keys, fenced output and trailing material',()=>{
 for(const text of ['{"a":1,"a":2}','{"a":{"b":1,"b":2}}','```json\n{}\n```','{}{}','{"a":1,}','[1,]'])assert.throws(()=>strictPatchJSON(text));
 assert.deepEqual(strictPatchJSON(JSON.stringify({a:['escaped "',null,true,2]})),{a:['escaped "',null,true,2]});
});
