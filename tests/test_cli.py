import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import AsyncMock, patch

from tests._stubs import ensure_test_dependencies

ensure_test_dependencies()

import main  # noqa: E402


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
                patch("main.create_llm_client", return_value=mock_llm),
                redirect_stdout(buf),
            ):
                exit_code = main.main(["--diff-file", str(diff_path)])

            self.assertEqual(exit_code, 0)
            self.assertIn("Clean implementation.", buf.getvalue())
        finally:
            diff_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
