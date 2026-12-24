import os
from typing import Protocol
from urllib.parse import urlparse

import httpx

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

_LOCAL_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})
_MAX_ERROR_BODY_CHARS = 500


def _truncate_error(text: str, limit: int = _MAX_ERROR_BODY_CHARS) -> str:
    if len(text) <= limit:
        return text
    return text[:limit] + "... [truncated]"


def _validate_endpoint_url(url: str, *, require_https_remote: bool = False) -> str:
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(
            f"Invalid LLM endpoint URL '{url}'. Must start with http:// or https://."
        )
    if (
        require_https_remote
        and parsed.scheme == "http"
        and parsed.hostname.lower() not in _LOCAL_HOSTS
    ):
        raise ValueError(
            f"Insecure OpenAI-compatible URL '{url}'. "
            "Use https:// for remote hosts (http:// is only allowed for localhost)."
        )
    return url


class LLMClient(Protocol):
    """Protocol for async LLM text generation clients."""

    async def generate(self, prompt: str, system_prompt: str | None = None) -> str: ...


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
        raw_url = url or os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
        self.url = _validate_endpoint_url(raw_url, require_https_remote=False)
        self.model = model or os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
        self.timeout = timeout

    async def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        payload: dict[str, object] = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0},
        }
        if system_prompt:
            payload["system"] = system_prompt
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
                f"Ollama returned HTTP {exc.response.status_code}: "
                f"{_truncate_error(exc.response.text)}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMServiceError(f"Ollama request failed: {exc}") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMServiceError("Ollama returned non-JSON response.") from exc

        if not isinstance(data, dict) or "response" not in data:
            error_detail = data.get("error", str(data)) if isinstance(data, dict) else str(data)
            raise LLMServiceError(f"Unexpected Ollama response: {_truncate_error(str(error_detail))}")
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
        raw_base_url = (
            base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
        ).rstrip("/")
        self.base_url = _validate_endpoint_url(raw_base_url, require_https_remote=True)
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.timeout = timeout

    async def generate(self, prompt: str, system_prompt: str | None = None) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise LLMServiceError(
                f"OpenAI-compatible API returned HTTP {exc.response.status_code}: "
                f"{_truncate_error(exc.response.text)}"
            ) from exc
        except httpx.HTTPError as exc:
            raise LLMServiceError(f"LLM API request failed: {exc}") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise LLMServiceError("LLM API returned non-JSON response.") from exc

        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMServiceError(
                f"Unexpected API response: {_truncate_error(str(data))}"
            ) from exc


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
