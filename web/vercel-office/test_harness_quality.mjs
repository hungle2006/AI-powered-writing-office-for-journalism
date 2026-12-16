import test from 'node:test';
import assert from 'node:assert/strict';
import {renderQuality} from './public/harness-quality.mjs';
test('scope selection requires a fresh preview and explicit owner approval; quoted evidence is inert',async()=>{
 const nodes=[];
 globalThis.document={createElement(tag){const n={tag,children:[],listeners:{},value:'',append(...v){this.children.push(...v);},replaceChildren(...v){this.children=v;},focus(){document.activeElement=this;},setAttribute(k,v){this[k]=v;},addEventListener(k,f){this.listeners[k]=f;},add(v){this.children.push(v);if(!this.value)this.value=v.value;}};nodes.push(n);return n;}};
 globalThis.Option=class{constructor(text,value){this.textContent=text;this.value=value;}};
 try{
  const host=document.createElement('div'),calls=[];
  renderQuality(host,{review_id:'review',quality:{gates:[{name:'Claim-Evidence',status:'HUMAN_REVIEW_REQUIRED',checked_scope:'literal',not_checked:['meaning'],issue_ids:['stale','issue-1','issue-1']},{name:'Unknown references',status:'INCOMPLETE',checked_scope:'none',not_checked:[],issue_ids:['foreign']}],issues:[{issue_id:'issue-1',paragraph_id:'p0002',line:3,reason:'wrong_number',severity:'WARNING',assigned_agent:'eva'}]},evidence_packet:{items:[{evidence_id:'ev-1',title:'Saved source',excerpt:'<script>untrusted</script>',excerpt_sha256:'abc'}]}},
   {valid:()=>true,run:fn=>fn(),preview:async data=>{calls.push(data);return {workflow_version:2,scope_sha256:'scope',scope:{expected_draft_sha256:'draft',paragraphs:[{paragraph_id:'p0002',sha256:'part',text:'Original paragraph'}]}};},create:async data=>calls.push(data)});
  const preview=nodes.find(n=>n.tag==='button'&&n.textContent==='Xem phạm vi bản vá'),save=nodes.find(n=>n.tag==='button'&&n.textContent==='Lưu bước sửa vào Harness');
  const checks=nodes.filter(n=>n.type==='checkbox'),[issue,evidence,consent]=checks;
  assert.equal(save.disabled,true);assert.equal(consent.disabled,true);assert.equal(calls.length,0);
  const jumps=nodes.filter(n=>n.tag==='button'&&n.textContent.startsWith('Đến vấn đề'));
  assert.equal(jumps.length,1);
  const [jump]=jumps;
  assert.equal(jump.type,'button');
  jump.onclick();
  assert.equal(document.activeElement,issue);
  assert.equal(Boolean(issue.checked),false);
  assert.equal(calls.length,0);
  issue.checked=evidence.checked=true;await preview.onclick();
  assert.deepEqual(calls[0],{review_id:'review',agent_id:'mia',issue_ids:['issue-1'],paragraph_ids:['p0002'],evidence_ids:['ev-1']});
  assert.equal(save.disabled,true);consent.checked=true;consent.onchange();assert.equal(save.disabled,false);
  evidence.checked=false;evidence.listeners.change();assert.equal(save.disabled,true);assert.equal(consent.checked,false);
  evidence.checked=true;await preview.onclick();consent.checked=true;consent.onchange();await save.onclick();
  assert.equal(calls.at(-1).scope_sha256,'scope');assert.equal(calls.at(-1).version,2);
  assert.equal(nodes.some(n=>n.textContent==='<script>untrusted</script>'),true);
  assert.equal(nodes.some(n=>n.tag==='script'),false);
 }finally{delete globalThis.document;delete globalThis.Option;}
});
