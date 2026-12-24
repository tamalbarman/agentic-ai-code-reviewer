import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import AsyncMock, patch

from tests._stubs import ensure_test_dependencies

ensure_test_dependencies()

from ai_code_reviewer import cli  # noqa: E402


class TestCLI(unittest.TestCase):
    def test_diff_file_dry_run(self):
        with tempfile.NamedTemporaryFile("w", suffix=".diff", delete=False) as tmp:
            tmp.write("+def add(a: int, b: int) -> int:\n+    return a + b\n")
            diff_path = Path(tmp.name)

        mock_llm = AsyncMock()
        mock_llm.generate.return_value = "### Summary\nClean implementation."

        try:
            buf = io.StringIO()
            with (
                patch("ai_code_reviewer.cli.create_llm_client", return_value=mock_llm),
                redirect_stdout(buf),
            ):
                exit_code = cli.main(["--diff-file", str(diff_path)])

            self.assertEqual(exit_code, 0)
            self.assertIn("Clean implementation.", buf.getvalue())
        finally:
            diff_path.unlink(missing_ok=True)

    def test_invalid_repo_and_pr_rejected(self):
        with self.assertRaises(SystemExit):
            cli.parse_args(["--repo", "not-a-valid-repo", "--pr", "1"])
        with self.assertRaises(SystemExit):
            cli.parse_args(["--repo", "owner/repo", "--pr", "0"])

    def test_oversized_diff_file_rejected(self):
        with tempfile.NamedTemporaryFile("w", suffix=".diff", delete=False) as tmp:
            tmp.write("x" * (cli.MAX_DIFF_FILE_BYTES + 1))
            diff_path = Path(tmp.name)

        mock_llm = AsyncMock()
        try:
            with patch("ai_code_reviewer.cli.create_llm_client", return_value=mock_llm):
                exit_code = cli.main(["--diff-file", str(diff_path)])
            self.assertEqual(exit_code, 1)
            mock_llm.generate.assert_not_called()
        finally:
            diff_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
