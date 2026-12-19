import test from 'node:test';
import assert from 'node:assert/strict';
import {registry, plan, APPWRITE_PILOT_MB_SECONDS} from './core.mjs';

const now = 600_000;
const report = {enabled:true,healthy:true,busy:false,observedAt:now-1,validUntil:now+60_000};

function config(nodeId, unit = 'requests', accountScope = 'slot-' + nodeId) {
  const provider = registry.find(node => node.id === nodeId).provider;
  const poolId = provider === 'appwrite' ? 'appwrite-org-' + accountScope : nodeId + '-pool';
  const deploymentId = nodeId + '-deployment';
  const pin = {accountScope, poolId, deploymentId};
  return {
    pins:{[nodeId]:pin},
    states:{[nodeId]:{...report,accountScope,deploymentId}},
    quotas:{[poolId]:{...report,accountScope,provider,unit,paused:false,freeEntitled:true,hardStopVerified:true,
      resetAt:now+120_000,remaining:120,computeRemainingMbSeconds:APPWRITE_PILOT_MB_SECONDS}},
    now
  };
}

const plans = (...xs) => Object.fromEntries(['pins','states','quotas'].map(key=>[key,Object.assign({},...xs.map(row=>row[key]))]).concat([['now',now]]));
const browser = {capability:'browser',unit:'browser_seconds'};
const stats = {capability:'statistics'};
const approval = (nodeId, cfg, unit='requests', units=1) => ({nodeId,...cfg.pins[nodeId],unit,units});

test('logical slots are not actual services or entitlement',()=>{
  assert.equal(registry.length,14);
  assert.deepEqual(plan(browser,{now}).candidates,[]);
  assert.equal(plan(stats,{now}).status,'wait');
});

test('Modal maintenance never reads pin, health or quota, even for an approved-looking route',()=>{
  const trap = obj=>new Proxy(obj,{get(target,key){
    assert.ok(!String(key).startsWith('modal'),'maintenance evidence was consulted');
    return target[key];
  },getOwnPropertyDescriptor(target,key){
    assert.ok(!String(key).startsWith('modal'),'maintenance presence was consulted');
    return Object.getOwnPropertyDescriptor(target,key);
  }});
  const fixture=config('cloudflare-01','browser_seconds');
  const tools={...fixture,pins:trap(fixture.pins),states:trap(fixture.states),quotas:trap(fixture.quotas)};
  assert.deepEqual(plan(browser,tools).candidates,['cloudflare-01']);
  for(const production of [true,false]){
    const blocked=plan({...browser,production,approved:{nodeId:'modal-01'}},tools);
    assert.deepEqual(blocked.held,[{nodeId:'modal-01',reason:'maintenance'}]);
    assert.equal(blocked.status,'wait');
  }
});

test('Cloudflare Primary continues queue/browser, Secondary intelligence only',()=>{
  const a=config('cloudflare-01','browser_seconds'),b=config('cloudflare-02');
  assert.deepEqual(plan(browser,plans(a,b)).candidates,['cloudflare-01']);
  assert.deepEqual(plan({capability:'queue'},plans(config('cloudflare-01'),b)).candidates,['cloudflare-01']);
  assert.deepEqual(plan({capability:'intelligence'},plans(a,b)).candidates,['cloudflare-02']);
  assert.deepEqual(plan({capability:'browser'},a).candidates,[]); // requests are not browser seconds
});

test('render and northflank stay distinct, codespaces is never Production compute',()=>{
  const all=plans(...['render-01','render-02','northflank-01','northflank-02','codespaces-01','codespaces-02'].map(node=>config(node)));
  for(const [capability,node] of [['search','render-01'],['document','render-02'],['html','northflank-01'],
                                  ['metadata','northflank-02']]){
    assert.deepEqual(plan({capability},all).candidates,[node]);
  }
  assert.equal(plan({capability:'development'},all).status,'wait');
  assert.deepEqual(plan({capability:'test',production:false},all).candidates,['codespaces-02']);
});

test('local capability wins without even inspecting cloud evidence',()=>{
  const good=config('local-01'), c=config('appwrite-01');
  const trap = source=>new Proxy(source,{getOwnPropertyDescriptor(target,key){
    assert.ok(!String(key).startsWith('appwrite'),'unexpected cloud read');
    return Object.getOwnPropertyDescriptor(target,key);
  }});
  const fixture=plans(good,c);
  assert.deepEqual(plan(stats,{...fixture,pins:trap(fixture.pins),states:trap(fixture.states),quotas:trap(fixture.quotas)}).candidates,
    ['local-01']);
  const remote=approval('appwrite-01',c);
  assert.deepEqual(plan({...stats,approved:remote},fixture).candidates,['appwrite-01']);
  const stale={...c,states:{'appwrite-01':{...c.states['appwrite-01'],healthy:false}}};
  // A previously approved cloud attempt is held, never rerouted to Local.
  assert.equal(plan({...stats,approved:remote},plans(good,stale)).status,'wait');
});

test('observation must be fresh for the exact account and deployment',()=>{
  const node='render-01', f=config(node), capability='search';
  for(const change of [{accountScope:'other'},{deploymentId:'old'},{observedAt:now+1},
    {observedAt:now-300001},{validUntil:now},{busy:true},{enabled:false},{maintenance:true}]){
    const o={...f,states:{[node]:{...f.states[node],...change}}};
    assert.equal(plan({capability},o).status,'wait');
  }
  for(const change of [{unit:'browser_seconds'},{provider:'other'},{accountScope:'other'},
    {freeEntitled:false},{hardStopVerified:false},{paused:true},{paused:undefined},{remaining:0},
    {resetAt:now},{observedAt:now+1},{validUntil:now+140000}]){
    const pool=f.pins[node].poolId;
    assert.equal(plan({capability},{...f,quotas:{[pool]:{...f.quotas[pool],...change}}}).status,'wait');
  }
  assert.equal(plan({capability},{...f,quotas:{render:f.quotas[f.pins[node].poolId]}}).status,'wait');
});

test('Appwrite requires a pinned org pool, both meters, and an exact selected route',()=>{
  const node='appwrite-01', f=config(node), pool=f.pins[node].poolId;
  const ok=approval(node,f);
  assert.deepEqual(plan({...stats,approved:ok},f).candidates,[node]);
  for(const change of [{deploymentId:'other'},{accountScope:'other'},{poolId:'other'},{unit:'browser_seconds'},{units:2}]){
    assert.equal(plan({...stats,approved:{...ok,...change}},f).status,'wait');
  }
  for(const change of [{computeRemainingMbSeconds:undefined},{computeRemainingMbSeconds:APPWRITE_PILOT_MB_SECONDS-1},
                       {resetAt:now+30_000,validUntil:now+30_000}]){
    assert.equal(plan(stats,{...f,quotas:{[pool]:{...f.quotas[pool],...change}}}).status,'wait');
  }
  assert.equal(plan({...stats,units:2},f).status,'wait');
});

test('scheduler distinguishes quota backpressure from pause, invalid evidence and too-short windows',()=>{
  const node='cloudflare-01', f=config(node,'browser_seconds'), pool=f.pins[node].poolId;
  const normal=f.quotas[pool];
  const reason=(unitPatch,work=browser)=>plan(work,{...f,quotas:{[pool]:{...normal,...unitPatch}}})
    .held.find(item=>item.nodeId===node)?.reason;
  assert.equal(reason({remaining:1},{...browser,units:2}),'quota_exhausted');
  assert.equal(reason({paused:true}),'pool_paused');
  assert.equal(reason({hardStopVerified:false}),'capacity_unverified');
  assert.equal(reason({resetAt:now+2000,validUntil:now+1999},{...browser,units:2}),'window_too_short');
  assert.equal(reason({resetAt:now+3000,validUntil:now+2999},{...browser,units:2}),undefined);
});

test('a distant expiry cannot make a stale quota observation fresh',()=>{
  const node='render-01', f=config(node), pool=f.pins[node].poolId;
  const reason=(age)=>plan({capability:'search'},
    {...f,quotas:{[pool]:{...f.quotas[pool],observedAt:now-age}}});
  assert.deepEqual(reason(300_000).candidates,[node]);
  assert.deepEqual(reason(300_001).held,[{nodeId:node,reason:'capacity_unverified'}]);
});

test('known-duration candidates need proof valid past the full runtime',()=>{
  for(const [node,task,duration,expected] of [
    ['cloudflare-01',{...browser,units:7},7_000,'window_too_short'],
    ['appwrite-01',stats,30_000,'compute_unverified'],
  ]){
    const f=config(node,task.unit), pool=f.pins[node].poolId;
    const scoped={...task,approved:approval(node,f,task.unit,task.units)};
    const result=(remaining,age=1)=>plan(scoped,
      {...f,quotas:{[pool]:{...f.quotas[pool],validUntil:now+remaining,observedAt:now-age}}});
    assert.deepEqual(result(duration).held,[{nodeId:node,reason:expected}]);
    assert.deepEqual(result(duration-1).held,[{nodeId:node,reason:expected}]);
    assert.deepEqual(result(duration+1).candidates,[node]);
    assert.deepEqual(result(duration+5,300_000-duration).held,[{nodeId:node,reason:expected}]);
    assert.deepEqual(result(duration+5,299_999-duration).candidates,[node]);
  }
});

test('a shorter exact Appwrite approval does not need the full default proof window',()=>{
  const node='appwrite-01', f=config(node), pool=f.pins[node].poolId;
  const opts={...f,quotas:{[pool]:{...f.quotas[pool],validUntil:now+15_001}}};
  const selected=approval(node,f);
  assert.deepEqual(plan({...stats,approved:{...selected,maxDurationS:15}},opts).candidates,[node]);
  for(const maxDurationS of [0,15.5,16,31])
    assert.equal(plan({...stats,approved:{...selected,maxDurationS}},opts).status,'wait');
});

test('known-duration jobs hold when health expires before quota',()=>{
  for (const [node,task,duration,reason] of [
    ['cloudflare-01',{...browser,units:7},7_000,'window_too_short'],
    ['appwrite-01',stats,30_000,'compute_unverified'],
  ]) {
    const f=config(node,task.unit);
    const approved={...task,approved:approval(node,f,task.unit,task.units)};
    const check=(validUntil,observedAt=now-1)=>plan(approved,
      {...f,states:{[node]:{...f.states[node],validUntil,observedAt}}});
    assert.deepEqual(check(now+duration-1).held,[{nodeId:node,reason}]);
    assert.deepEqual(check(now+duration).held,[{nodeId:node,reason}]);
    assert.deepEqual(check(now+duration+1).candidates,[node]);
    assert.deepEqual(check(now+duration+5,now-300_000+duration).held,[{nodeId:node,reason}]);
    assert.deepEqual(check(now+duration+5,now-299_999+duration).candidates,[node]);
  }
});
