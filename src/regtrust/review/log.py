"""The review log: every decision a person makes on a Layer 1 finding (G-013, G-062).

A run file leaves the agent with every finding `pending`. A person then approves, edits or
rejects each one. Decisions are appended, never updated or deleted: the latest decision for a
finding is the one in force, and the earlier ones stay as history. Reports and dashboards read
only findings whose latest decision is `approved` or `edited` (G-054).

Plain code, no AI. The reviewer's name is required, and names that stand for software are
refused, so the agent can never approve its own work.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import duckdb

from ..gapbench.cases import DEFAULT_ROOT, load_case
from ..gapbench.ranking import tier
from ..gapbench.schema import Finding, ReviewState, RunOutput, Severity, Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
    run_id VARCHAR NOT NULL,
    finding_id VARCHAR NOT NULL,
    decision VARCHAR NOT NULL,
    status_after VARCHAR NOT NULL,
    reason_after VARCHAR,
    note VARCHAR,
    reviewer VARCHAR NOT NULL,
    decided_at TIMESTAMP NOT NULL
);
"""

NOT_A_PERSON = {"agent", "claude", "code", "model", "system", "auto", "automatic", "bot"}
DECISIONS = (ReviewState.APPROVED, ReviewState.EDITED, ReviewState.REJECTED)


def load_run(path: Path | str) -> RunOutput:
    return RunOutput.model_validate_json(Path(path).read_text())


@dataclass(frozen=True)
class QueueItem:
    """One finding in the review queue, with the facts a reviewer needs to decide."""

    finding: Finding
    risk: Severity
    tier: int
    decision: ReviewState
    status_after: Status
    reviewer: str | None


def finding_risk(run: RunOutput, root: Path = DEFAULT_ROOT) -> dict[str, Severity]:
    """Risk rating per finding: the change-mode severity, or the register rating in full review."""
    register = load_case(run.case_id, root).obligations
    out: dict[str, Severity] = {}
    for f in run.findings:
        if f.severity is not None:
            out[f.finding_id] = f.severity
        else:
            ob = register.get(f.requirement_id)
            out[f.finding_id] = ob.risk if ob else Severity.S4  # unknown risk sorts first
    return out


class ReviewLog:
    def __init__(self, path: Path | str = ":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.con = duckdb.connect(str(path))
        self.con.execute(SCHEMA)

    def close(self) -> None:
        self.con.close()

    def __enter__(self) -> ReviewLog:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    def decide(
        self,
        run: RunOutput,
        finding_id: str,
        decision: ReviewState | str,
        reviewer: str,
        *,
        status: Status | str | None = None,
        reason: str | None = None,
        note: str | None = None,
        at: datetime | None = None,
    ) -> None:
        """Record one decision. `edited` must change the status or the reason; `rejected` needs a
        note saying why, so a rejection is explainable later."""
        decision = ReviewState(decision)
        if decision not in DECISIONS:
            raise ValueError("decision must be approved, edited or rejected")
        name = reviewer.strip()
        if not name or name.lower() in NOT_A_PERSON:
            raise ValueError("a decision needs the name of the person who made it (G-013)")
        finding = next((f for f in run.findings if f.finding_id == finding_id), None)
        if finding is None:
            raise ValueError(f"{finding_id}: not a finding in run {run.run_id}")
        new_status = Status(status) if status is not None else finding.status
        if decision is ReviewState.EDITED and new_status == finding.status and not reason:
            raise ValueError("an edit must change the status or the reason")
        if decision is ReviewState.REJECTED and not (note and note.strip()):
            raise ValueError("a rejection needs a note saying why")
        if decision is not ReviewState.EDITED and (status is not None or reason):
            raise ValueError("only an edit may change the status or the reason")
        self.con.execute(
            "INSERT INTO reviews VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            [
                run.run_id,
                finding_id,
                decision.value,
                new_status.value,
                reason or finding.reason,
                note,
                name,
                at or datetime.now(UTC).replace(tzinfo=None),
            ],
        )

    def latest(self, run_id: str) -> dict[str, tuple[ReviewState, Status, str, str]]:
        """finding_id -> (decision, status, reason, reviewer) for the latest decision of each."""
        rows = self.con.execute(
            """
            SELECT finding_id, decision, status_after, reason_after, reviewer
            FROM (SELECT *, row_number() OVER (PARTITION BY finding_id
                                               ORDER BY decided_at DESC, rowid DESC) AS rn
                  FROM reviews WHERE run_id = ?)
            WHERE rn = 1
            """,
            [run_id],
        ).fetchall()
        return {r[0]: (ReviewState(r[1]), Status(r[2]), r[3], r[4]) for r in rows}

    def history(self, run_id: str, finding_id: str) -> list[tuple]:
        return self.con.execute(
            "SELECT decision, status_after, note, reviewer, decided_at FROM reviews "
            "WHERE run_id = ? AND finding_id = ? ORDER BY decided_at, rowid",
            [run_id, finding_id],
        ).fetchall()

    def queue(self, run: RunOutput, root: Path = DEFAULT_ROOT) -> list[QueueItem]:
        """Every finding, ordered, never filtered (G-012): undecided first, then by tier (S4/S3
        gaps, other gaps, covered), then missing before partly covered, then higher risk."""
        risk = finding_risk(run, root)
        latest = self.latest(run.run_id)
        items = []
        for f in run.findings:
            d, st, _reason, who = latest.get(
                f.finding_id, (ReviewState.PENDING, f.status, "", None)
            )
            items.append(
                QueueItem(f, risk[f.finding_id], tier(risk[f.finding_id], f.status), d, st, who)
            )
        items.sort(
            key=lambda q: (
                q.decision is not ReviewState.PENDING,
                q.tier,
                q.finding.status is not Status.MISSING,
                -q.risk.level,
                q.finding.requirement_id,
            )
        )
        return items
