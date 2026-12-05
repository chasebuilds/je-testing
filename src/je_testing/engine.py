"""Run every test, score entries and assemble a results object."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from je_testing import __version__
from je_testing.benford import BenfordResult
from je_testing.config import Config
from je_testing.model import Entry, Line, build_entries
from je_testing.rules import TESTS, Context, Hits, run_tests


@dataclass
class Scored:
    entry: Entry
    score: float
    hits: dict[str, str]

    def reasons(self) -> list[str]:
        return [f"{tid}: {why}" for tid, why in self.hits.items()]


@dataclass
class Results:
    cfg: Config
    entries: list[Entry]
    n_lines: int
    hits: dict[str, Hits]
    scored: list[Scored]
    benford: dict[int, BenfordResult]

    @property
    def flagged(self) -> list[Scored]:
        return [s for s in self.scored if s.hits]

    @property
    def top(self) -> list[Scored]:
        return self.flagged[: self.cfg.general.top_n]

    def period(self) -> tuple[date | None, date | None]:
        ds = [e.date for e in self.entries]
        return (min(ds), max(ds)) if ds else (None, None)

    def to_dict(self, all_entries: bool = False) -> dict:
        lo, hi = self.period()
        w = self.cfg.weights
        listed = self.scored if all_entries else self.flagged
        return {
            "tool": "je-testing",
            "version": __version__,
            "population": {
                "entries": len(self.entries),
                "lines": self.n_lines,
                "first_date": lo.isoformat() if lo else None,
                "last_date": hi.isoformat() if hi else None,
                "flagged_entries": len(self.flagged),
            },
            "weights": w,
            "tests": [
                {"id": t.id, "title": t.title, "what": t.what, "weight": w[t.id], "hits": len(self.hits[t.id])}
                for t in TESTS
            ],
            "benford": {str(k): v.to_dict() for k, v in self.benford.items()},
            "top_n": [s.entry.entry_id for s in self.top],
            "entries": [entry_row(s) for s in listed],
        }


def entry_row(s: Scored) -> dict:
    e = s.entry
    return {
        "entry_id": e.entry_id,
        "score": s.score,
        "date": e.date.isoformat(),
        "posted_at": e.posted_at.isoformat(sep=" "),
        "user": e.user,
        "source": e.source,
        "vendor": e.vendor,
        "amount": str(e.amount),
        "accounts": e.accounts,
        "description": e.description,
        "tests": list(s.hits),
        "reasons": s.reasons(),
    }


def score_entries(entries: list[Entry], hits: dict[str, Hits], weights: dict[str, float]) -> list[Scored]:
    scored = []
    for e in entries:
        mine = {tid: h[e.entry_id] for tid, h in hits.items() if e.entry_id in h}
        scored.append(Scored(e, float(sum(weights[t] for t in mine)), mine))
    scored.sort(key=lambda s: (-s.score, -s.entry.amount, s.entry.entry_id))
    return scored


def analyze(
    lines: list[Line],
    cfg: Config,
    coa: dict[str, dict[str, str]] | None = None,
    history: list[Line] | None = None,
) -> Results:
    entries = build_entries(lines)
    ctx = Context(entries, cfg, coa or {}, build_entries(history) if history is not None else None)
    hits = run_tests(ctx)
    return Results(cfg, entries, len(lines), hits, score_entries(entries, hits, cfg.weights), ctx.benford)
