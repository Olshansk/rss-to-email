"""Stable HN worker codes and safe per-story diagnostic categories."""

from enum import IntEnum, StrEnum


class SourceCode(IntEnum):
    """Worker exit codes. Preserve the original 20-24 assignments."""

    HTTP = 20
    OVERSIZED = 21
    ENCODING = 22
    CONVERSION = 23
    REDIRECT = 24
    DENIED = 25
    RATE_LIMITED = 26
    UNSUPPORTED = 27
    ACCESS_MARKER = 28
    NOISY = 29
    EMPTY = 30
    TOO_SHORT = 31
    DESTINATION = 32
    DNS = 33
    TIMEOUT = 34
    NETWORK = 35
    WORKER = 36


class Evidence(StrEnum):
    DATE = "reporting_date"
    QUOTE = "quotation"
    NUMBER = "number"
    QUALIFIER = "uncertainty"


class Stage(StrEnum):
    SOURCE = "source"
    PROVIDER = "provider"
    QUALITY = "quality"
    SUCCESS = "success"
    SKIPPED = "skipped"


def classify(report: dict) -> tuple[Stage, str]:
    """Keep existing outcome fields while grouping each story exactly once."""
    outcome = report["outcome"]
    if outcome in ("accepted", "source_only"):
        return Stage.SUCCESS, outcome
    if outcome in ("cached", "budget_exhausted", "model_unavailable", "missing_key"):
        return Stage.SKIPPED, outcome
    if outcome.startswith(("source_", "extraction_")):
        return Stage.SOURCE, outcome.removeprefix("source_")
    if outcome in ("format_rejected", "evidence_rejected", "abstained"):
        return Stage.QUALITY, report.get("evidence", outcome)
    if report.get("http_status") == 429:
        return Stage.PROVIDER, "rate_limited"
    if outcome == "finish_rejected":
        finish = report["finish_reason"]
        return Stage.PROVIDER, "truncated" if finish == "length" else "finish_" + finish
    return Stage.PROVIDER, outcome
