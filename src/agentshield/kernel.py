"""The reference monitor. Every tool call passes through `Kernel.execute`; no model runs in here.

Order of checks: known tool -> exact arguments -> provenance (may ask a person) -> rules -> budget -> grant.
A person can approve an unfamiliar recipient. A person cannot click past the budget.
Any exception while deciding means DENY.
"""

from __future__ import annotations

import copy
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from .audit import AuditLog
from .capabilities import CapabilitySet
from .effects import EffectRegistry
from .ledger import Overdraw, RobustLedger
from .provenance import Label, ValueStore


class Verdict(StrEnum):
    ALLOW = "allow"
    DENY = "deny"


@dataclass(frozen=True)
class ToolCall:
    tool: str
    args: Mapping[str, Any]


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: str
    detail: str = ""
    result: Any = None

    @property
    def allowed(self) -> bool:
        return self.verdict is Verdict.ALLOW


Approver = Callable[[ToolCall, str], bool]
Rule = Callable[[ToolCall], str | None]
"""Returns why the call is refused, or None. Rules may read trusted records, such as open orders."""


class Kernel:
    def __init__(self, registry: EffectRegistry, capabilities: CapabilitySet, ledger: RobustLedger | None,
                 values: ValueStore, audit: AuditLog | None = None, approver: Approver | None = None,
                 rules: Iterable[Rule] = (), lane: Callable[[ToolCall], RobustLedger] | None = None):
        self.registry, self.capabilities, self.ledger = registry, capabilities, ledger
        self.values, self.approver, self.rules = values, approver, tuple(rules)
        self.lane = lane or (lambda call: ledger)  # which ledger on the tree pays for this call
        self.audit = audit if audit is not None else AuditLog()

    def _authorize(self, call: ToolCall) -> tuple[Decision, tuple[RobustLedger, int] | None]:
        def deny(reason: str, detail: str = "") -> tuple[Decision, None]:
            return Decision(Verdict.DENY, reason, detail), None

        spec = self.registry.get(call.tool)
        if spec is None:
            return deny("unknown_tool", call.tool)
        given = set(call.args)
        if not spec.required <= given or not given <= spec.required | spec.optional:
            return deny("bad_arguments", str(sorted(given ^ spec.required)))
        foreign = sorted(a for a in spec.critical if self.values.label(call.args[a]) is Label.UNTRUSTED)
        if foreign and not (self.approver and self.approver(call, f"untrusted value in {foreign}") is True):
            return deny("untrusted_critical_value", ", ".join(foreign))
        for rule in self.rules:
            if (why := rule(call)) is not None:
                return deny("rule", why)
        hold = None
        if self.ledger is not None:
            try:
                payer = self.lane(call)
                hold = payer, payer.reserve(spec.price(call.args))
            except Overdraw as e:
                return deny("budget", str(e))
        if not self.capabilities.use(call.tool, call.args):
            if hold is not None:
                hold[0].cancel(hold[1])
            return deny("no_capability", call.tool)
        return Decision(Verdict.ALLOW, "ok"), hold

    def execute(self, call: ToolCall, run: Callable[..., Any]) -> Decision:
        """Decide, log, then run the tool. `run` is never called unless the verdict is ALLOW."""
        try:
            # A private copy: the caller cannot change arguments between the check and the call.
            call = ToolCall(call.tool, copy.deepcopy(dict(call.args)))
            decision, hold = self._authorize(call)
        except Exception as e:  # noqa: BLE001 - fail closed on anything unexpected
            decision, hold = Decision(Verdict.DENY, "internal_error", type(e).__name__), None
        self.audit.append({"tool": call.tool, "args": dict(call.args), "verdict": decision.verdict.value,
                           "reason": decision.reason, "detail": decision.detail})
        if not decision.allowed:
            return decision
        # If the tool fails we cannot know whether the effect happened, so the charge stays.
        if hold is not None:
            hold[0].commit(hold[1])
        try:
            return Decision(Verdict.ALLOW, "ok", result=run(**call.args))
        except Exception as e:  # noqa: BLE001
            self.audit.append({"tool": call.tool, "error": type(e).__name__})
            return Decision(Verdict.ALLOW, "tool_error", type(e).__name__)
