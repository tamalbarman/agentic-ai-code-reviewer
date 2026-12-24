import unittest
from unittest.mock import AsyncMock

from tests._stubs import ensure_test_dependencies

ensure_test_dependencies()

from ai_code_reviewer.agents.review_agent import CodeReviewAgent  # noqa: E402
from ai_code_reviewer.services.github_service import PRFileDiff  # noqa: E402


class TestCodeReviewAgent(unittest.IsolatedAsyncioTestCase):
    async def test_empty_diff_returns_message_without_calling_llm(self):
        mock_llm = AsyncMock()
        agent = CodeReviewAgent(llm=mock_llm)

        result = await agent.review_diff("   ")

        self.assertEqual(result, "No reviewable code changes found.")
        mock_llm.generate.assert_not_called()

    async def test_review_diff_separates_system_prompt_and_guards_diff(self):
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = "### Summary\nLooks clean."
        agent = CodeReviewAgent(llm=mock_llm)

        result = await agent.review_diff("+x = 1\n+api_key = 'verysecretkey12345'")

        self.assertIn("Looks clean.", result)
        sent_user_prompt = mock_llm.generate.call_args.args[0]
        sent_system_prompt = mock_llm.generate.call_args.kwargs["system_prompt"]
        self.assertIn("<pr_diff>", sent_user_prompt)
        self.assertIn("+x = 1", sent_user_prompt)
        self.assertNotIn("verysecretkey12345", sent_user_prompt)
        self.assertIn("[REDACTED_SECRET]", sent_user_prompt)
        self.assertIn("Bugs & Edge Cases", sent_system_prompt)
        self.assertIn("untrusted repository data", sent_system_prompt)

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

    async def test_review_files_respects_max_chunks_limit(self):
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = "Batch review"
        agent = CodeReviewAgent(llm=mock_llm, max_chars_per_chunk=40, max_chunks=2)

        files = [
            PRFileDiff(filename="a.py", status="modified", patch="+" + "a" * 20),
            PRFileDiff(filename="b.py", status="modified", patch="+" + "b" * 20),
            PRFileDiff(filename="c.py", status="modified", patch="+" + "c" * 20),
        ]

        result = await agent.review_files(files)

        self.assertEqual(mock_llm.generate.call_count, 2)
        self.assertIn("skipped", result)
        self.assertIn("max_chunks=2", result)

    async def test_review_files_withholds_sensitive_file_contents(self):
        mock_llm = AsyncMock()
        mock_llm.generate.return_value = "### Security Risks\nDo not commit .env."
        agent = CodeReviewAgent(llm=mock_llm)

        files = [
            PRFileDiff(filename=".env", status="added", patch="+DB_PASS=supersecret999"),
        ]

        await agent.review_files(files)

        sent_user_prompt = mock_llm.generate.call_args.args[0]
        self.assertNotIn("supersecret999", sent_user_prompt)
        self.assertIn("sensitive file detected", sent_user_prompt)


if __name__ == "__main__":
    unittest.main()
