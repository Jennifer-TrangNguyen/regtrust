"""The regulatory change tracker: one item per changed paragraph, moved through named stages by
named people, with every move appended to a log (G-063).

Stages follow the regulatory change sequence in the plan C design: a change is spotted by the
diff, triaged (does it apply?), assessed for impact, given an approved action plan, implemented,
and closed with evidence. Moves are appended, never updated or deleted; an item's current state
is replayed from its moves, so the log is also the history.

Tiers reuse the GapBench rule (`gapbench.ranking.tier`): Tier 1 is an S4 or S3 gap, Tier 2 any
other gap, Tier 3 no gap. The tier sets how much checking an item gets before it closes:

- Tier 1: needs an approved plan, and the person who closes it must not be the person who
  recorded it as implemented.
- Tier 2: needs an approved plan and evidence. (Quarterly sampling of closures comes later.)
- Tier 3: closes straight after the impact assessment, with a recorded reason.

Plain code, no AI. Every move names a person; names that stand for software are refused.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from enum import StrEnum
from pathlib import Path

import duckdb

from ..gapbench.ranking import tier as tier_for
from ..gapbench.ranking import urgency
from ..gapbench.schema import Severity, Status
from ..pipeline import Store, diff_document
from ..review.log import NOT_A_PERSON


class Stage(StrEnum):
    SPOTTED = "spotted"
    TRIAGED = "triaged"
    ASSESSED = "impact-assessed"
    PLANNED = "plan-approved"
    IMPLEMENTED = "implemented"
    CLOSED = "closed"


# Where a sent-back item returns to: a rejected plan goes back to assessment, and evidence that
# does not hold up sends the item back to its plan.
SEND_BACK = {Stage.PLANNED: Stage.ASSESSED, Stage.IMPLEMENTED: Stage.PLANNED}

ESCALATION_TARGETS = ("senior-management", "risk-committee", "audit-committee")

# Who may record each action, by name. Empty means any named person. Deciding who may move
# which stage is a judgement piece for the project owner (Option C): fill this in, or load it
# from a file, when the roles are settled.
WHO_MAY: dict[str, set[str]] = {}

SCHEMA = """
CREATE TABLE IF NOT EXISTS change_items (
    item_id VARCHAR PRIMARY KEY,
    doc_id VARCHAR NOT NULL,
    from_version VARCHAR NOT NULL,
    to_version VARCHAR NOT NULL,
    number VARCHAR NOT NULL,
    old_number VARCHAR,
    kind VARCHAR NOT NULL,
    word_diff VARCHAR,
    spotted_at TIMESTAMP NOT NULL
);
CREATE TABLE IF NOT EXISTS change_moves (
    item_id VARCHAR NOT NULL,
    action VARCHAR NOT NULL,
    stage_from VARCHAR NOT NULL,
    stage_to VARCHAR NOT NULL,
    actor VARCHAR NOT NULL,
    moved_at TIMESTAMP NOT NULL,
    note VARCHAR,
    applies BOOLEAN,
    effective DATE,
    severity VARCHAR,
    status VARCHAR,
    clauses VARCHAR,
    owner VARCHAR,
    due DATE,
    evidence VARCHAR,
    summary VARCHAR,
    escalated_to VARCHAR
);
"""

MOVE_COLUMNS = (
    "item_id action stage_from stage_to actor moved_at note applies effective severity status "
    "clauses owner due evidence summary escalated_to"
).split()


def _now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


@dataclass
class Move:
    action: str
    stage_from: Stage
    stage_to: Stage
    actor: str
    at: datetime
    note: str | None = None
    applies: bool | None = None
    effective: date | None = None
    severity: Severity | None = None
    status: Status | None = None
    clauses: str | None = None
    owner: str | None = None
    due: date | None = None
    evidence: str | None = None
    summary: str | None = None
    escalated_to: str | None = None

    @property
    def sent_back(self) -> bool:
        return self.action == "send-back"


@dataclass
class Item:
    """One changed paragraph and its state, replayed from its moves."""

    item_id: str
    doc_id: str
    from_version: str
    to_version: str
    number: str
    old_number: str | None
    kind: str
    word_diff: str | None
    spotted_at: datetime
    moves: list[Move] = field(default_factory=list)
    stage: Stage = Stage.SPOTTED
    applies: bool | None = None
    reason: str | None = None
    effective: date | None = None
    severity: Severity | None = None
    status: Status | None = None
    clauses: str | None = None
    owner: str | None = None
    due: date | None = None
    due_revisions: int = 0
    days_extended: int = 0
    implementer: str | None = None
    evidence: str | None = None
    summary: str | None = None
    escalated_to: str | None = None
    closed_at: datetime | None = None

    @property
    def tier(self) -> int | None:
        if self.severity is None or self.status is None:
            return None
        return tier_for(self.severity, self.status)

    @property
    def is_open(self) -> bool:
        return self.stage is not Stage.CLOSED

    def overdue_days(self, as_of: date) -> int:
        if not self.is_open or self.due is None or self.due >= as_of:
            return 0
        return (as_of - self.due).days

    def apply(self, m: Move) -> None:
        self.moves.append(m)
        self.stage = m.stage_to
        if m.applies is not None:
            self.applies = m.applies
        if m.effective is not None:
            self.effective = m.effective
        if m.severity is not None:
            self.severity, self.status = m.severity, m.status
        if m.clauses is not None:
            self.clauses = m.clauses
        if m.owner is not None:
            self.owner = m.owner
        if m.due is not None:
            if self.due is not None and m.action == "revise-due":
                self.due_revisions += 1
                self.days_extended += (m.due - self.due).days
            self.due = m.due
        if m.action == "implement":
            self.implementer, self.evidence = m.actor, m.evidence
        if m.summary is not None:
            self.summary = m.summary
        if m.escalated_to is not None:
            self.escalated_to = m.escalated_to
        if m.stage_to is Stage.CLOSED and m.stage_from is not Stage.CLOSED:
            self.closed_at = m.at
            self.reason = m.note


def item_id(doc_id: str, from_version: str, to_version: str, number: str) -> str:
    return f"{doc_id}:{from_version}..{to_version}:{number}"


class ChangeTracker:
    def __init__(self, path: Path | str = ":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.con = duckdb.connect(str(path))
        self.con.execute(SCHEMA)

    def close(self) -> None:
        self.con.close()

    def __enter__(self) -> ChangeTracker:
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    # ---- intake ---------------------------------------------------------------------------

    def scan(self, store: Store, doc_id: str, at: datetime | None = None) -> list[str]:
        """Add one item per changed paragraph between consecutive stored versions. Items already
        on the list are left alone, so scanning again is safe. Returns the new item ids."""
        added = []
        for (old, new), changes in diff_document(doc_id, store).items():
            for c in changes:
                iid = item_id(doc_id, old, new, c.number)
                if self.con.execute(
                    "SELECT 1 FROM change_items WHERE item_id = ?", [iid]
                ).fetchone():
                    continue
                self.con.execute(
                    "INSERT INTO change_items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    [
                        iid,
                        doc_id,
                        old,
                        new,
                        c.number,
                        c.old_number,
                        c.kind.value,
                        c.word_diff,
                        at or _now(),
                    ],
                )
                added.append(iid)
        return added

    # ---- reads ----------------------------------------------------------------------------

    def items(self) -> list[Item]:
        rows = self.con.execute(
            "SELECT * FROM change_items ORDER BY doc_id, to_version, spotted_at, item_id"
        ).fetchall()
        items = {r[0]: Item(*r) for r in rows}
        for m in self.con.execute(
            f"SELECT {', '.join(MOVE_COLUMNS)} FROM change_moves ORDER BY moved_at, rowid"
        ).fetchall():
            iid, rest = m[0], list(m[1:])
            rest[1], rest[2] = Stage(rest[1]), Stage(rest[2])
            rest[8] = Severity(rest[8]) if rest[8] else None
            rest[9] = Status(rest[9]) if rest[9] else None
            items[iid].apply(Move(*rest))
        return list(items.values())

    def item(self, iid: str) -> Item:
        for it in self.items():
            if it.item_id == iid:
                return it
        raise ValueError(f"{iid}: not on the change list")

    # ---- moves ----------------------------------------------------------------------------

    def _record(self, it: Item, action: str, to: Stage, actor: str, at: datetime | None, **kw):
        name = actor.strip()
        if not name or name.lower() in NOT_A_PERSON:
            raise ValueError("every move needs the name of the person who made it (G-063)")
        allowed = WHO_MAY.get(action)
        if allowed and name not in allowed:
            raise ValueError(f"{name} may not record '{action}'")
        values = {c: None for c in MOVE_COLUMNS}
        values.update(
            item_id=it.item_id,
            action=action,
            stage_from=it.stage.value,
            stage_to=to.value,
            actor=name,
            moved_at=at or _now(),
            **kw,
        )
        for k in ("severity", "status"):
            if values[k] is not None:
                values[k] = str(values[k])
        self.con.execute(
            f"INSERT INTO change_moves VALUES ({', '.join('?' * len(MOVE_COLUMNS))})",
            [values[c] for c in MOVE_COLUMNS],
        )

    @staticmethod
    def _expect(it: Item, *stages: Stage) -> None:
        if it.stage not in stages:
            want = " or ".join(s.value for s in stages)
            raise ValueError(f"{it.item_id} is {it.stage.value}; this needs {want}")

    @staticmethod
    def _need(text: str | None, what: str) -> str:
        if not (text and text.strip()):
            raise ValueError(f"{what} is required")
        return text.strip()

    def triage(
        self,
        iid: str,
        by: str,
        applies: bool,
        *,
        reason: str | None = None,
        effective: date | None = None,
        at: datetime | None = None,
    ) -> None:
        """Does the change apply to the institution? If not, it closes, and the reason stays on
        the list so the record shows someone looked at it."""
        it = self.item(iid)
        self._expect(it, Stage.SPOTTED)
        if applies:
            self._record(
                it, "triage", Stage.TRIAGED, by, at, applies=True, effective=effective, note=reason
            )
        else:
            note = self._need(reason, "a reason why the change does not apply")
            self._record(
                it, "triage", Stage.CLOSED, by, at, applies=False, effective=effective, note=note
            )

    def assess(
        self,
        iid: str,
        by: str,
        severity: Severity | str,
        status: Status | str,
        *,
        clauses: str | None = None,
        note: str | None = None,
        at: datetime | None = None,
    ) -> None:
        """Record the impact: the severity of the change and whether the policy still covers it.
        The tier follows from these two by the GapBench rule."""
        it = self.item(iid)
        self._expect(it, Stage.TRIAGED)
        sev, st = Severity(severity), Status(status)
        if st.is_gap and not (clauses and clauses.strip()):
            raise ValueError("a gap needs the policy clauses it affects (or 'none')")
        self._record(
            it,
            "assess",
            Stage.ASSESSED,
            by,
            at,
            severity=sev,
            status=st,
            clauses=clauses,
            note=note,
        )

    def approve_plan(
        self,
        iid: str,
        by: str,
        owner: str,
        due: date,
        *,
        note: str | None = None,
        at: datetime | None = None,
    ) -> None:
        """Approve the action plan: a named owner and a due date (IIA Standard 15.1)."""
        it = self.item(iid)
        self._expect(it, Stage.ASSESSED)
        if it.tier == 3:
            raise ValueError("a Tier 3 item needs no plan: close it with a reason")
        owner_name = self._need(owner, "a named owner")
        if owner_name.lower() in NOT_A_PERSON:
            raise ValueError("the owner must be a named person")
        self._record(
            it, "approve-plan", Stage.PLANNED, by, at, owner=owner_name, due=due, note=note
        )

    def implement(self, iid: str, by: str, evidence: str, *, at: datetime | None = None) -> None:
        it = self.item(iid)
        self._expect(it, Stage.PLANNED)
        ev = self._need(evidence, "evidence of what was changed")
        self._record(it, "implement", Stage.IMPLEMENTED, by, at, evidence=ev)

    def close_item(
        self, iid: str, by: str, *, note: str | None = None, at: datetime | None = None
    ) -> None:
        """Close an item. A Tier 3 item closes after assessment with a reason. Any other item
        closes after implementation; for Tier 1 the closer must be a second person."""
        it = self.item(iid)
        self._expect(it, Stage.ASSESSED, Stage.IMPLEMENTED)
        if it.stage is Stage.ASSESSED:
            if it.tier != 3:
                raise ValueError(f"a Tier {it.tier} item closes only after it is implemented")
            self._record(it, "close", Stage.CLOSED, by, at, note=self._need(note, "a reason"))
            return
        if it.tier == 1 and by.strip().lower() == (it.implementer or "").lower():
            raise ValueError("a Tier 1 item must be closed by a second person, not its implementer")
        self._record(it, "close", Stage.CLOSED, by, at, note=note)

    def send_back(self, iid: str, by: str, note: str, *, at: datetime | None = None) -> None:
        """Reject a plan or the evidence, with the reason. The item returns one stage."""
        it = self.item(iid)
        if it.stage not in SEND_BACK:
            raise ValueError(f"{it.item_id} is {it.stage.value}; nothing to send back")
        reason = self._need(note, "a reason for sending it back")
        self._record(it, "send-back", SEND_BACK[it.stage], by, at, note=reason)

    def revise_due(
        self, iid: str, by: str, due: date, note: str, *, at: datetime | None = None
    ) -> None:
        """Move the due date. The explanation is required (IIA Standard 15.2), and every revision
        is counted in the digest."""
        it = self.item(iid)
        if not it.is_open or it.due is None:
            raise ValueError(f"{it.item_id} has no open due date to revise")
        reason = self._need(note, "an explanation for the new date")
        self._record(it, "revise-due", it.stage, by, at, due=due, note=reason)

    def escalate(
        self, iid: str, by: str, to: str, note: str, *, at: datetime | None = None
    ) -> None:
        if to not in ESCALATION_TARGETS:
            raise ValueError(f"escalate to one of: {', '.join(ESCALATION_TARGETS)}")
        it = self.item(iid)
        if not it.is_open:
            raise ValueError(f"{it.item_id} is closed")
        reason = self._need(note, "a reason for the escalation")
        self._record(it, "escalate", it.stage, by, at, escalated_to=to, note=reason)

    def summarise(self, iid: str, by: str, text: str, *, at: datetime | None = None) -> None:
        """The one-line 'what changed' for the change list, written or approved by a person."""
        it = self.item(iid)
        line = self._need(text, "the summary")
        if len(line.split()) > 25:
            raise ValueError("keep the summary to one line of 25 words or fewer")
        self._record(it, "summarise", it.stage, by, at, summary=line)


# ---- the weekly digest ----------------------------------------------------------------------


@dataclass
class Digest:
    as_of: date
    since: date
    open_by_stage: dict[str, int]
    avg_days_to_close: float | None
    avg_days_extended: float | None
    new: list[Item]
    moved: list[tuple[Item, Move]]
    sent_back: list[tuple[Item, Move]]
    overdue: list[Item]
    escalated: list[Item]
    closed: list[Item]


def digest(items: list[Item], as_of: date, days: int = 7) -> Digest:
    """What happened in the `days` before `as_of`, and what is stuck now."""
    since = date.fromordinal(as_of.toordinal() - days)

    def in_window(t: datetime) -> bool:
        return since < t.date() <= as_of

    stage_moves = [
        (it, m)
        for it in items
        for m in it.moves
        if in_window(m.at) and m.stage_from is not m.stage_to
    ]
    closed_all = [it for it in items if it.closed_at is not None]
    revised = [it for it in items if it.due_revisions]

    def by_risk(it: Item) -> tuple:
        return (it.tier or 9, -urgency(it.effective, as_of), it.item_id)

    open_items = [it for it in items if it.is_open]
    return Digest(
        as_of=as_of,
        since=since,
        open_by_stage={
            s.value: sum(1 for it in open_items if it.stage is s)
            for s in Stage
            if s is not Stage.CLOSED
        },
        avg_days_to_close=(
            round(
                sum((it.closed_at - it.spotted_at).days for it in closed_all) / len(closed_all), 1
            )
            if closed_all
            else None
        ),
        avg_days_extended=(
            round(sum(it.days_extended for it in revised) / len(revised), 1) if revised else None
        ),
        new=sorted([it for it in items if in_window(it.spotted_at)], key=by_risk),
        moved=[(it, m) for it, m in stage_moves if not m.sent_back],
        sent_back=[(it, m) for it, m in stage_moves if m.sent_back],
        overdue=sorted(
            [it for it in open_items if it.overdue_days(as_of)],
            key=lambda it: (-it.overdue_days(as_of), *by_risk(it)),
        ),
        escalated=sorted([it for it in open_items if it.escalated_to], key=by_risk),
        closed=[it for it in closed_all if in_window(it.closed_at)],
    )


def _label(it: Item) -> str:
    what = it.summary or f"{it.kind} (no summary yet)"
    tier = f"Tier {it.tier}" if it.tier else "not assessed"
    return f"{it.doc_id} para {it.number}: {what} [{tier}]"


def render_digest(d: Digest) -> str:
    """The digest as Markdown: short, one line per item."""
    out = [f"# Regulatory change digest, {d.since.isoformat()} to {d.as_of.isoformat()}", ""]
    stages = ", ".join(f"{n} {s}" for s, n in d.open_by_stage.items() if n)
    out.append(f"Open items by stage: {stages or 'none'}.")
    if d.avg_days_to_close is not None:
        out.append(f"Average days from spotted to closed: {d.avg_days_to_close}.")
    if d.avg_days_extended is not None:
        out.append(f"Average days added by due-date revisions: {d.avg_days_extended}.")

    def section(title: str, lines: list[str]) -> None:
        out.extend(["", f"## {title} ({len(lines)})", ""])
        out.extend(lines or ["None."])

    section("New this week", [f"- {_label(it)}" for it in d.new])
    section(
        "Moved this week",
        [
            f"- {_label(it)}: {m.stage_from.value} to {m.stage_to.value}, by {m.actor}"
            for it, m in d.moved
        ],
    )
    section(
        "Sent back",
        [
            f"- {_label(it)}: back to {m.stage_to.value} by {m.actor}. Why: {m.note}"
            for it, m in d.sent_back
        ],
    )
    section(
        "Overdue",
        [
            f"- {_label(it)}: {it.overdue_days(d.as_of)} days past {it.due.isoformat()}, "
            f"owner {it.owner}, date revised {it.due_revisions} times"
            for it in d.overdue
            if it.due is not None
        ],
    )
    section(
        "Waiting on senior management or a committee",
        [f"- {_label(it)}: escalated to {it.escalated_to}" for it in d.escalated],
    )
    section(
        "Closed this week",
        [
            f"- {_label(it)}" + (f": does not apply. {it.reason}" if it.applies is False else "")
            for it in d.closed
        ],
    )
    return "\n".join(out) + "\n"


CHANGE_LIST_COLUMNS = (
    "regulation",
    "paragraph",
    "change",
    "what changed",
    "effective",
    "applies",
    "clauses affected",
    "tier",
    "owner",
    "due",
    "stage",
)


def change_list_rows(items: list[Item]) -> list[dict[str, str]]:
    """The change list: one row per changed paragraph, as the plan C design describes."""
    rows = []
    for it in items:
        rows.append(
            {
                "regulation": f"{it.doc_id} {it.from_version} to {it.to_version}",
                "paragraph": it.number + (f" (was {it.old_number})" if it.old_number else ""),
                "change": it.kind,
                "what changed": it.summary or "",
                "effective": it.effective.isoformat() if it.effective else "",
                "applies": {True: "yes", False: "no"}.get(it.applies, ""),
                "clauses affected": it.clauses or "",
                "tier": str(it.tier or ""),
                "owner": it.owner or "",
                "due": it.due.isoformat() if it.due else "",
                "stage": it.stage.value,
            }
        )
    return rows
