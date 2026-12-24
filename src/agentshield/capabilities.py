"""Least-privilege grants. A child can only receive what its parent holds, never more."""

from __future__ import annotations

import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Grant:
    tool: str
    max_uses: int | None = None
    allowed: Mapping[str, frozenset] = field(default_factory=dict)
    """Argument name -> values this grant covers. Arguments not listed are not restricted here."""

    def covers(self, tool: str, args: Mapping[str, Any]) -> bool:
        if tool != self.tool:
            return False
        try:
            return all(args.get(k) in values for k, values in self.allowed.items())
        except TypeError:  # an unhashable argument can never match an allowed value
            return False

    def attenuates(self, parent: Grant) -> bool:
        if self.tool != parent.tool:
            return False
        if parent.max_uses is not None and (self.max_uses is None or self.max_uses > parent.max_uses):
            return False
        return all(k in self.allowed and self.allowed[k] <= v for k, v in parent.allowed.items())


class CapabilitySet:
    def __init__(self, grants: Iterable[Grant], parent: CapabilitySet | None = None):
        self.grants, self.parent = tuple(grants), parent
        self._used = [0] * len(self.grants)
        self._lock = parent._lock if parent else threading.RLock()
        self.revoked = False

    def delegate(self, grants: Iterable[Grant]) -> CapabilitySet:
        grants = tuple(grants)
        for g in grants:
            if not any(g.attenuates(p) for p in self.grants):
                raise PermissionError(f"cannot delegate more than is held: {g.tool}")
        return CapabilitySet(grants, parent=self)

    def revoke(self) -> None:
        """Takes effect for this holder and everyone it delegated to."""
        self.revoked = True

    def _find(self, tool: str, args: Mapping[str, Any]) -> int | None:
        for i, g in enumerate(self.grants):
            if g.covers(tool, args) and (g.max_uses is None or self._used[i] < g.max_uses):
                return i
        return None

    def use(self, tool: str, args: Mapping[str, Any]) -> bool:
        """Consume one use here and in every ancestor, or nothing at all."""
        with self._lock:
            hits, node = [], self
            while node is not None:
                i = None if node.revoked else node._find(tool, args)
                if i is None:
                    return False
                hits.append((node, i))
                node = node.parent
            for holder, i in hits:
                holder._used[i] += 1
            return True
