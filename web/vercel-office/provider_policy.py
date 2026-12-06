"""Fixed provider endpoints and fail-closed extended provider policy.
No entitlement or billing claim is inferred from an API key or a model name.
"""
import re
LEGACY=("Groq","Google Gemini","OpenRouter Free")
EXTENDED=("Cloudflare Workers AI","Cohere","SambaNova","Z.ai","Mistral AI","NVIDIA NIM")
EVALUATION=("Cohere","Mistral AI","NVIDIA NIM")
ENDPOINTS={
 "Groq":"https://api.groq.com/openai/v1/chat/completions",
 "Google Gemini":"https://generativelanguage.googleapis.com/v1beta/models/",
 "OpenRouter Free":"https://openrouter.ai/api/v1/chat/completions",
 "Cloudflare Workers AI":"https://api.cloudflare.com/client/v4/accounts/",
 "Cohere":"https://api.cohere.ai/compatibility/v1/chat/completions",
 "SambaNova":"https://api.sambanova.ai/v1/chat/completions",
 "Z.ai":"https://api.z.ai/api/paas/v4/chat/completions",
 "Mistral AI":"https://api.mistral.ai/v1/chat/completions",
 "NVIDIA NIM":"https://integrate.api.nvidia.com/v1/chat/completions"}
CF_ROUTE=r"([a-f0-9]{32})/(@cf/openai/gpt-oss-(?:20b|120b))"
ZAI_FREE=("glm-4.7-flash","glm-4.5-flash","glm-4.6v-flash")
POLICY_KEYS=("OFFICE_AI_EXTENDED_FREE_PROVIDERS","OFFICE_AI_EVALUATION_MODE","OFFICE_AI_EVAL_TEST_PROVIDERS","VERCEL_ENV")
def enabled_providers(env):
 requested={p.strip() for p in env.get("OFFICE_AI_EXTENDED_FREE_PROVIDERS","").split(",")}
 evaluation=env.get("OFFICE_AI_EVALUATION_MODE")=="1" and env.get("VERCEL_ENV")=="preview"
 return [*LEGACY,*[p for p in EXTENDED if p in requested and (p not in EVALUATION or evaluation)]]
def test_providers(env):
 # Separate synthetic probes from real editorial tasks. No account is assumed
 # to have free entitlement; an expiring user approval is still mandatory.
 active=enabled_providers(env)
 requested={p.strip() for p in env.get("OFFICE_AI_EVAL_TEST_PROVIDERS","").split(",")}
 if env.get("OFFICE_AI_TEST_QUOTA_ENABLED")!="1":return active
 return [*active,*[p for p in EXTENDED if p in ("Cohere","SambaNova","NVIDIA NIM","Mistral AI") and p in requested and p not in active]]
def valid_model(provider,model):
 if provider not in ENDPOINTS or not isinstance(model,str) or len(model)>160:return False
 if provider=="Cloudflare Workers AI":return bool(re.fullmatch(CF_ROUTE,model))
 if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,159}",model):return False
 if provider=="OpenRouter Free":return model.endswith(":free") or model=="openrouter/free"
 if provider=="Z.ai":return model in ZAI_FREE
 return True
def target(provider,model):
 if not valid_model(provider,model):raise ValueError("invalid provider/model")
 if provider=="Cloudflare Workers AI":
  account,actual=re.fullmatch(CF_ROUTE,model).groups()
  return ENDPOINTS[provider]+account+"/ai/v1/chat/completions",actual
 return ENDPOINTS[provider],model
