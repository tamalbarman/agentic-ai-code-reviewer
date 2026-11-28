import os
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from tests._stubs import ensure_test_dependencies

ensure_test_dependencies()

import httpx  # noqa: E402
from services.llm_service import (  # noqa: E402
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

        with patch("services.llm_service.httpx.AsyncClient", return_value=mock_client):
            llm = LocalLLM(model="llama3.2:3b", url="http://localhost:11434/api/generate")
            result = await llm.generate("Review this")

        self.assertEqual(result, "Looks good")

    async def test_local_llm_connect_error_raises_service_error(self):
        mock_client = AsyncMock()
        mock_client.post.side_effect = httpx.ConnectError("Connection refused")
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = False

        with patch("services.llm_service.httpx.AsyncClient", return_value=mock_client):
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

        with patch("services.llm_service.httpx.AsyncClient", return_value=mock_client):
            llm = OpenAICompatibleLLM(api_key="sk-test", model="gpt-4o-mini")
            result = await llm.generate("Review this")

        self.assertEqual(result, "No bugs found.")

    def test_create_llm_client_factory(self):
        with patch.dict(os.environ, {"OPENAI_API_KEY": "sk-test"}, clear=False):
            self.assertIsInstance(create_llm_client("ollama"), LocalLLM)
            self.assertIsInstance(create_llm_client("openai"), OpenAICompatibleLLM)
            with self.assertRaises(ValueError):
                create_llm_client("unknown")


if __name__ == "__main__":
    unittest.main()
