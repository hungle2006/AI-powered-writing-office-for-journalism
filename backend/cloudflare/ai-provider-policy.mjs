// Mirrored policy at the authenticated Worker boundary. No arbitrary host or model URL.
export const LEGACY=['Groq','Google Gemini','OpenRouter Free'];
export const EXTENDED=['Cloudflare Workers AI','Cohere','SambaNova','Z.ai','Mistral AI','NVIDIA NIM'];
const evaluationOnly=['Cohere','Mistral AI','NVIDIA NIM'];
const cohereTaskModel='command-a-plus-05-2026';
function cohereProductionSlots(env){
 const raw=env.OFFICE_AI_COHERE_PRODUCTION_SLOTS;
 if(typeof raw!=='string'||!raw||raw.length>700)return [];
 const entries=raw.split(',');
 return entries.every(x=>/^(?:atlas|sofia|leo|noah|oliver|kai|mia|eva|emma|luna|hugo|iris):[1-9][0-9]{0,14}:(?:primary|fallback)$/.test(x))?entries:[];
}
function cohereProduction(env,now){
 const expiry=env.OFFICE_AI_COHERE_PRODUCTION_UNTIL;
 return env.OFFICE_AUTH_ENV==='production'&&typeof expiry==='string'&&/^[0-9]{1,12}$/.test(expiry)&&now<Number(expiry)&&Number(expiry)<=now+31*86400&&cohereProductionSlots(env).length>0;
}
export function enabledProviders(env={},now=Math.floor(Date.now()/1000)){
 const requested=new Set(String(env.OFFICE_AI_EXTENDED_FREE_PROVIDERS||'').split(',').map(x=>x.trim()));
 const evaluation=env.OFFICE_AI_EVALUATION_MODE==='1'&&env.OFFICE_AUTH_ENV==='preview';
 return [...LEGACY,...EXTENDED.filter(p=>requested.has(p)&&(!evaluationOnly.includes(p)||evaluation||(p==='Cohere'&&cohereProduction(env,now))))];
}
export function testProviders(env={}){
 const active=enabledProviders(env);
 if(env.OFFICE_AI_TEST_QUOTA_ENABLED!=='1')return active;
 const requested=new Set(String(env.OFFICE_AI_EVAL_TEST_PROVIDERS||'').split(',').map(x=>x.trim()));
 return [...active,...EXTENDED.filter(p=>['Cohere','SambaNova','NVIDIA NIM','Mistral AI'].includes(p)&&requested.has(p)&&!active.includes(p))];
}
export function taskModelAllowed(provider,model,env={},now=Math.floor(Date.now()/1000),{role,revision,slot}={}){
 return enabledProviders(env,now).includes(provider)&&validProviderModel(provider,model)
  &&(provider!=='Cohere'||env.OFFICE_AUTH_ENV!=='production'||(model===cohereTaskModel&&Number.isSafeInteger(revision)&&cohereProductionSlots(env).includes(role+":"+revision+":"+slot)));
}
export function validProviderModel(provider,model){
 if(![...LEGACY,...EXTENDED].includes(provider)||typeof model!=='string'||model.length>160)return false;
 if(provider==='Cloudflare Workers AI')return /^[a-f0-9]{32}\/@cf\/openai\/gpt-oss-(?:20b|120b)$/.test(model);
 if(!/^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,159}$/.test(model))return false;
 if(provider==='OpenRouter Free')return model.endsWith(':free')||model==='openrouter/free';
 if(provider==='Z.ai')return ['glm-4.7-flash','glm-4.5-flash','glm-4.6v-flash'].includes(model);
 return true;
}
