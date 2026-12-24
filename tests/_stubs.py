"""Shared test helpers so unit tests run both with and without third-party deps installed."""

import sys
import types
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent.parent / "src"


def ensure_test_dependencies() -> None:
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))
    try:
        import httpx  # noqa: F401
    except ModuleNotFoundError:
        httpx_mod = types.ModuleType("httpx")

        class HTTPError(Exception):
            pass

        class ConnectError(HTTPError):
            pass

        class HTTPStatusError(HTTPError):
            def __init__(self, message: str, request=None, response=None):
                super().__init__(message)
                self.request = request
                self.response = response

        class AsyncClient:
            def __init__(self, *args, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def post(self, *args, **kwargs):
                raise NotImplementedError("Mock AsyncClient.post in tests")

        httpx_mod.HTTPError = HTTPError
        httpx_mod.ConnectError = ConnectError
        httpx_mod.HTTPStatusError = HTTPStatusError
        httpx_mod.AsyncClient = AsyncClient
        sys.modules["httpx"] = httpx_mod

    try:
        import github  # noqa: F401
    except ModuleNotFoundError:
        github_mod = types.ModuleType("github")

        class GithubException(Exception):
            pass

        class Github:
            def __init__(self, *args, **kwargs):
                pass

            def get_repo(self, *args, **kwargs):
                raise NotImplementedError("Mock Github.get_repo in tests")

        github_mod.Github = Github
        github_mod.GithubException = GithubException
        sys.modules["github"] = github_mod
