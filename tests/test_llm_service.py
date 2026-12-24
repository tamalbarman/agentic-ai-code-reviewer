import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from tests._stubs import ensure_test_dependencies

ensure_test_dependencies()

import httpx  # noqa: E402
from ai_code_reviewer.services.llm_service import (  # noqa: E402
    LLMServiceError,
    LocalLLM,
    OpenAICompatibleLLM,
    create_llm_client,
)


class TestLLMService(unittest.IsolatedAsyncioTestCase):
    async def test_local_llm_success(self):
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {"response": "Looks good"}

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = False

        with patch("ai_code_reviewer.services.llm_service.httpx.AsyncClient", return_value=mock_client):
            llm = LocalLLM(model="llama3.2:3b", url="http://localhost:11434/api/generate")
            result = await llm.generate("Review this")

        self.assertEqual(result, "Looks good")

    async def test_local_llm_connect_error_raises_service_error(self):
        mock_client = AsyncMock()
        mock_client.post.side_effect = httpx.ConnectError("Connection refused")
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = False

        with patch("ai_code_reviewer.services.llm_service.httpx.AsyncClient", return_value=mock_client):
            llm = LocalLLM()
            with self.assertRaises(LLMServiceError):
                await llm.generate("Review this")

    async def test_openai_llm_success(self):
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "No bugs found."}}]
        }

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = False

        with patch("ai_code_reviewer.services.llm_service.httpx.AsyncClient", return_value=mock_client):
            llm = OpenAICompatibleLLM(api_key="sk-test", model="gpt-4o-mini")
            result = await llm.generate("Review this")

        self.assertEqual(result, "No bugs found.")

    def test_create_llm_client_factory(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=False):
            self.assertIsInstance(create_llm_client("ollama"), LocalLLM)
            self.assertIsInstance(create_llm_client("openai"), OpenAICompatibleLLM)
            with self.assertRaises(ValueError):
                create_llm_client("unknown")

    def test_openai_rejects_insecure_remote_http_url(self):
        with self.assertRaises(ValueError):
            OpenAICompatibleLLM(
                api_key="sk-test",
                base_url="http://example.com/v1",
            )

    def test_openai_allows_localhost_http_url(self):
        llm = OpenAICompatibleLLM(
            api_key="sk-test",
            base_url="http://localhost:8000/v1",
        )
        self.assertEqual(llm.base_url, "http://localhost:8000/v1")

    async def test_local_llm_sends_system_prompt_and_handles_non_json(self):
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.side_effect = ValueError("not json")

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = False

        with patch("ai_code_reviewer.services.llm_service.httpx.AsyncClient", return_value=mock_client):
            llm = LocalLLM()
            with self.assertRaises(LLMServiceError):
                await llm.generate("user diff", system_prompt="sys rules")

        sent_payload = mock_client.post.call_args.kwargs["json"]
        self.assertEqual(sent_payload["system"], "sys rules")
        self.assertEqual(sent_payload["prompt"], "user diff")

    async def test_openai_llm_sends_system_message(self):
        mock_response = MagicMock()
        mock_response.raise_for_status = MagicMock()
        mock_response.json.return_value = {
            "choices": [{"message": {"content": "Clean."}}]
        }

        mock_client = AsyncMock()
        mock_client.post.return_value = mock_response
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = False

        with patch("ai_code_reviewer.services.llm_service.httpx.AsyncClient", return_value=mock_client):
            llm = OpenAICompatibleLLM(api_key="sk-test", model="gpt-4o-mini")
            result = await llm.generate("diff body", system_prompt="guard rules")

        self.assertEqual(result, "Clean.")
        sent_messages = mock_client.post.call_args.kwargs["json"]["messages"]
        self.assertEqual(sent_messages[0], {"role": "system", "content": "guard rules"})
        self.assertEqual(sent_messages[1], {"role": "user", "content": "diff body"})


if __name__ == "__main__":
    unittest.main()
