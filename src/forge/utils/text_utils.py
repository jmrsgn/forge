"""Shared text validation and normalization utilities."""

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
