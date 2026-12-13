"""Errors raised when an architecture proposal cannot be safely incorporated."""


class ArchitectureGenerationError(ValueError):
    """The proposed architecture is invalid or inconsistent with its source draft."""
