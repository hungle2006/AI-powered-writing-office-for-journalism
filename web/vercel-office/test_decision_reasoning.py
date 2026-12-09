import json, unittest
from unittest.mock import Mock
import account_ai
from decision_reasoning import decide
from test_decision_contract import fixture

class Reasoning(unittest.TestCase):
    def setUp(self):
        self.account=Mock(Problem=account_ai.Problem)
        self.account.request_id.return_value='33333333-3333-3333-3333-333333333333'
        self.account.vault_context.return_value=({}, {'primary':{'provider':'Groq','model':'approved','connection':'vault-atlas-primary'}}, 7)
        self.data={'goal':'Dịch lời mời','reasoning_consent':True,'free':True}
    def run_decision(self):
        return decide(self.data,'owner','token',Mock(),{},lambda:1,self.account)
    def test_consent_before_vault_or_provider(self):
        self.data['reasoning_consent']=False
        with self.assertRaises(account_ai.Problem):self.run_decision()
        self.account.vault_context.assert_not_called();self.account.dispatch_account.assert_not_called()
    def test_single_approved_attempt_and_transport_model(self):
        self.account.dispatch_account.return_value={'status':'completed','recorded':True,'text':json.dumps(fixture()),'model':'actual-model','provider':'Groq','diagnostic':{}}
        result=self.run_decision();sent=self.account.dispatch_account.call_args.args[0]
        self.assertEqual(result['analysis']['modelRevision'],'actual-model')
        self.assertTrue(sent['single_attempt']);self.assertFalse(sent['payload']['auto'])
        self.assertIsNone(sent['payload']['fallback']);self.assertFalse(sent['payload']['save_history'])
        self.assertEqual(sent['payload']['vault_revision'],7)
    def test_ambiguous_or_invalid_completion_is_not_replayed(self):
        for response in ({'status':'pending'}, {'status':'completed','recorded':True,'text':'invalid','model':'actual-model'}):
            self.account.dispatch_account.reset_mock();self.account.dispatch_account.return_value=response
            self.assertEqual(self.run_decision()['status'],'review')
            self.account.dispatch_account.assert_called_once()
    def test_large_goal_is_never_truncated_or_sent(self):
        self.data['goal']='x'*6000
        with self.assertRaises(account_ai.Problem):self.run_decision()
        self.account.dispatch_account.assert_not_called()
