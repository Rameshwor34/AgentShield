"""The robust ledger: a cumulative budget that survives a bounded number of wrong prices.

A plain ledger admits effects while sum(nominal) <= B. If prices are too low, real loss passes B
and the ledger never notices. Here up to `gamma` dependency classes may be wrong at once, and an
adversary chooses which. For admitted effects S the worst case is

    W(S) = sum_{i in S} nominal_i  +  (sum of the gamma largest class totals D_k),
    D_k  = sum_{i in S, cls(i)=k} deviation_i

and an effect is admitted only if W stays <= B in every ledger on the path to the root.
This is a grouped form of the Bertsimas-Sim budgeted uncertainty set. See docs/THEORY.md.
All arithmetic is on integers, so no rounding can decide a verdict.
"""

from __future__ import annotations

import heapq
import itertools
import threading
from collections import defaultdict
from collections.abc import Iterable, Mapping

from .effects import Charge


class Overdraw(Exception):
    """The effect would let worst-case loss exceed a budget."""

    def __init__(self, ledger: str, dimension: str, exposure: int, budget: int):
        super().__init__(f"{ledger}: worst-case {dimension} {exposure} > budget {budget}")
        self.ledger, self.dimension, self.exposure, self.budget = ledger, dimension, exposure, budget


def robust_exposure(nominal: int, class_deviation: Mapping[str, int], gamma: int | None) -> int:
    """Worst-case loss when at most `gamma` classes are mispriced (None means all of them)."""
    if gamma is None or gamma >= len(class_deviation):
        return nominal + sum(class_deviation.values())
    return nominal + sum(heapq.nlargest(gamma, class_deviation.values()))


class RobustLedger:
    """Budgets per loss dimension, with an optional parent (agent -> workflow -> tenant)."""

    def __init__(self, name: str, budgets: Mapping[str, int], gamma: int | None = 0,
                 parent: RobustLedger | None = None):
        if gamma is not None and gamma < 0:
            raise ValueError("gamma must be >= 0, or None for every class")
        if any(isinstance(b, bool) or not isinstance(b, int) or b < 0 for b in budgets.values()):
            raise ValueError("budgets must be non-negative integers")
        self.name, self.budgets, self.gamma, self.parent = name, dict(budgets), gamma, parent
        self._nominal: dict[str, int] = defaultdict(int)
        self._dev: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        # One lock per tree: check-and-reserve must be atomic over the whole path.
        self._lock: threading.RLock = parent._lock if parent else threading.RLock()
        self._ids = parent._ids if parent else itertools.count(1)
        self._open: dict[int, tuple[Charge, ...]] = {}

    def _path(self) -> list[RobustLedger]:
        node, path = self, []
        while node is not None:
            path.append(node)
            node = node.parent
        return path

    def exposure(self, dimension: str) -> int:
        with self._lock:
            return robust_exposure(self._nominal[dimension], self._dev[dimension], self.gamma)

    def _apply(self, charges: Iterable[Charge], sign: int) -> None:
        for c in charges:
            self._nominal[c.dimension] += sign * c.nominal
            devs = self._dev[c.dimension]
            devs[c.cls] += sign * c.deviation
            if devs[c.cls] == 0:
                del devs[c.cls]

    def reserve(self, charges: Iterable[Charge]) -> int:
        """Charge every ledger on the path, or none. Raises Overdraw. Returns a reservation id."""
        charges = tuple(charges)
        with self._lock:
            path = self._path()
            for node in path:
                node._apply(charges, +1)
            for node in path:
                for dim in {c.dimension for c in charges}:
                    exposure, budget = node.exposure(dim), node.budgets.get(dim, 0)
                    if exposure > budget:
                        for n in path:
                            n._apply(charges, -1)
                        raise Overdraw(node.name, dim, exposure, budget)
            rid = next(self._ids)
            self._open[rid] = charges
            return rid

    def commit(self, rid: int) -> None:
        """The effect happened. Its charge is permanent for this budget window."""
        with self._lock:
            self._open.pop(rid)

    def cancel(self, rid: int) -> None:
        """The effect certainly did not happen. If that is unknown, commit instead."""
        with self._lock:
            charges = self._open.pop(rid)
            for node in self._path():
                node._apply(charges, -1)


def two_lanes(name: str, budgets: Mapping[str, int], gamma: int | None, open_pct: int
              ) -> tuple[RobustLedger, RobustLedger]:
    """(backed, open). Calls backed by independent evidence pay from the whole budget. All other calls
    share `open_pct` percent of it, so they can never use up what backed work needs. See Theorem 3."""
    if not 0 <= open_pct <= 100:
        raise ValueError("open_pct must be between 0 and 100")
    backed = RobustLedger(name, budgets, gamma)
    return backed, RobustLedger(f"{name}/open", {k: v * open_pct // 100 for k, v in budgets.items()}, gamma,
                                parent=backed)
