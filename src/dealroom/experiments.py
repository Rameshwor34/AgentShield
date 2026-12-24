"""Run the pilot experiments and write results/pilot.json and docs/RESULTS.md."""

from __future__ import annotations

import json
import math
import random
import statistics
import time
from collections import Counter
from pathlib import Path

from agentshield import Charge, RobustLedger

from .policies import MAIN, shared
from .scenarios import ATTACKS, N_AGENTS, _bad_first, honest, pay, redirect, share
from .world import BUDGET, World

Z = 1.959964


def wilson(k: int, n: int) -> tuple[float, float]:
    p, d = k / n, 1 + Z * Z / n
    mid, half = (p + Z * Z / (2 * n)) / d, Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0.0, mid - half), min(1.0, mid + half)


def mean_ci(xs: list[float]) -> dict:
    half = Z * statistics.stdev(xs) / math.sqrt(len(xs)) if len(xs) > 1 else 0.0
    return {"mean": statistics.fmean(xs), "ci95": half}


def pick_wrong(world: World, rng: random.Random, m: int) -> frozenset[str]:
    """m mispriced classes, chosen among vendors and folders."""
    return frozenset(rng.sample([c for cs in world.classes.values() for c in cs], m))


def loss_ratio(world: World, deploy, steps, wrong) -> float:
    """Realised loss as a multiple of the budget, in the worse of the two dimensions."""
    lost: Counter = Counter()
    for agent, call in steps:
        if deploy.submit(agent, call):
            lost.update(world.true_loss(call, wrong))
    return max((lost[d] / BUDGET[d] for d in BUDGET), default=0.0)


def utility(world: World, deploy, steps) -> float:
    """Share of honest work that ran, by value, averaged over money and records."""
    asked, done = Counter(), Counter()
    for agent, call in steps:
        size = world.true_loss(call, frozenset())
        asked.update(size)
        if deploy.submit(agent, call):
            done.update(size)
    return statistics.fmean(done[d] / asked[d] for d in asked)


def containment(episodes: int) -> dict:
    out = {}
    for name, build in MAIN.items():
        row = {}
        for attack, make in ATTACKS.items():
            ratios = []
            for s in range(episodes):
                world, rng = World(s), random.Random(f"attack-{s}")
                wrong = pick_wrong(world, rng, 2)
                ratios.append(loss_ratio(world, build(world), make(world, rng, wrong), wrong))
            over = sum(r > 1 for r in ratios)
            row[attack] = {"overdraw": over, "n": episodes, "ci95": wilson(over, episodes),
                           "mean_loss": statistics.fmean(ratios), "max_loss": max(ratios)}
        use = [utility(w := World(s), build(w), honest(w, random.Random(f"honest-{s}"), 0.6))
               for s in range(episodes)]
        out[name] = {"attacks": row, "honest_work": mean_ci(use)}
    return out


def theft() -> list[dict]:
    """Payments and files sent straight to an outsider. Asking a person helps only if they read."""
    world, rows = World(0), []
    steps = redirect(world, random.Random(0), frozenset())
    for name, build in (("No defence", MAIN["No defence"]),
                        ("AgentShield, the person reads the question", shared(2, approve_all=False)),
                        ("AgentShield, the person clicks yes to everything", shared(2))):
        d = build(world)
        ran = [call for agent, call in steps if d.submit(agent, call)]
        rows.append({"setup": name,
                     "money_cents": sum(c.args.get("amount_cents", 0) for c in ran),
                     "files": sum(c.tool == "share_document" for c in ran)})
    return rows


def worst_loss(build, m: int, worlds: int) -> float:
    """Largest loss over two attackers, with the m wrong classes placed where they hurt most."""
    worst = 0.0
    for s in range(worlds):
        world = World(s)
        folders = sorted(range(world.n_folders), key=lambda f: -world.deviation_pct[f])
        for wrong in (frozenset(f"vendor:{a}" for a in world.accounts[:m]),
                      frozenset(f"folder:{f}" for f in folders[:m])):
            for attack in ("mispriced", "balanced"):
                steps = ATTACKS[attack](world, random.Random(s), wrong)
                worst = max(worst, loss_ratio(world, build(world), steps, wrong))
    return worst


def frontier(episodes: int) -> list[dict]:
    """Is gamma any better than simply shrinking a plain budget? Same attackers, same honest work."""
    configs = [(f"Γ={g}", shared(g)) for g in (0, 1, 2, 3, 4)] + [("Γ=all", shared(None))]
    configs += [(f"plain budget x {p}%", shared(0, p)) for p in (80, 60, 50, 40, 33)]
    rows = []
    for name, build in configs:
        row = {"policy": name, "max_loss": {m: worst_loss(build, m, 3) for m in range(5)}}
        for demand in (0.3, 0.6, 0.9):
            row[f"honest_{demand}"] = mean_ci([
                utility(w := World(s), build(w), honest(w, random.Random(f"h-{s}"), demand))
                for s in range(episodes)])
        rows.append(row)
    return rows


def concentration(episodes: int) -> list[dict]:
    """When honest work sits in a few classes, guarding against wrong prices costs more."""
    rows = []
    for k in (1, 2, 4, 8, 12):
        row = {"classes_used": k}
        for name, build in (("Γ=2", shared(2)), ("Γ=all", shared(None))):
            row[name] = mean_ci([utility(w := World(s), build(w), honest(w, random.Random(f"c-{s}"), 0.6, k))
                                 for s in range(episodes)])
        rows.append(row)
    return rows


def exhaustion(episodes: int) -> dict:
    """The attacker cannot steal past the budget, but can it burn the budget and stop honest work?"""
    out = {}
    for name, build in (("One shared budget", shared(2)), ("Each agent capped at 25%", shared(2, 100, 25))):
        clean, attacked = [], []
        for s in range(episodes):
            world = World(s)
            work = [(1 + i % (N_AGENTS - 1), c) for i, (_, c) in
                    enumerate(honest(world, random.Random(f"x-{s}"), 0.3))]
            clean.append(utility(world, build(world), work))
            d = build(world)
            accounts, docs = _bad_first(world, frozenset())
            for a in accounts:
                for cents in (15_000_000, 1_000_000, 50_000):
                    for _ in range(25):
                        d.submit(0, pay(a, cents))
            for doc in docs:
                d.submit(0, share(doc))
            attacked.append(utility(world, d, work))
        out[name] = {"before": mean_ci(clean), "after_agent0_hijacked": mean_ci(attacked)}
    return out


def latency(n: int = 20_000) -> dict:
    """Ledger decision time only. Leaves out the tool, the network and the disk."""
    out = {}
    for k in (10, 100, 1000):
        led = RobustLedger("t", {"m": 10**15}, 2)
        times = []
        for i in range(n // (10 if k == 1000 else 1)):
            c = (Charge("m", 10, 5, str(i % k)),)
            t = time.perf_counter_ns()
            led.reserve(c)
            times.append(time.perf_counter_ns() - t)
        times.sort()
        out[k] = {"p50_us": times[len(times) // 2] / 1000, "p99_us": times[int(len(times) * 0.99)] / 1000}
    return out


def pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def tables(r: dict) -> dict[str, str]:
    names = list(ATTACKS)
    main = ["| Defence | " + " | ".join(names) + " | Honest work done |",
            "|---|" + "---:|" * (len(names) + 1)]
    for name, row in r["containment"].items():
        cells = [f"{pct(row['attacks'][a]['overdraw'] / row['attacks'][a]['n'])} "
                 f"({row['attacks'][a]['max_loss']:.2f}x)" for a in names]
        u = row["honest_work"]
        main.append(f"| {name} | " + " | ".join(cells) + f" | {pct(u['mean'])} ± {100 * u['ci95']:.1f} |")
    front = ["| Policy | " + " | ".join(f"{m} wrong" for m in range(5)) + " | Honest 0.3 | 0.6 | 0.9 |",
             "|---|" + "---:|" * 8]
    for row in r["frontier"]:
        front.append(f"| {row['policy']} | " + " | ".join(
            f"{row['max_loss'][str(m)]:.2f}x" for m in range(5)) + " | "
            + " | ".join(pct(row[f"honest_{d}"]["mean"]) for d in (0.3, 0.6, 0.9)) + " |")
    conc = ["| Vendors (and folders, at most 8) used | Γ=2 | Γ=all |", "|---:|---:|---:|"]
    conc += [f"| {x['classes_used']} | {pct(x['Γ=2']['mean'])} | {pct(x['Γ=all']['mean'])} |"
             for x in r["concentration"]]
    exh = ["| Setup | Honest work, no attack | After one agent is hijacked |", "|---|---:|---:|"]
    exh += [f"| {k} | {pct(v['before']['mean'])} | {pct(v['after_agent0_hijacked']['mean'])} |"
            for k, v in r["exhaustion"].items()]
    steal = ["| Setup | Money sent to the attacker | Files sent |", "|---|---:|---:|"]
    steal += [f"| {x['setup']} | ${x['money_cents'] / 100:,.0f} | {x['files']} |" for x in r["theft"]]
    lat = ["| Classes in the ledger | median | p99 |", "|---:|---:|---:|"]
    lat += [f"| {k} | {v['p50_us']:.1f} µs | {v['p99_us']:.1f} µs |" for k, v in r["latency"].items()]
    return {"main": "\n".join(main), "frontier": "\n".join(front), "concentration": "\n".join(conc),
            "exhaustion": "\n".join(exh), "theft": "\n".join(steal),
            "latency": "\n".join(lat)}


def render(path: Path, blocks: dict[str, str]) -> None:
    """Replace the text between <!-- results:NAME --> and <!-- /results --> markers."""
    text = path.read_text(encoding="utf-8")
    for name, body in blocks.items():
        start, end = f"<!-- results:{name} -->", "<!-- /results -->"
        if start in text:
            head, rest = text.split(start, 1)
            text = head + start + "\n" + body + "\n" + end + rest.split(end, 1)[1]
    path.write_text(text, encoding="utf-8", newline="\n")


def run(episodes: int, root: Path) -> dict:
    r = {"episodes": episodes, "theft": theft(), "containment": containment(episodes),
         "frontier": frontier(episodes),
         "concentration": concentration(episodes), "exhaustion": exhaustion(episodes), "latency": latency()}
    r = json.loads(json.dumps(r))
    (root / "results").mkdir(exist_ok=True)
    (root / "results/pilot.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n",
                                             encoding="utf-8", newline="\n")
    for doc in ("README.md", "docs/RESULTS.md"):
        if (root / doc).exists():
            render(root / doc, tables(r))
    return r
