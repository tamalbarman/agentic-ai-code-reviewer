import argparse
import asyncio
import re
import sys
from pathlib import Path

from github import GithubException

from ai_code_reviewer.agents.review_agent import CodeReviewAgent
from ai_code_reviewer.security import sanitize_review_output
from ai_code_reviewer.services.github_service import GitHubService
from ai_code_reviewer.services.llm_service import LLMServiceError, create_llm_client

_REPO_PATTERN = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")
MAX_DIFF_FILE_BYTES = 2 * 1024 * 1024  # 2 MiB safety limit for local diff files.


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse and validate CLI arguments."""
    parser = argparse.ArgumentParser(
        description="AI Code Review Agent for GitHub Pull Requests."
    )
    source_group = parser.add_mutually_exclusive_group(required=True)
    source_group.add_argument(
        "--repo",
        help="GitHub repository in OWNER/REPO format (requires --pr).",
    )
    source_group.add_argument(
        "--diff-file",
        type=Path,
        help="Path to a local diff file to review offline.",
    )
    parser.add_argument(
        "--pr",
        type=int,
        help="Pull Request number to review (required with --repo).",
    )
    parser.add_argument(
        "--provider",
        choices=["ollama", "openai"],
        default=None,
        help="LLM provider (defaults to LLM_PROVIDER env var or 'ollama').",
    )
    parser.add_argument(
        "--model",
        default=None,
        help="Model name override (e.g. 'qwen2.5:3b' or 'gpt-4o-mini').",
    )
    parser.add_argument(
        "--post",
        action="store_true",
        help="Post the generated review as a comment on the GitHub PR.",
    )
    parser.add_argument(
        "--include-ignored",
        action="store_true",
        help="Include lockfiles and minified files that are normally skipped.",
    )
    args = parser.parse_args(argv)
    if args.repo:
        if not _REPO_PATTERN.match(args.repo):
            parser.error("--repo must be in OWNER/REPO format")
        if args.pr is None:
            parser.error("--pr is required when using --repo")
        if args.pr <= 0:
            parser.error("--pr must be a positive integer")
    if args.post and not args.repo:
        parser.error("--post can only be used with --repo and --pr")
    return args


async def run_review(args: argparse.Namespace) -> int:
    """Execute the code review for either a local diff file or a GitHub PR."""
    llm = create_llm_client(provider=args.provider, model=args.model)
    agent = CodeReviewAgent(llm=llm)

    if args.diff_file:
        if not args.diff_file.is_file():
            print(f"Error: diff file not found: {args.diff_file}", file=sys.stderr)
            return 1
        file_size = args.diff_file.stat().st_size
        if file_size > MAX_DIFF_FILE_BYTES:
            print(
                f"Error: diff file exceeds {MAX_DIFF_FILE_BYTES} bytes limit "
                f"({file_size} bytes).",
                file=sys.stderr,
            )
            return 1
        diff_text = args.diff_file.read_text(encoding="utf-8")
        review = await agent.review_diff(diff_text)
        print(review)
        return 0

    github = GitHubService()
    files = github.get_pull_request_files(
        args.repo,
        args.pr,
        ignore_generated=not args.include_ignored,
    )
    review = await agent.review_files(files)
    formatted_review = sanitize_review_output(f"## 🤖 AI Code Review\n\n{review}")
    print(formatted_review)

    if args.post:
        github.comment_on_pr(args.repo, args.pr, formatted_review)
        print(f"\nPosted review to {args.repo} PR #{args.pr}.")

    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint."""
    args = parse_args(argv)
    try:
        return asyncio.run(run_review(args))
    except (ValueError, LLMServiceError, GithubException) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
