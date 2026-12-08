"""GapBench: fictional bank policies with planted gaps, answer keys, and the harness that
scores Layer 1 runs against them. See docs/design/gapbench.md."""

from .cases import list_cases, load_case, prepare
from .score import format_report, load_thresholds, score
from .verify import verify

__all__ = [
    "format_report",
    "list_cases",
    "load_case",
    "load_thresholds",
    "prepare",
    "score",
    "verify",
]
