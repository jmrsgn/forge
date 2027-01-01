"""Errors raised when technical tradeoff analysis cannot be safely incorporated."""


class TradeoffAnalysisError(ValueError):
    """The analysis is invalid or inconsistent with its knowledge draft."""
