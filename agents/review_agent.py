from pathlib import Path
from typing import Iterable

from services.github_service import PRFileDiff
from services.llm_service import LLMClient, LocalLLM

DEFAULT_PROMPT_PATH = Path(__file__).resolve().parent.parent / "prompts" / "review_prompt.txt"

FALLBACK_PROMPT = """You are a senior software engineer reviewing a GitHub Pull Request.

Analyze the following code diff and provide concise, actionable feedback.
Focus on bugs, security risks, performance, and code quality.

GitHub Diff:
{diff}
"""


class CodeReviewAgent:
    """Agent that builds prompts from diffs and generates code reviews via an LLM."""

    def __init__(
        self,
        llm: LLMClient | None = None,
        prompt_path: Path | str | None = None,
        max_chars_per_chunk: int = 12000,
    ):
        self.llm = llm or LocalLLM()
        self.prompt_template = self._load_prompt_template(prompt_path)
        self.max_chars_per_chunk = max_chars_per_chunk

    @staticmethod
    def _load_prompt_template(prompt_path: Path | str | None) -> str:
        path = Path(prompt_path) if prompt_path else DEFAULT_PROMPT_PATH
        if path.is_file():
            return path.read_text(encoding="utf-8")
        return FALLBACK_PROMPT

    def build_prompt(self, diff: str) -> str:
        """Format the review prompt template with the given diff."""
        if "{diff}" in self.prompt_template:
            return self.prompt_template.format(diff=diff)
        if "{code}" in self.prompt_template:
            return self.prompt_template.format(code=diff)
        return f"{self.prompt_template}\n\n{diff}"

    async def review_diff(self, diff: str) -> str:
        """Review a raw diff string."""
        if not diff or not diff.strip():
            return "No reviewable code changes found."
        prompt = self.build_prompt(diff)
        return await self.llm.generate(prompt)

    def _chunk_files(self, files: Iterable[PRFileDiff]) -> list[str]:
        """Group file diffs into chunks that fit within max_chars_per_chunk."""
        chunks: list[str] = []
        current_parts: list[str] = []
        current_len = 0

        for file in files:
            section = f"File: {file.filename} ({file.status})\n{file.patch}"
            if len(section) > self.max_chars_per_chunk:
                if current_parts:
                    chunks.append("\n\n".join(current_parts))
                    current_parts = []
                    current_len = 0
                truncated = section[: self.max_chars_per_chunk] + "\n... [diff truncated]"
                chunks.append(truncated)
                continue

            if current_parts and current_len + len(section) + 2 > self.max_chars_per_chunk:
                chunks.append("\n\n".join(current_parts))
                current_parts = [section]
                current_len = len(section)
            else:
                current_parts.append(section)
                current_len += len(section) + (2 if len(current_parts) > 1 else 0)

        if current_parts:
            chunks.append("\n\n".join(current_parts))
        return chunks

    async def review_files(self, files: list[PRFileDiff]) -> str:
        """Review a list of PRFileDiff objects, chunking if the PR is large."""
        if not files:
            return "No reviewable code changes found."

        chunks = self._chunk_files(files)
        if len(chunks) == 1:
            return await self.review_diff(chunks[0])

        reviews: list[str] = []
        for idx, chunk in enumerate(chunks, start=1):
            review = await self.review_diff(chunk)
            reviews.append(f"## Batch {idx}/{len(chunks)}\n\n{review}")
        return "\n\n---\n\n".join(reviews)
