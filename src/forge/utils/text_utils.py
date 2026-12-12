"""Shared text validation, normalization, and escaping utilities."""

from html import escape
from typing import Annotated

from pydantic import AfterValidator


def _nonblank(value: str) -> str:
    """Reject blank text without changing the supplied wording."""

    if not value.strip():
        raise ValueError("Text must not be blank")
    return value


NonBlankText = Annotated[str, AfterValidator(_nonblank)]


def normalize_text(value: str) -> str:
    """Normalize case and whitespace for comparison without changing stored text."""

    return " ".join(value.casefold().split())


def escape_inline_markdown(value: str) -> str:
    """Escape text for an inline Markdown context without changing its wording."""

    escaped = escape(value, quote=False).replace("\\", "\\\\")
    for marker in ("`", "*", "_", "[", "]", "#", "|", "!"):
        escaped = escaped.replace(marker, f"\\{marker}")

    return escaped.replace("\r\n", "<br>").replace("\n", "<br>").replace("\r", "<br>")
