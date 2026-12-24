"""Allow running the package via `python -m ai_code_reviewer`."""

from ai_code_reviewer.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
