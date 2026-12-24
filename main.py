"""Backward-compatible CLI entrypoint for running `python main.py` directly."""

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_code_reviewer.cli import main, parse_args, run_review  # noqa: E402

__all__ = ["main", "parse_args", "run_review"]

if __name__ == "__main__":
    raise SystemExit(main())
