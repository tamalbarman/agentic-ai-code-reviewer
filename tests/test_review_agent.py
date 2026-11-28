import unittest
from unittest.mock import AsyncMock

from tests._stubs import ensure_test_dependencies

ensure_test_dependencies()

from agents.review_agent import CodeReviewAgent  # noqa: E402
from services.github_service import PRFileDiff  # noqa: E402


class TestCodeReviewAgent(unittest.IsolatedAsyncioTestCase):
    async def test_empty_diff_returns_message_without_calling_llm(self):
        mock_llm = AsyncMock()
        agent = CodeReviewAgent(llm=mock_llm)

        result = await agent.review_diff("   ")

        self.assertEqual(result, "No reviewable code changes found.")
        mock_llm.generate.assert_not_called()

    async def test_review_diff_uses_prompt_template(self):
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = "### Summary\nLooks clean."
        agent = CodeReviewAgent(llm=mock_llm)

        result = await agent.review_diff("+x = 1")

        self.assertIn("Looks clean.", result)
        sent_prompt = mock_llm.generate.call_args[0][0]
        self.assertIn("+x = 1", sent_prompt)
        self.assertIn("Bugs & Edge Cases", sent_prompt)

    async def test_review_files_chunks_large_prs(self):
        mock_llm = AsyncMock()
        mock_llm.generate.side_effect = ["Review 1", "Review 2"]
        agent = CodeReviewAgent(llm=mock_llm, max_chars_per_chunk=60)

        files = [
            PRFileDiff(filename="a.py", status="modified", patch="+" + "a" * 30),
            PRFileDiff(filename="b.py", status="modified", patch="+" + "b" * 30),
        ]

        result = await agent.review_files(files)

        self.assertEqual(mock_llm.generate.call_count, 2)
        self.assertIn("Batch 1/2", result)
        self.assertIn("Batch 2/2", result)


if __name__ == "__main__":
    unittest.main()
