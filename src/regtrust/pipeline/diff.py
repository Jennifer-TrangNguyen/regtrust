"""Compare two versions of a regulation paragraph by paragraph."""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from .models import ChangeKind, Paragraph, ParagraphChange

RENUMBER_THRESHOLD = 0.9
# Paragraph references (6.14B) stay one token; other words and punctuation are split apart, so
# 'crime.' and 'crime and' share the token 'crime'.
TOKEN_RE = re.compile(r"\d+(?:\.\d+[A-Z]*)+|[\w'’/\-]+|[^\w\s]")

Token = tuple[str, bool]  # (text, preceded by whitespace in the original)


def _tokens(text: str) -> list[Token]:
    return [
        (m[0], m.start() > 0 and text[m.start() - 1].isspace()) for m in TOKEN_RE.finditer(text)
    ]


def _render(tokens: list[Token]) -> str:
    """Re-join tokens with the spacing they had in the original text."""
    return "".join((" " if space and i else "") + t for i, (t, space) in enumerate(tokens))


def similarity(a: str, b: str) -> float:
    old = [t for t, _ in _tokens(a)]
    new = [t for t, _ in _tokens(b)]
    return SequenceMatcher(None, old, new, autojunk=False).ratio()


def word_diff(a: str, b: str) -> str:
    """Inline word diff: [-removed words-] {+added words+}, keeping the original spacing."""
    old, new = _tokens(a), _tokens(b)
    out = ""

    def add(piece: str, space: bool) -> None:
        nonlocal out
        out += (" " if space and out else "") + piece

    matcher = SequenceMatcher(None, [t for t, _ in old], [t for t, _ in new], autojunk=False)
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        if op == "equal":
            for text, space in old[i1:i2]:
                add(text, space)
        if op in ("delete", "replace"):
            add("[-" + _render(old[i1:i2]) + "-]", old[i1][1])
        if op in ("insert", "replace"):
            add("{+" + _render(new[j1:j2]) + "+}", True if op == "replace" else new[j1][1])
    return out


def _same(a: Paragraph, b: Paragraph) -> bool:
    return a.text_hash == b.text_hash


def diff_versions(old: list[Paragraph], new: list[Paragraph]) -> list[ParagraphChange]:
    """Changes from `old` to `new`.

    Matching runs in three passes, so that inserting one paragraph does not make every later
    paragraph look "modified":
      1. identical text under the same number: unchanged; under a new number: RENUMBERED
      2. remaining paragraphs with the same number: MODIFIED
      3. remaining near-identical text (similarity >= 0.9) under a new number: RENUMBERED
    Whatever is left is REMOVED or ADDED.
    """
    old_left = {p.number: p for p in old}
    new_left = {p.number: p for p in new}
    changes: list[ParagraphChange] = []

    # Pass 1: identical text.
    new_by_hash: dict[str, list[Paragraph]] = {}
    for p in new:
        new_by_hash.setdefault(p.text_hash, []).append(p)
    for p_old in old:
        candidates = [p for p in new_by_hash.get(p_old.text_hash, []) if p.number in new_left]
        if not candidates:
            continue
        same_number = [p for p in candidates if p.number == p_old.number]
        p_new = same_number[0] if same_number else candidates[0]
        del old_left[p_old.number], new_left[p_new.number]
        if p_new.number != p_old.number:
            changes.append(
                ParagraphChange(
                    para_id=p_new.para_id,
                    number=p_new.number,
                    old_number=p_old.number,
                    kind=ChangeKind.RENUMBERED,
                    old_text=p_old.text,
                    new_text=p_new.text,
                    similarity=1.0,
                )
            )

    # Pass 2: same number, different text.
    for num in [n for n in old_left if n in new_left]:
        p_old, p_new = old_left.pop(num), new_left.pop(num)
        changes.append(
            ParagraphChange(
                para_id=p_new.para_id,
                number=num,
                kind=ChangeKind.MODIFIED,
                old_text=p_old.text,
                new_text=p_new.text,
                similarity=round(similarity(p_old.text, p_new.text), 3),
                word_diff=word_diff(p_old.text, p_new.text),
            )
        )

    # Pass 3: near-identical text under a new number.
    removed = list(old_left.values())
    added = list(new_left.values())
    for p_old in removed:
        best, best_score = None, 0.0
        for p_new in added:
            score = similarity(p_old.text, p_new.text)
            if score > best_score:
                best, best_score = p_new, score
        if best is not None and best_score >= RENUMBER_THRESHOLD:
            added.remove(best)
            changes.append(
                ParagraphChange(
                    para_id=best.para_id,
                    number=best.number,
                    old_number=p_old.number,
                    kind=ChangeKind.RENUMBERED,
                    old_text=p_old.text,
                    new_text=best.text,
                    similarity=round(best_score, 3),
                    word_diff=None if _same(p_old, best) else word_diff(p_old.text, best.text),
                )
            )
        else:
            changes.append(
                ParagraphChange(
                    para_id=p_old.para_id,
                    number=p_old.number,
                    kind=ChangeKind.REMOVED,
                    old_text=p_old.text,
                )
            )

    for p_new in added:
        changes.append(
            ParagraphChange(
                para_id=p_new.para_id,
                number=p_new.number,
                kind=ChangeKind.ADDED,
                new_text=p_new.text,
            )
        )

    order = {p.number: i for i, p in enumerate(new)}
    order.update({p.number: i + 0.5 for i, p in enumerate(old) if p.number not in order})
    return sorted(changes, key=lambda c: order.get(c.number, float("inf")))
