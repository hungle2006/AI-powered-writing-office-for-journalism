"""Provider-neutral routing foundation. No network calls unless an adapter is injected.

The operator must explicitly confirm a model is free for the configured account.
This cannot prove a provider's billing policy; provider-side spending limits remain required.
"""
from dataclasses import dataclass
from typing import Callable
from time import monotonic
from threading import Lock
import re

ROLES=("atlas","sofia","leo","oliver","mia","noah","eva","emma","kai","luna","hugo","iris")
PROVIDERS=frozenset(("groq","gemini","openrouter","cloudflare"))
@dataclass(frozen=True)
class Slot:
    provider:str
    model:str
    connection:str
    def __post_init__(self):
        if self.provider not in PROVIDERS: raise ValueError("Unknown provider")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,159}",self.model): raise ValueError("Invalid model")
        if self.provider == "openrouter" and not (self.model.endswith(":free") or self.model == "openrouter/free"):
            raise ValueError("OpenRouter requires a free model")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,63}",self.connection): raise ValueError("Invalid connection")
@dataclass(frozen=True)
class AgentConfig:
    primary:Slot
    fallback:Slot
class ProviderFailure(Exception):
    def __init__(self,code:int,retry_after:float=0):
        super().__init__("Provider request failed")
        self.code=code
        self.retry_after=retry_after
class Paused(Exception): pass

class Router:
    def __init__(self,configs:dict[str,AgentConfig],approved_free:set[Slot],adapter:Callable,clock=monotonic):
        if set(configs)!=set(ROLES): raise ValueError("Exactly 12 roles required")
        self.configs=dict(configs);self.approved_free=frozenset(approved_free)
        self.adapter=adapter;self.clock=clock;self.cooldown={};self.lock=Lock()
    def run(self,role:str,prompt:str):
        if role not in self.configs or not isinstance(prompt,str) or not prompt.strip() or len(prompt)>120000:
            raise ValueError("Invalid request")
        config=self.configs[role]
        for slot in dict.fromkeys((config.primary,config.fallback)):
            if slot not in self.approved_free: continue
            key=(slot.provider,slot.connection)
            with self.lock:
                if self.cooldown.get(key,0)>self.clock(): continue
            try:
                result=self.adapter(slot,prompt)
                if not isinstance(result,str) or not result.strip(): raise ProviderFailure(502)
                return {"status":"completed","role":role,"provider":slot.provider,"model":slot.model,"text":result}
            except ProviderFailure as error:
                # Authentication and malformed requests should not silently route to another provider.
                # An uncertain completion must never be replayed through another slot.
                if error.code != 429: raise
                with self.lock:
                    self.cooldown[key]=self.clock()+min(86400,max(30,error.retry_after))
        raise Paused("No approved free connection available; persist checkpoint and retry later.")
