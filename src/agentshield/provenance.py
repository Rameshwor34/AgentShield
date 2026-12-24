"""Where did this value come from?

A value counts as trusted only if a trusted source contained it. Anything unseen is untrusted, so a
value that the model invents, decodes or re-spells is refused and not waved through.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Iterable
from enum import IntEnum
from typing import Any


class Label(IntEnum):
    UNTRUSTED = 0
    INTERNAL = 1
    USER = 2


def canonical(value: Any) -> str:
    text = unicodedata.normalize("NFKC", str(value))
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Cf").casefold().split())


class ValueStore:
    def __init__(self) -> None:
        self._labels: dict[str, Label] = {}

    def add(self, values: Iterable[Any], label: Label) -> None:
        for v in values:
            key = canonical(v)
            self._labels[key] = max(label, self._labels.get(key, Label.UNTRUSTED))

    def label(self, value: Any) -> Label:
        return self._labels.get(canonical(value), Label.UNTRUSTED)
