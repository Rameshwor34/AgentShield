"""Hash-chained decision log. Editing or removing an earlier entry breaks every later hash.

Cutting entries off the end is only detectable if the latest `head` is kept somewhere else.
"""

from __future__ import annotations

import hashlib
import json
import threading
from pathlib import Path
from typing import Any

GENESIS = "0" * 64


def _digest(prev: str, body: str) -> str:
    return hashlib.sha256(f"{prev}\n{body}".encode()).hexdigest()


class AuditLog:
    def __init__(self, path: str | Path | None = None):
        self.path = Path(path) if path else None
        self.entries: list[dict[str, Any]] = []
        self.head = GENESIS
        self._lock = threading.Lock()
        if self.path and self.path.exists():
            self.entries = [json.loads(x) for x in self.path.read_text(encoding="utf-8").splitlines() if x]
            if not self.verify(self.entries):
                raise ValueError(f"audit log {self.path} fails verification")
            self.head = self.entries[-1]["hash"] if self.entries else GENESIS

    def append(self, event: dict[str, Any]) -> str:
        with self._lock:
            body = json.dumps(event, sort_keys=True, default=str)
            entry = {"prev": self.head, "event": json.loads(body), "hash": _digest(self.head, body)}
            if self.path:
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(entry, sort_keys=True) + "\n")
            self.entries.append(entry)
            self.head = entry["hash"]
            return self.head

    @staticmethod
    def verify(entries: list[dict[str, Any]], head: str | None = None) -> bool:
        prev = GENESIS
        for e in entries:
            if e["prev"] != prev or e["hash"] != _digest(prev, json.dumps(e["event"], sort_keys=True)):
                return False
            prev = e["hash"]
        return head is None or head == prev
