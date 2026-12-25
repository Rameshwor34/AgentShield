"""A robust ledger in SQLite: shared by many processes, and still correct after a crash.

Check-and-reserve runs in one write transaction, so two gateways cannot spend the same budget. A process
that dies between reserve and commit leaves its charge in place: it is counted, never forgotten.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable, Iterable, Mapping
from pathlib import Path

from .effects import Charge
from .ledger import Overdraw, robust_exposure

SCHEMA = """
CREATE TABLE IF NOT EXISTS holds (id INTEGER PRIMARY KEY, at REAL NOT NULL, state TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS charges (hold INTEGER NOT NULL REFERENCES holds(id), ledger TEXT NOT NULL,
    dimension TEXT NOT NULL, cls TEXT NOT NULL, nominal INTEGER NOT NULL, deviation INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS claims (key TEXT PRIMARY KEY, hold INTEGER NOT NULL REFERENCES holds(id));
CREATE INDEX IF NOT EXISTS charges_by_ledger ON charges (ledger, dimension);
CREATE INDEX IF NOT EXISTS charges_by_hold ON charges (hold);
"""


class AlreadyClaimed(Exception):
    """This piece of evidence has already backed another effect."""


class SqliteLedger:
    """Same rules and methods as RobustLedger. `window` in seconds makes the budget a rolling one."""

    def __init__(self, path: str | Path, name: str, budgets: Mapping[str, int], gamma: int | None = 0,
                 parent: SqliteLedger | None = None, window: float | None = None,
                 clock: Callable[[], float] = time.time):
        if gamma is not None and gamma < 0:
            raise ValueError("gamma must be >= 0, or None for every class")
        if any(isinstance(b, bool) or not isinstance(b, int) or not 0 <= b < 2**62 for b in budgets.values()):
            raise ValueError("budgets must be non-negative integers")
        if parent and Path(parent.path) != Path(path):
            raise ValueError("a parent must live in the same file")
        self.path, self.name, self.budgets, self.gamma = str(path), name, dict(budgets), gamma
        self.parent, self.window, self.clock = parent, window, clock
        with self._open() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)

    def _open(self) -> _Connection:
        return _Connection(self.path)

    def _path(self) -> list[SqliteLedger]:
        node, path = self, []
        while node is not None:
            path.append(node)
            node = node.parent
        return path

    def _exposure(self, db: sqlite3.Connection, dimension: str) -> int:
        since = -1.0 if self.window is None else self.clock() - self.window
        rows = db.execute(
            "SELECT c.cls, SUM(c.nominal), SUM(c.deviation) FROM charges c JOIN holds h ON h.id = c.hold "
            "WHERE c.ledger = ? AND c.dimension = ? AND h.state != 'cancelled' AND h.at > ? GROUP BY c.cls",
            (self.name, dimension, since)).fetchall()
        return robust_exposure(sum(r[1] for r in rows), {r[0]: r[2] for r in rows}, self.gamma)

    def exposure(self, dimension: str) -> int:
        with self._open() as db:
            return self._exposure(db, dimension)

    def reserve(self, charges: Iterable[Charge], claim: str | None = None) -> int:
        """`claim` names the evidence behind this effect. Each claim can be used once, ever."""
        charges = tuple(charges)
        with self._open() as db:
            db.execute("BEGIN IMMEDIATE")  # one writer at a time, across processes
            rid = db.execute("INSERT INTO holds (at, state) VALUES (?, 'open')", (self.clock(),)).lastrowid
            if claim is not None:
                try:
                    db.execute("INSERT INTO claims VALUES (?, ?)", (claim, rid))
                except sqlite3.IntegrityError:
                    raise AlreadyClaimed(claim) from None
            for node in self._path():
                db.executemany("INSERT INTO charges VALUES (?, ?, ?, ?, ?, ?)",
                               [(rid, node.name, c.dimension, c.cls, c.nominal, c.deviation) for c in charges])
                for dim in {c.dimension for c in charges}:
                    exposure, budget = node._exposure(db, dim), node.budgets.get(dim, 0)
                    if exposure > budget:
                        raise Overdraw(node.name, dim, exposure, budget)  # leaving the block rolls back
            return rid

    def _finish(self, rid: int, state: str) -> None:
        with self._open() as db:
            if db.execute("UPDATE holds SET state = ? WHERE id = ? AND state = 'open'", (state, rid)).rowcount != 1:
                raise KeyError(rid)
            if state == "cancelled":
                db.execute("DELETE FROM claims WHERE hold = ?", (rid,))

    def commit(self, rid: int) -> None:
        self._finish(rid, "committed")

    def cancel(self, rid: int) -> None:
        self._finish(rid, "cancelled")


class _Connection:
    """One short connection per operation: commits on success, rolls back on any error, always closes."""

    def __init__(self, path: str):
        self.path = path

    def __enter__(self) -> sqlite3.Connection:
        self.db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        return self.db

    def __exit__(self, kind, *rest) -> None:
        try:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK" if kind else "COMMIT")
        finally:
            self.db.close()


class EvidenceLane:
    """Pays from the whole budget with unused evidence, and from the open share without it."""

    def __init__(self, whole: SqliteLedger, rest: SqliteLedger, claim: str | None):
        self.whole, self.rest, self.claim = whole, rest, claim

    def reserve(self, charges: Iterable[Charge]) -> int:
        charges = tuple(charges)
        if self.claim is not None:
            try:
                return self.whole.reserve(charges, self.claim)
            except AlreadyClaimed:
                pass
        return self.rest.reserve(charges)

    def commit(self, rid: int) -> None:
        self.whole.commit(rid)  # both lanes share one table of holds

    def cancel(self, rid: int) -> None:
        self.whole.cancel(rid)
