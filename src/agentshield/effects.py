"""Effects and their prices.

The agent proposes a tool name and arguments. It never supplies a price, an effect type or a
"this is reversible" flag: all three come from the registry, which sits outside the model.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

Args = Mapping[str, Any]


@dataclass(frozen=True)
class Charge:
    """Price of one effect in one loss dimension, in integer units (cents, records, ...).

    nominal    loss we expect to remain after recovery
    deviation  how much worse it could be if the price is wrong: true loss <= nominal + deviation
    cls        dependency class. Effects whose prices would be wrong for the same reason share one,
               for example every payment to one vendor, or every file in one mislabelled folder.
    """

    dimension: str
    nominal: int
    deviation: int
    cls: str

    def __post_init__(self) -> None:
        for name in ("nominal", "deviation"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{name} must be a non-negative integer, got {value!r}")


@dataclass(frozen=True)
class ToolSpec:
    name: str
    required: frozenset[str]
    price: Callable[[Args], tuple[Charge, ...]] = lambda args: ()
    critical: frozenset[str] = frozenset()
    """Arguments that decide who receives something. They may not come from untrusted text."""
    optional: frozenset[str] = frozenset()


@dataclass
class EffectRegistry:
    specs: dict[str, ToolSpec] = field(default_factory=dict)

    def register(self, spec: ToolSpec) -> None:
        if spec.name in self.specs:
            raise ValueError(f"tool {spec.name!r} is already registered")
        if not spec.critical <= spec.required:
            raise ValueError("critical arguments must be required")
        self.specs[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self.specs.get(name)
