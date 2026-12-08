"""Urgency and tiers for the change-mode review queue (design doc, section 5; G-011).

Plain code, not a model judgement. The harness uses it to show the queue a run would produce
and to compare it with the queue the answer key implies. Layer 1 should import the same
functions rather than re-implement them, so the benchmark tests the rules that run in use.
"""

from __future__ import annotations

from datetime import date

from .schema import Severity, Status

RUBRIC_VERSION = "tiers-v1"


def urgency(effective: date | None, as_of: date) -> int:
    """U4 (most urgent) to U1. Unknown dates count as U4: the safe failure is "too early"."""
    if effective is None:
        return 4
    days = (effective - as_of).days
    if days <= 90:
        return 4
    if days <= 180:
        return 3
    if days <= 365:
        return 2
    return 1


def tier(severity: Severity, status: Status) -> int:
    """Tier 1: S4/S3 with a gap. Tier 2: any other gap. Tier 3: still covered.

    An S0 change (a relaxation) cannot create a gap. If the re-check still finds one, that gap
    was already there, so it goes to Tier 2, after every S1 to S2 item (G-032)."""
    if not status.is_gap:
        return 3
    if severity.level >= 3:
        return 1
    return 2


def sort_key(severity: Severity, status: Status, urgency_level: int) -> tuple[int, int, int, int]:
    """Order within the queue: tier, then nearest deadline, then the tie-breaks in the design
    doc (Tier 1: missing before partly covered; Tier 2: higher severity first)."""
    t = tier(severity, status)
    missing_first = 0 if status is Status.MISSING else 1
    return (t, -urgency_level, missing_first if t == 1 else 0, -severity.level if t == 2 else 0)
