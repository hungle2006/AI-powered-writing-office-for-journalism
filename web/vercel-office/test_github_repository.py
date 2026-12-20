import base64
import unittest
from unittest.mock import Mock

from github_repository import GitHubProblem, describe, inspect


class TestGitHubRepository(unittest.TestCase):
    repo = "hungle2006/office-test"
    meta = {"full_name": repo, "default_branch": "main", "private": False}
    cfg = {
        "OFFICE_GITHUB_APP_SLUG": "office-fixture",
        "OFFICE_GITHUB_APP_ID": "123",
        "OFFICE_GITHUB_APP_PRIVATE_KEY": "test-no-real-key",
        "OFFICE_GITHUB_PRIVATE_REPOSITORY": repo,
    }
    install = {
        "id": 44, "app_slug": "office-fixture", "app_id": 123,
        "account": {"login": "hungle2006"}, "repository_selection": "selected",
        "permissions": {"contents": "read", "metadata": "read"}, "suspended_at": None,
    }

    def test_public_directory_and_text(self):
        fetch = Mock(side_effect=[self.meta, [
            {"name": "README.md", "path": "README.md", "type": "file"},
            {"name": "tài liệu", "path": "tài liệu", "type": "dir"},
            {"name": "child", "path": "child", "type": "file", "submodule_git_url": "https://example.invalid"},
        ]])
        data = inspect({"repository": self.repo, "path": ""}, {}, fetch=fetch)
        self.assertEqual(data["access"], "public_read_only")
        self.assertEqual(data["items"], [
            {"name":"README.md","path":"README.md","kind":"file"},
            {"name":"tài liệu","path":"tài liệu","kind":"dir"},
        ])
        self.assertTrue(all(call.kwargs == {"credential": None} for call in fetch.call_args_list))
        raw = "Chào GitHub".encode("utf-8")
        get_file = Mock(side_effect=[self.meta, {"type":"file", "path":"tài liệu/README.md", "encoding":"base64",
                                                "size":len(raw), "content":base64.b64encode(raw).decode()}])
        result = inspect({"repository":self.repo,"path":"tài liệu/README.md"}, {}, fetch=get_file)
        self.assertEqual(result["text"], raw.decode())
        self.assertEqual(get_file.call_args.args[0], "/repos/"+self.repo+"/contents/t%C3%A0i%20li%E1%BB%87u/README.md")

    def test_reject_paths_and_unrecognized_fields_before_network(self):
        for bad in ("../secret", "/foo", "a//b", "a\\b", "a/./b", "hello\x00"):
            fetch = Mock()
            with self.assertRaises(GitHubProblem):
                inspect({"repository":self.repo,"path":bad}, {}, fetch=fetch)
            fetch.assert_not_called()
        for bad in ("x/..", "https://github.com/a/b", "x/y?x=1"):
            with self.assertRaises(GitHubProblem):
                inspect({"repository":bad}, {}, fetch=Mock())
        with self.assertRaises(GitHubProblem):
            inspect({"repository":self.repo,"token":"not-accepted"}, {}, fetch=Mock())

    def test_private_token_is_scoped_and_does_not_leave_server(self):
        mock = Mock(side_effect=[self.install, {"token":"fixture-token-001","permissions":{"contents":"read","metadata":"read"},"repositories":[{"full_name":self.repo}]}, {**self.meta,"private":True}, []])
        signer = Mock(return_value="signed-fixture")
        result = inspect({"repository":self.repo}, self.cfg, fetch=mock, signer=signer)
        self.assertEqual(result["access"],"github_app_read_only")
        self.assertNotIn("fixture-token",str(result))
        self.assertEqual(mock.call_args_list[1].kwargs["body"],{"repositories":["office-test"],"permissions":{"contents":"read"}})
        self.assertEqual(mock.call_args_list[3].kwargs["credential"],"fixture-token-001")
        self.assertEqual(describe(self.cfg)["install_url"],"https://github.com/apps/office-fixture/installations/new")
        self.assertIsNone(describe({})["install_url"])

    def test_refuse_broad_wrong_or_write_installation_before_token(self):
        for changes in ({"repository_selection":"all"}, {"app_id":999}, {"suspended_at":"2026-12-20"},
                        {"account":{"login":"other-owner"}}, {"permissions":{"contents":"write"}},
                        {"permissions":{"contents":"read","issues":"write"}}):
            mock = Mock(return_value={**self.install, **changes})
            with self.assertRaises(GitHubProblem) as error:
                inspect({"repository":self.repo}, self.cfg, fetch=mock, signer=Mock(return_value="jwt"))
            self.assertEqual(error.exception.status,403)
            self.assertEqual(mock.call_count,1)

    def test_never_use_broader_installation_token(self):
        for grants,repositories in (({"contents":"write"}, None), ({"contents":"read"}, [{"full_name":"other/repo"}])):
            mock = Mock(side_effect=[self.install, {"token":"fixture-token-001","permissions":grants,"repositories":repositories}])
            with self.assertRaises(GitHubProblem):
                inspect({"repository":self.repo}, self.cfg, fetch=mock, signer=Mock(return_value="jwt"))
            self.assertEqual(mock.call_count,2)

    def test_public_mode_does_not_send_app_credential_elsewhere(self):
        other = "example/public"
        signer = Mock()
        mock = Mock(side_effect=[{**self.meta, "full_name":other}, []])
        result = inspect({"repository":other}, self.cfg, fetch=mock, signer=signer)
        self.assertEqual(result["access"],"public_read_only")
        signer.assert_not_called()
        self.assertTrue(all(call.kwargs == {"credential": None} for call in mock.call_args_list))

    def test_reject_binary_and_large_text_without_leaking_content(self):
        for size, content in ((1, "AA=="), (160_001, ""), (2, "/w==")):
            mock = Mock(side_effect=[self.meta, {"encoding":"base64","type":"file","path":"a","size":size,"content":content}])
            with self.assertRaises(GitHubProblem) as error:
                inspect({"repository":self.repo,"path":"a"}, {}, fetch=mock)
            self.assertEqual(error.exception.status, 415)
