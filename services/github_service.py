import os
from dataclasses import dataclass
from pathlib import PurePosixPath

from github import Github

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

DEFAULT_IGNORED_FILENAMES = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "poetry.lock",
        "Cargo.lock",
        "Gemfile.lock",
        "composer.lock",
    }
)

DEFAULT_IGNORED_EXTENSIONS = frozenset(
    {
        ".min.js",
        ".min.css",
        ".map",
        ".svg",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".ico",
        ".pdf",
        ".woff",
        ".woff2",
        ".ttf",
        ".eot",
        ".lock",
    }
)


@dataclass(frozen=True)
class PRFileDiff:
    """Represents a single changed file's patch in a GitHub Pull Request."""

    filename: str
    status: str
    patch: str


def should_ignore_file(filename: str) -> bool:
    """Return True for lockfiles, minified bundles, and binary asset extensions."""
    path = PurePosixPath(filename)
    if path.name in DEFAULT_IGNORED_FILENAMES:
        return True
    lowered = path.name.lower()
    return any(lowered.endswith(ext) for ext in DEFAULT_IGNORED_EXTENSIONS)


class GitHubService:
    """Wrapper around PyGithub for reading PR diffs and posting review comments."""

    def __init__(self, token: str | None = None):
        resolved_token = token or os.getenv("GITHUB_TOKEN")
        if not resolved_token:
            raise ValueError("GITHUB_TOKEN is not set. Export it or add it to .env.")
        self.github = Github(resolved_token)

    def get_pull_request_files(
        self,
        repo_name: str,
        pr_number: int,
        ignore_generated: bool = True,
    ) -> list[PRFileDiff]:
        """Fetch changed files with non-empty patches from a Pull Request."""
        repo = self.github.get_repo(repo_name)
        pr = repo.get_pull(pr_number)

        result: list[PRFileDiff] = []
        for file in pr.get_files():
            if not file.patch:
                continue
            if ignore_generated and should_ignore_file(file.filename):
                continue
            result.append(
                PRFileDiff(
                    filename=file.filename,
                    status=getattr(file, "status", "modified"),
                    patch=file.patch,
                )
            )
        return result

    def get_pull_request_diff(
        self,
        repo_name: str,
        pr_number: int,
        ignore_generated: bool = True,
    ) -> str:
        """Return a combined diff string for all reviewable files in a PR."""
        files = self.get_pull_request_files(
            repo_name, pr_number, ignore_generated=ignore_generated
        )
        sections = [
            f"File: {f.filename} ({f.status})\n{f.patch}" for f in files
        ]
        return "\n\n".join(sections)

    def comment_on_pr(self, repo_name: str, pr_number: int, comment: str) -> None:
        """Post a markdown review comment on the Pull Request."""
        repo = self.github.get_repo(repo_name)
        pr = repo.get_pull(pr_number)
        pr.create_issue_comment(comment)
