// This is a reproducible, unit-duration DAG simulation, not a latency benchmark.
// No provider, persistence, claims or HTTP are invoked.
import assert from 'node:assert/strict';
import {readyNodes} from '../web/vercel-office/public/harness-state.mjs';

const item=(id,deps=[])=>({task_id:id,state:'queued',input:{deps,priority:0}});
const independent=Array.from({length:4},(_,i)=>item('a'+i));
const critical=Array.from({length:4},(_,i)=>item('z'+i,i?['z'+(i-1)]:[]));
const scenarios={
  '4 independent + 4-step chain':[...independent,...critical],
  'dependency chain only':critical,
  'independent only':independent,
};
function legacy(workflow){
  return workflow.nodes.filter(n=>n.state==='queued'&&
    n.input.deps.every(id=>workflow.nodes.some(p=>p.task_id===id&&p.state==='completed')))
    .sort((a,b)=>b.input.priority-a.input.priority||a.task_id.localeCompare(b.task_id));
}
function simulate(nodes,rank){
  const workflow={control:'queued',nodes:structuredClone(nodes)},rounds=[];
  while(workflow.nodes.some(n=>n.state!=='completed')){
    const ready=rank(workflow).slice(0,2);
    assert.ok(ready.length,'valid fixture must be able to progress');
    rounds.push(ready.map(n=>n.task_id));
    ready.forEach(n=>{n.state='completed';});
  }
  return rounds;
}
for(const [name,nodes] of Object.entries(scenarios)){
  const baseline=simulate(nodes,legacy),candidate=simulate(nodes,readyNodes);
  assert.deepEqual(baseline.flat().sort(),candidate.flat().sort(),'same work');
  console.log(JSON.stringify({name,unit:'synthetic one-unit rounds, at most two parallel tasks',
    baseline,candidate,round_reduction:baseline.length-candidate.length,
    speedup:baseline.length/candidate.length}));
}
