from urllib.parse import parse_qs,urlsplit
from unittest import TestCase
from unittest.mock import Mock

from github_identity import CALLBACK, HOST, IdentityProblem, begin, config, failure_code, finish


class TestGitHubIdentity(TestCase):
    env = {
        "VERCEL_ENV": "production",
        "OFFICE_GITHUB_LOGIN_ENABLED": "1",
        "OFFICE_GITHUB_OAUTH_CLIENT_ID": "fixtureAppClientID",
        "OFFICE_GITHUB_OAUTH_CLIENT_SECRET": "fixture_not_a_real_secret123",
        "OFFICE_GITHUB_LOGIN_USER_ID": "123456",
    }
    stamp = 1_797_780_000

    def setUp(self):
        self.settings = config(self.env,HOST)
        self.url,self.intent = begin(self.settings[0],now=self.stamp)
        self.state = parse_qs(urlsplit(self.url).query)["state"][0]

    def test_canonical_host_and_configuration_only(self):
        self.assertIsNotNone(self.settings)
        self.assertIsNone(config(self.env,"wrong.example"))
        self.assertIsNone(config({**self.env,"VERCEL_ENV":"preview"},HOST))
        self.assertIsNone(config({**self.env,"OFFICE_GITHUB_LOGIN_USER_ID":"hungle2006"},HOST))
        self.assertIsNone(config({**self.env,"OFFICE_GITHUB_LOGIN_ENABLED":"0"},HOST))

    def test_exact_callback_pkce_and_identity_only(self):
        query=parse_qs(urlsplit(self.url).query,keep_blank_values=True)
        self.assertEqual(query["scope"],[""])
        self.assertEqual(query["redirect_uri"],[CALLBACK])
        self.assertEqual(query["code_challenge_method"],["S256"])
        self.assertEqual(len(query["code_challenge"][0]),43)
        exchange={"access_token":"fixture_oauth_token_never_used","token_type":"bearer","scope":""}
        github=Mock(side_effect=[exchange,{"id":123456,"login":"renamed_owner"}])
        self.assertEqual(finish(self.settings,{"code":["test"],"state":[self.state]}, self.intent,
                                now=self.stamp+5,request=github),"123456")
        self.assertEqual(github.call_args_list[0].args[0],"https://github.com/login/oauth/access_token")
        self.assertEqual(github.call_args_list[0].kwargs["form"]["code_verifier"],self.intent.split(".")[2])
        self.assertEqual(github.call_args_list[1].args[0],"https://api.github.com/user")

    def test_wrong_or_expired_state_never_contacts_provider(self):
        for params,now in (({"code":["test"],"state":["a"*43]},self.stamp),
                           ({"code":["test"],"state":[self.state]},self.stamp+601),
                           ({"code":["a","b"],"state":[self.state]},self.stamp),
                           ({"error":["access_denied"],"state":[self.state]},self.stamp)):
            req=Mock()
            with self.assertRaises(IdentityProblem):
                finish(self.settings,params,self.intent,now=now,request=req)
            req.assert_not_called()

    def test_no_email_matching_or_repo_grant(self):
        exchange={"access_token":"fixture_oauth_token_never_used","token_type":"bearer","scope":""}
        req=Mock(side_effect=[exchange,{"id":999999,"email":"owner@example.invalid","login":"hungle2006"}])
        with self.assertRaises(IdentityProblem):
            finish(self.settings,{"code":["test"],"state":[self.state]},self.intent,now=self.stamp,request=req)
        req=Mock(return_value={**exchange,"scope":"repo"})
        with self.assertRaises(IdentityProblem):
            finish(self.settings,{"code":["test"],"state":[self.state]},self.intent,now=self.stamp,request=req)
        req.assert_called_once()


    def test_only_fixed_failure_codes_reported(self):
        marker = "private-fixture-not-for-logs"
        for err, expected in (
            ("incorrect_client_credentials", "github_client_rejected"),
            ("bad_verification_code", "github_code_rejected"),
            (marker, "github_grant_invalid"),
            ({"nested": marker}, "github_grant_invalid"),
        ):
            github = Mock(return_value={"error": err, "error_description": marker})
            with self.assertRaises(IdentityProblem) as caught:
                finish(self.settings, {"code": ["test"], "state": [self.state]}, self.intent,
                       now=self.stamp, request=github)
            self.assertEqual(failure_code(caught.exception), expected)
            self.assertNotIn(marker, repr(caught.exception))
        self.assertEqual(failure_code(Exception(marker)), "github_login_failed")
        self.assertEqual(failure_code(IdentityProblem(marker)), "github_login_failed")
        self.assertEqual(failure_code(IdentityProblem({"private": marker})), "github_login_failed")


    def test_callback_ignores_metadata_but_never_duplicate_or_missing_core_fields(self):
        code = "fixture"
        token = {"access_token":"fixture_oauth_token_never_used","token_type":"bearer","scope":""}
        github = Mock(side_effect=[token, {"id":123456}])
        self.assertEqual(finish(self.settings, {"code":[code],"state":[self.state],
                               "platform_metadata":["a","b"],"redirect_uri":["https://ignored.invalid"]},
                               self.intent,now=self.stamp,request=github), "123456")
        self.assertEqual(github.call_args_list[0].kwargs["form"]["redirect_uri"], CALLBACK)
        self.assertEqual(github.call_args_list[0].kwargs["form"]["code"], code)
        for fields, result in [
            ({"code":[code]}, "github_callback_missing"),
            ({"code":[code], "state":[""]}, "github_callback_missing"),
            ({"state":[self.state], "code":[code,code]}, "github_callback_duplicate"),
            ({"state":[self.state,self.state], "code":[code]}, "github_callback_duplicate"),
            ({"state":[self.state], "code":[code], "error":["access_denied"]}, "github_provider_denied"),
        ]:
            no_request=Mock()
            with self.assertRaises(IdentityProblem) as rejected:
                finish(self.settings,fields,self.intent,now=self.stamp,request=no_request)
            self.assertEqual(failure_code(rejected.exception), result)
            no_request.assert_not_called()


    def test_transport_failures_distinguish_exchange_and_profile_without_leaking_detail(self):
        marker = "private-fixture-not-for-logs"
        good = {"access_token":"fixture_oauth_token_never_used","token_type":"bearer","scope":""}
        for replies, expected in [
            ([RuntimeError(marker)], "github_exchange_failed"),
            ([good, AttributeError(marker)], "github_profile_failed"),
            ([IdentityProblem("github_response_failed")], "github_response_failed"),
        ]:
            with self.assertRaises(IdentityProblem) as caught:
                finish(self.settings, {"code":["test"],"state":[self.state]}, self.intent,
                       now=self.stamp,request=Mock(side_effect=replies))
            self.assertEqual(failure_code(caught.exception), expected)
            self.assertNotIn(marker, str(caught.exception))
