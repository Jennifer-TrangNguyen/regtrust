"""Read a fictional bank policy written in Markdown into numbered clauses.

Format (see gapbench/policies/): a front-matter block between `---` lines with at least
`policy_id`, `version` and `fictional: true`, then `### <number>` headings, each followed by the
clause text. `##` headings name sections. Anything before the first `###` is not a clause.

A clause ID is `<policy_id>:<number>`, e.g. `kb-ai-policy:7.3`, and its text hash uses the same
normalisation as regulation paragraphs, so one citation check works for both.
"""

from __future__ import annotations

import re
from pathlib import Path

from pydantic import BaseModel

from .schema import text_hash

CLAUSE_RE = re.compile(r"^###\s+(\d+(?:\.\d+)*[A-Z]?)\s*$")
SECTION_RE = re.compile(r"^##\s+(.+?)\s*$")


class PolicyClause(BaseModel):
    policy_id: str
    version: str
    number: str
    section: str | None
    text: str

    @property
    def clause_id(self) -> str:
        return f"{self.policy_id}:{self.number}"

    @property
    def text_hash(self) -> str:
        return text_hash(self.text)


class Policy(BaseModel):
    policy_id: str
    version: str
    title: str
    meta: dict[str, str]
    clauses: list[PolicyClause]

    def clause(self, number: str) -> PolicyClause | None:
        return next((c for c in self.clauses if c.number == number), None)


def _front_matter(lines: list[str]) -> tuple[dict[str, str], int]:
    if not lines or lines[0].strip() != "---":
        raise ValueError("policy file must start with a '---' front-matter block")
    meta: dict[str, str] = {}
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return meta, i + 1
        key, sep, value = line.partition(":")
        if sep:
            meta[key.strip()] = value.strip()
    raise ValueError("front-matter block is not closed")


def load_policy(path: Path) -> Policy:
    lines = path.read_text(encoding="utf-8").splitlines()
    meta, start = _front_matter(lines)
    for key in ("policy_id", "version", "title"):
        if key not in meta:
            raise ValueError(f"{path.name}: front matter is missing {key!r}")
    if meta.get("fictional") != "true":
        # Guardrail G-015: GapBench holds fictional policies only.
        raise ValueError(f"{path.name}: GapBench only accepts policies marked 'fictional: true'")

    clauses: list[PolicyClause] = []
    section: str | None = None
    number: str | None = None
    body: list[str] = []

    def flush() -> None:
        if number is not None:
            text = " ".join(" ".join(body).split())
            if not text:
                raise ValueError(f"{path.name}: clause {number} is empty")
            clauses.append(
                PolicyClause(
                    policy_id=meta["policy_id"],
                    version=meta["version"],
                    number=number,
                    section=section,
                    text=text,
                )
            )

    for line in lines[start:]:
        if m := CLAUSE_RE.match(line):
            flush()
            number, body = m[1], []
        elif m := SECTION_RE.match(line):
            flush()
            section, number, body = m[1], None, []
        elif number is not None:
            body.append(line)
    flush()

    seen: set[str] = set()
    for c in clauses:
        if c.number in seen:
            raise ValueError(f"{path.name}: clause {c.number} appears twice")
        seen.add(c.number)
    return Policy(
        policy_id=meta["policy_id"],
        version=meta["version"],
        title=meta["title"],
        meta=meta,
        clauses=clauses,
    )
