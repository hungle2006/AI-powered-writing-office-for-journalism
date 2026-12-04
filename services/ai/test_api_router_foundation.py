import unittest
from api_router_foundation import Slot, AgentConfig, Router, ROLES, ProviderFailure, Paused
A=Slot("groq","approved-test-model","primary")
B=Slot("gemini","approved-test-model","fallback")
CONFIG={r:AgentConfig(A,B) for r in ROLES}
class TestRouter(unittest.TestCase):
    def test_primary(self):
        r=Router(CONFIG,{A,B},lambda s,p:"ok")
        self.assertEqual(r.run("atlas","draft")["provider"],"groq")
    def test_429_and_circuit(self):
        calls=[]
        def adapter(s,p):
            calls.append(s)
            if s==A:raise ProviderFailure(429,60)
            return "ok"
        r=Router(CONFIG,{A,B},adapter,clock=lambda:100)
        self.assertEqual(r.run("atlas","draft")["provider"],"gemini")
        r.run("mia","draft")
        self.assertEqual(calls,[A,B,B])
    def test_free_only(self):
        r=Router(CONFIG,set(),lambda s,p:self.fail("Unapproved call"))
        with self.assertRaises(Paused):r.run("atlas","draft")
    def test_both_fail(self):
        def adapter(s,p):raise ProviderFailure(429)
        r=Router(CONFIG,{A,B},adapter)
        with self.assertRaises(Paused):r.run("atlas","draft")
    def test_auth_error(self):
        def adapter(s,p):raise ProviderFailure(401)
        r=Router(CONFIG,{A,B},adapter)
        with self.assertRaises(ProviderFailure):r.run("atlas","draft")
    def test_incomplete_roles(self):
        with self.assertRaises(ValueError):Router({},set(),lambda s,p:"ok")
    def test_uncertain_result_never_replayed(self):
        for code in (408,500,502,503,504):
            calls=[]
            def adapter(s,p):
                calls.append(s)
                raise ProviderFailure(code)
            with self.subTest(code=code), self.assertRaises(ProviderFailure):
                Router(CONFIG,{A,B},adapter).run("atlas","draft")
            self.assertEqual(calls,[A])
    def test_paid_openrouter_rejected_even_with_operator_approval(self):
        with self.assertRaises(ValueError):Slot("openrouter","paid/model","primary")
        self.assertEqual(Slot("openrouter","vendor/model:free","primary").provider,"openrouter")
        self.assertEqual(Slot("openrouter","openrouter/free","primary").model,"openrouter/free")
if __name__=="__main__":unittest.main()
