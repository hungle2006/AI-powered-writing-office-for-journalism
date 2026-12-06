// Mirrored policy at the authenticated Worker boundary. No arbitrary host or model URL.
export const LEGACY=['Groq','Google Gemini','OpenRouter Free'];
export const EXTENDED=['Cloudflare Workers AI','Cohere','SambaNova','Z.ai','Mistral AI','NVIDIA NIM'];
const evaluationOnly=['Cohere','Mistral AI','NVIDIA NIM'];
export function enabledProviders(env={}){
 const requested=new Set(String(env.OFFICE_AI_EXTENDED_FREE_PROVIDERS||'').split(',').map(x=>x.trim()));
 const evaluation=env.OFFICE_AI_EVALUATION_MODE==='1'&&env.OFFICE_AUTH_ENV==='preview';
 return [...LEGACY,...EXTENDED.filter(p=>requested.has(p)&&(!evaluationOnly.includes(p)||evaluation))];
}
export function testProviders(env={}){
 const active=enabledProviders(env);
 if(env.OFFICE_AI_TEST_QUOTA_ENABLED!=='1')return active;
 const requested=new Set(String(env.OFFICE_AI_EVAL_TEST_PROVIDERS||'').split(',').map(x=>x.trim()));
 return [...active,...EXTENDED.filter(p=>['Cohere','SambaNova','NVIDIA NIM','Mistral AI'].includes(p)&&requested.has(p)&&!active.includes(p))];
}
export function validProviderModel(provider,model){
 if(![...LEGACY,...EXTENDED].includes(provider)||typeof model!=='string'||model.length>160)return false;
 if(provider==='Cloudflare Workers AI')return /^[a-f0-9]{32}\/@cf\/openai\/gpt-oss-(?:20b|120b)$/.test(model);
 if(!/^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,159}$/.test(model))return false;
 if(provider==='OpenRouter Free')return model.endsWith(':free')||model==='openrouter/free';
 if(provider==='Z.ai')return ['glm-4.7-flash','glm-4.5-flash','glm-4.6v-flash'].includes(model);
 return true;
}
