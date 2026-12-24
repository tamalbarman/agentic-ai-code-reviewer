"""Security helpers for prompt guarding, secret redaction, and output sanitization."""

import re
from pathlib import PurePosixPath

MAX_GITHUB_COMMENT_CHARS = 65_000  # Leave headroom under GitHub's 65,536-char limit.
DIFF_TAG = "pr_diff"

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "private_key",
        re.compile(
            r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----.*?-----END (?:[A-Z0-9 ]+ )?PRIVATE KEY-----",
            re.DOTALL,
        ),
    ),
    ("openai_key", re.compile(r"\bsk-(?:proj-|ant-|live-|test-)?[A-Za-z0-9_-]{20,}\b")),
    ("github_pat_classic", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("github_pat_fine", re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b")),
    ("aws_access_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("slack_token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("google_api_key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
    (
        "bearer_token",
        re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[A-Za-z0-9._~+/=-]{16,}"),
    ),
    (
        "generic_assignment",
        re.compile(
            r"""(?i)((?:api[_-]?key|secret|token|password|passwd|client[_-]?secret)["']?\s*[:=]\s*["'])[^"'\s]{8,}(["'])"""
        ),
    ),
)

_SENSITIVE_FILENAMES = frozenset(
    {
        ".env",
        "id_rsa",
        "id_dsa",
        "id_ecdsa",
        "id_ed25519",
        "credentials.json",
        "service-account.json",
        ".pypirc",
        ".npmrc",
        ".netrc",
    }
)

_SENSITIVE_EXTENSIONS = frozenset(
    {
        ".pem",
        ".key",
        ".p12",
        ".pfx",
        ".keystore",
        ".jks",
    }
)

# Dangerous HTML blocks (tag + inner content) and standalone tags outside fenced code.
_UNSAFE_HTML_BLOCK_RE = re.compile(
    r"<\s*(script|iframe|object|embed|style)\b[^>]*>.*?<\s*/\s*\1\s*>",
    re.IGNORECASE | re.DOTALL,
)
_UNSAFE_HTML_TAG_RE = re.compile(
    r"<\s*/?\s*(?:script|iframe|object|embed|form|style|link|meta|base)\b[^>]*>",
    re.IGNORECASE,
)

# Split markdown into fenced code blocks vs. prose so code examples stay intact.
_FENCED_CODE_RE = re.compile(r"(```.*?```)", re.DOTALL)


def is_sensitive_file(filename: str) -> bool:
    """Return True if a filename typically stores secrets or credentials."""
    name = PurePosixPath(filename).name.lower()
    if name in _SENSITIVE_FILENAMES:
        return True
    if name.startswith(".env.") and name != ".env.example":
        return True
    return any(name.endswith(ext) for ext in _SENSITIVE_EXTENSIONS)


def redact_secrets(text: str) -> tuple[str, int]:
    """Replace likely secret values with `[REDACTED_SECRET]`.

    Returns the redacted text and the total number of replacements made.
    """
    redacted = text
    total = 0

    for name, pattern in _SECRET_PATTERNS:
        if name == "bearer_token":
            redacted, count = pattern.subn(r"\1[REDACTED_SECRET]", redacted)
        elif name == "generic_assignment":
            redacted, count = pattern.subn(r"\1[REDACTED_SECRET]\2", redacted)
        else:
            redacted, count = pattern.subn("[REDACTED_SECRET]", redacted)
        total += count

    return redacted, total


def wrap_untrusted_diff(diff: str, tag: str = DIFF_TAG) -> str:
    """Wrap untrusted diff text in XML-like delimiters, escaping any closing tags."""
    safe_diff = re.sub(
        rf"<\s*/?\s*{re.escape(tag)}\b[^>]*>",
        f"[{tag}_tag_escaped]",
        diff,
        flags=re.IGNORECASE,
    )
    return f"<{tag}>\n{safe_diff}\n</{tag}>"


def sanitize_review_output(
    text: str,
    max_chars: int = MAX_GITHUB_COMMENT_CHARS,
) -> str:
    """Neutralize unsafe raw HTML outside fenced code blocks and enforce max length."""
    parts = _FENCED_CODE_RE.split(text)
    cleaned_parts: list[str] = []
    for idx, part in enumerate(parts):
        # Odd indices are fenced code blocks captured by the regex group.
        if idx % 2 == 1:
            cleaned_parts.append(part)
        else:
            prose = _UNSAFE_HTML_BLOCK_RE.sub("", part)
            cleaned_parts.append(_UNSAFE_HTML_TAG_RE.sub("", prose))

    cleaned = "".join(cleaned_parts).strip()
    if len(cleaned) > max_chars:
        suffix = "\n\n... [review truncated to fit GitHub comment size limit]"
        cleaned = cleaned[: max_chars - len(suffix)].rstrip() + suffix
    return cleaned
