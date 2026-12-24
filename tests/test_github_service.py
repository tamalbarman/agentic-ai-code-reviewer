import os
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from tests._stubs import ensure_test_dependencies

ensure_test_dependencies()

from ai_code_reviewer.services.github_service import GitHubService, should_ignore_file  # noqa: E402


class TestGitHubService(unittest.TestCase):
    def test_missing_token_raises(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(ValueError):
                GitHubService(token=None)

    def test_should_ignore_file(self):
        self.assertTrue(should_ignore_file("package-lock.json"))
        self.assertTrue(should_ignore_file("frontend/yarn.lock"))
        self.assertTrue(should_ignore_file("static/app.min.js"))
        self.assertTrue(should_ignore_file("assets/logo.png"))
        self.assertFalse(should_ignore_file("src/main.py"))

    def test_get_pull_request_diff_skips_none_patch_and_lockfiles(self):
        mock_files = [
            SimpleNamespace(filename="logo.png", status="added", patch=None),
            SimpleNamespace(filename="package-lock.json", status="modified", patch="+lock"),
            SimpleNamespace(filename="app.py", status="modified", patch="@@ -1 +1 @@\n+print('hi')"),
        ]
        mock_pr = MagicMock()
        mock_pr.get_files.return_value = mock_files
        mock_repo = MagicMock()
        mock_repo.get_pull.return_value = mock_pr

        with patch("ai_code_reviewer.services.github_service.Github") as mock_github_cls:
            mock_github_cls.return_value.get_repo.return_value = mock_repo
            service = GitHubService(token="test-token")
            diff = service.get_pull_request_diff("owner/repo", 1)

        self.assertIn("File: app.py (modified)", diff)
        self.assertNotIn("logo.png", diff)
        self.assertNotIn("package-lock.json", diff)

    def test_comment_on_pr_sanitizes_output(self):
        mock_pr = MagicMock()
        mock_repo = MagicMock()
        mock_repo.get_pull.return_value = mock_pr

        with patch("ai_code_reviewer.services.github_service.Github") as mock_github_cls:
            mock_github_cls.return_value.get_repo.return_value = mock_repo
            service = GitHubService(token="test-token")
            service.comment_on_pr("owner/repo", 42, "LGTM <script>alert(1)</script>")

        mock_pr.create_issue_comment.assert_called_once_with("LGTM")

    def test_get_pull_request_diff_withholds_sensitive_files(self):
        mock_files = [
            SimpleNamespace(filename=".env", status="added", patch="+SECRET_KEY=topsecret123"),
        ]
        mock_pr = MagicMock()
        mock_pr.get_files.return_value = mock_files
        mock_repo = MagicMock()
        mock_repo.get_pull.return_value = mock_pr

        with patch("ai_code_reviewer.services.github_service.Github") as mock_github_cls:
            mock_github_cls.return_value.get_repo.return_value = mock_repo
            service = GitHubService(token="test-token")
            diff = service.get_pull_request_diff("owner/repo", 1)

        self.assertIn(".env", diff)
        self.assertIn("sensitive file detected", diff)
        self.assertNotIn("topsecret123", diff)


if __name__ == "__main__":
    unittest.main()
