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

const {buildEvidenceBundle}=await import('./public/evidence-review-core.mjs');
const selected=[{source:'Research/notes.txt',sha256:'1'.repeat(64),location:'Dòng 1',value:'Độ chính xác 92%',method:'Local excerpt',folder:123,token:'DO_NOT_EXPORT'},{source:'Research/paper.pdf',sha256:'2'.repeat(64),location:'Trang 1',value:'Kết quả nghiên cứu',method:'Local excerpt'}];
const bundle=await buildEvidenceBundle([...selected,selected[0]]);
assert.equal(bundle.packs.length,2);
assert.equal(validatePack(bundle).length,2);
assert.ok(!JSON.stringify(bundle).includes('DO_NOT_EXPORT')&&!JSON.stringify(bundle).includes('"folder"'));
assert.equal((await buildEvidenceBundle(selected)).packs[0].facts[0].id,bundle.packs[0].facts[0].id);
assert.throws(()=>validatePack({...bundle,packs:[bundle.packs[0],bundle.packs[0]]}));
assert.throws(()=>validatePack({...bundle,network_used:true}));
assert.throws(()=>validatePack({...bundle,packs:[bundle]}));
await assert.rejects(buildEvidenceBundle([]));
await assert.rejects(buildEvidenceBundle(Array(31).fill(selected[0])));
assert.ok(draft(validatePack(bundle),'academic','Test',new Set(validatePack(bundle).map(f=>f.id))).includes('Research/paper.pdf'));
console.log('Multi-source handoff: 10 assertions passed');

const {auditCitations}=await import('./public/evidence-review-core.mjs');
const second='ev-'+'e'.repeat(64), unknown='ev-'+'f'.repeat(64);
const found=auditCitations([...facts,{...facts[0],id:second,source:'second.md'}],
  'Dữ kiện ['+id+'].\n['+second+'] ['+unknown+'] [S2].',new Set([id]));
assert.equal(found.matched,4);
assert.equal(found.linked,1);
assert.deepEqual(found.hits,[{id,line:1,source:'a.docx',location:'paragraph:1'}]);
assert.deepEqual(found.issues.map(i=>[i.reason,i.line]),[['not_selected',2],['unknown',2],['unmapped_label',2]]);
assert.equal(auditCitations(facts,'Không thấy mã.',new Set([id])).unused,1);
assert.throws(()=>auditCitations(facts,'['+id+']',new Set()),/chọn bằng chứng/);
assert.throws(()=>auditCitations(facts,'x'.repeat(12001),new Set([id])),/12.000/);
assert.equal(auditCitations(facts,('['+unknown+'] ').repeat(36),new Set([id])).omittedIssues,6);
assert.equal(auditCitations(facts,'\\['+id+']',new Set([id])).matched,0);
console.log('Citation audit: known, unchecked, unknown, shorthand, limits and escaping passed');

const escaped='Tiếng Việt 😀 <x> \\ ` * _ { } [ ] ( ) ! # | &';
const previous=s=>Array.from(s.replace(/[\r\n\t]+/g,' ').replace(/[<>]/g,c=>c==='<'?'‹':'›')).map(c=>c.charCodeAt(0)===96||'\\*_{}[]()!#|&'.includes(c)?'\\'+c:c).join('');
const escapedFacts=validatePack({...p,facts:[{...f,text:escaped}]});
assert.ok(draft(escapedFacts,'academic',escaped,new Set([id])).includes('- '+previous(escaped)+' ['+id+']'));
