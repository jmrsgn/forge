"""Errors raised when approved discovery cannot initialize project knowledge."""


class KnowledgeHandoffError(ValueError):
    """The supplied discovery state cannot authorize a knowledge draft."""
