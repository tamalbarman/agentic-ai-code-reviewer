import os
from typing import Protocol

import httpx

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


class LLMClient(Protocol):
    """Protocol for async LLM text generation clients."""

    async def generate(self, prompt: str) -> str: ...


class LLMServiceError(RuntimeError):
    """Raised when an LLM provider fails to return a valid response."""


class LocalLLM:
    """Async client for a local Ollama server."""

    def __init__(
        self,
        model: str | None = None,
        url: str | None = None,
        timeout: float = 120.0,
    ):
        self.url = url or os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
        self.timeout = timeout

    async def generate(self, prompt: str) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0},
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(self.url, json=payload)
                response.raise_for_status()
        except httpx.ConnectError as exc:
            raise LLMServiceError(
                f"Could not connect to Ollama at {self.url}. "
                "Ensure Ollama is running (`ollama serve`)."
            ) from exc
        except httpx.HTTPStatusError as exc:
            raise LLMServiceError(
                f"Ollama returned HTTP {exc.response.status_code}: {exc.response.text}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMServiceError(f"Ollama request failed: {exc}") from exc

        data = response.json()
        if "response" not in data:
            error_detail = data.get("error", str(data))
            raise LLMServiceError(f"Unexpected Ollama response: {error_detail}")
        return data["response"]


class OpenAICompatibleLLM:
    """Async client for OpenAI-compatible chat completions APIs."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: float = 120.0,
    ):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY", "")
        if not self.api_key:
            raise LLMServiceError("OPENAI_API_KEY is not set.")
        self.base_url = (
            base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        ).rstrip("/")
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.timeout = timeout

    async def generate(self, prompt: str) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise LLMServiceError(
                f"OpenAI-compatible API returned HTTP {exc.response.status_code}: "
                f"{exc.response.text}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMServiceError(f"LLM API request failed: {exc}") from exc

        data = response.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMServiceError(f"Unexpected API response: {data}") from exc


def create_llm_client(
    provider: str | None = None,
    model: str | None = None,
) -> LLMClient:
    """Create an LLM client from explicit arguments or environment variables."""
    selected = (provider or os.getenv("LLM_PROVIDER", "ollama")).strip().lower()
    if selected == "ollama":
        return LocalLLM(model=model)
    if selected == "openai":
        return OpenAICompatibleLLM(model=model)
    raise ValueError(f"Unsupported LLM provider '{selected}'. Use 'ollama' or 'openai'.")
