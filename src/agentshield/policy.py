"""Build a Kernel from a policy file (TOML). A mistake in the file stops the start; it never opens a hole.

    [budgets]                      # the most you accept losing in one window, in whole units
    money_cents = 5_000_000
    [ledger]
    gamma = 2                      # how many wrong records to survive
    open_pct = 25                  # share for calls without evidence
    window_hours = 24
    [tools.pay_invoice]
    required = ["account", "amount_cents", "invoice"]
    critical = ["account"]         # must be one of `known`
    known = { account = ["ACC-1", "ACC-2"] }
    price = { dimension = "money_cents", amount = "amount_cents", expected_pct = 40, class = "account" }
    evidence = { csv = "invoices.csv", match = ["invoice", "account", "amount_cents"] }

Each row of evidence backs one call. The agent must not be able to write to the evidence file.
"""

from __future__ import annotations

import csv
import json
import tomllib
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .audit import AuditLog
from .capabilities import CapabilitySet, Grant
from .effects import Charge, EffectRegistry, ToolSpec
from .kernel import Kernel, ToolCall
from .provenance import Label, ValueStore
from .store import EvidenceLane, SqliteLedger

TOP = {"budgets", "ledger", "tools"}
LEDGER = {"gamma", "open_pct", "window_hours"}
TOOL = {"required", "optional", "critical", "known", "price", "evidence", "max_uses"}
PRICE = {"dimension", "amount", "expected_pct", "class", "fixed"}


class PolicyError(ValueError):
    pass


def _only(table: Any, allowed: set[str], where: str) -> dict:
    if not isinstance(table, dict):
        raise PolicyError(f"{where} must be a table")
    if extra := sorted(set(table) - allowed):
        raise PolicyError(f"{where}: unknown setting {', '.join(extra)}")
    return table


def _pricer(p: dict, where: str):
    pct = p.get("expected_pct", 100)
    if isinstance(pct, bool) or not isinstance(pct, int) or not 0 <= pct <= 100:
        raise PolicyError(f"{where}: expected_pct must be a whole number from 0 to 100")
    if ("amount" in p) == ("fixed" in p):
        raise PolicyError(f"{where}: give either amount (an argument) or fixed (a number)")

    def price(args: Mapping[str, Any]) -> tuple[Charge, ...]:
        worst = p["fixed"] if "fixed" in p else args[p["amount"]]
        if isinstance(worst, bool) or not isinstance(worst, int) or worst <= 0:
            raise ValueError("the amount must be a positive whole number")
        expected = -(-worst * pct // 100)
        return (Charge(p["dimension"], expected, worst - expected, str(args[p["class"]])),)
    return price


@dataclass
class Policy:
    kernel: Kernel
    ledger: SqliteLedger
    open_lane: SqliteLedger
    tools: frozenset[str]


def load(path: str | Path, state: str | Path, audit: AuditLog | None = None) -> Policy:
    path = Path(path)
    data = _only(tomllib.loads(path.read_text(encoding="utf-8")), TOP, "policy")
    budgets, cfg = data.get("budgets") or {}, _only(data.get("ledger", {}), LEDGER, "[ledger]")
    if not budgets or not data.get("tools"):
        raise PolicyError("the policy needs [budgets] and at least one [tools.NAME]")
    share = cfg.get("open_pct", 100)
    if isinstance(share, bool) or not isinstance(share, int) or not 0 <= share <= 100:
        raise PolicyError("open_pct must be a whole number from 0 to 100")
    gamma = cfg.get("gamma", 1)
    if isinstance(gamma, bool) or not isinstance(gamma, int) or gamma < 0:
        raise PolicyError("gamma must be a whole number, 0 or more")
    hours = cfg.get("window_hours")
    if hours is not None and (isinstance(hours, bool) or not isinstance(hours, int | float) or hours <= 0):
        raise PolicyError("window_hours must be more than 0")
    window = hours * 3600 if hours is not None else None

    registry, values, grants, evidence = EffectRegistry(), ValueStore(), [], {}
    for name, t in data["tools"].items():
        where = f"[tools.{name}]"
        t = _only(t, TOOL, where)
        required, critical = frozenset(t.get("required", ())), frozenset(t.get("critical", ()))
        known = t.get("known", {})
        if not critical <= required:
            raise PolicyError(f"{where}: critical arguments must be required")
        if set(known) != critical:
            raise PolicyError(f"{where}: list the known values of exactly the critical arguments")
        spec = {"required": required, "critical": critical, "optional": frozenset(t.get("optional", ()))}
        if "price" in t:
            p = _only(t["price"], PRICE, f"{where} price")
            if p.get("dimension") not in budgets:
                raise PolicyError(f"{where}: price needs a dimension that has a budget")
            for key in ("amount", "class"):
                if key in p and p[key] not in required:
                    raise PolicyError(f"{where}: price {key} must name a required argument")
            if "class" not in p:
                raise PolicyError(f"{where}: price needs a class argument")
            spec["price"] = _pricer(p, where)
        if "evidence" in t:
            e = _only(t["evidence"], {"csv", "match"}, f"{where} evidence")
            if not e.get("match") or not set(e["match"]) <= required or "csv" not in e:
                raise PolicyError(f"{where}: evidence needs a csv and required arguments to match")
            evidence[name] = (path.parent / e["csv"], tuple(e["match"]))
        registry.register(ToolSpec(name, **spec))
        for v in known.values():
            values.add(v, Label.USER)
        # Known values belong to one argument of one tool, so that an address cannot pass as an account.
        grants.append(Grant(name, t.get("max_uses"), {a: frozenset(v) for a, v in known.items()}))

    root = SqliteLedger(state, "all", budgets, gamma, window=window)
    rest = SqliteLedger(state, "open", {k: v * share // 100 for k, v in budgets.items()}, gamma, parent=root,
                        window=window)

    def lane(call: ToolCall) -> EvidenceLane:
        claim = None
        if call.tool in evidence:
            file, match = evidence[call.tool]
            want = [str(call.args[m]) for m in match]
            with file.open(encoding="utf-8-sig", newline="") as f:  # read each time: it changes during the day
                if any([row[m] for m in match] == want for row in csv.DictReader(f)):
                    claim = json.dumps([call.tool, want])
        return EvidenceLane(root, rest, claim)

    kernel = Kernel(registry, CapabilitySet(grants), root, values, audit, lane=lane)
    return Policy(kernel, root, rest, frozenset(registry.specs))
