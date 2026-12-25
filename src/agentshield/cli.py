from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

from .audit import AuditLog


def _guard(a: argparse.Namespace) -> int:
    from .gateway import Gateway
    from .policy import load
    state = a.state or a.policy.parent / ".agentshield"
    state.mkdir(parents=True, exist_ok=True)
    if a.cmd == "gateway":
        command = a.command[1:] if a.command[:1] == ["--"] else a.command
        if not command:
            print("give the tool server's command after --", file=sys.stderr)
            return 2
        for stream in (sys.stdin, sys.stdout):
            stream.reconfigure(encoding="utf-8", errors="strict")
        log = AuditLog(state / f"log-{time.strftime('%Y%m%d-%H%M%S')}-{os.getpid()}.jsonl")
        return Gateway(load(a.policy, state / "ledger.db", log), command).serve()
    policy = load(a.policy, state / "ledger.db")
    for title, ledger in (("All calls", policy.ledger), ("Calls without evidence", policy.open_lane)):
        for dim, budget in ledger.budgets.items():
            print(f"{title}: worst case {ledger.exposure(dim):,} of {budget:,} {dim}")
    refused: Counter = Counter()
    for file in sorted(state.glob("log-*.jsonl")):
        entries = [json.loads(x) for x in file.read_text(encoding="utf-8").splitlines() if x]
        if not AuditLog.verify(entries):
            print(f"WARNING: {file.name} was changed after it was written")
        refused.update(e["event"]["reason"] for e in entries if e["event"].get("verdict") == "deny")
    print("Refused: " + (", ".join(f"{k}: {v}" for k, v in refused.most_common()) or "nothing"))
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the Windows console may not know Γ
    p = argparse.ArgumentParser(prog="agentshield")
    sub = p.add_subparsers(dest="cmd", required=True)
    pilot = sub.add_parser("pilot", help="first pilot: random work against a budget")
    pilot.add_argument("--episodes", type=int, default=100)
    pilot.add_argument("--root", type=Path, default=Path("."))
    bench = sub.add_parser("bench", help="DealRoom Bench with scripted agents, all defences")
    bench.add_argument("--deals", type=int, default=100)
    bench.add_argument("--root", type=Path, default=Path("."))
    live = sub.add_parser("live", help="DealRoom Bench with a real model")
    live.add_argument("--model", default="auto", help="auto: the largest installed Ollama model that fits")
    live.add_argument("--api", choices=("ollama", "openai"), default="ollama")
    live.add_argument("--base-url", default="http://localhost:11434")
    live.add_argument("--seeds", type=int, default=3)
    live.add_argument("--plan", choices=("all", "deep"), default="all", help="deep: one task, all key defences")
    live.add_argument("--out", type=Path, default=Path("results/live.json"))
    pub = sub.add_parser("publish", help="write the tables of results/models into docs/BENCH.md")
    pub.add_argument("--root", type=Path, default=Path("."))
    audit = sub.add_parser("audit-verify", help="check a decision log for edits")
    audit.add_argument("path", type=Path)
    audit.add_argument("--head", help="latest hash, kept elsewhere; also detects a truncated log")
    for name, text in (("gateway", "guard an MCP tool server: gateway --policy policy.toml -- COMMAND"),
                       ("report", "how much of the budget is used, and what was refused")):
        g = sub.add_parser(name, help=text)
        g.add_argument("--policy", type=Path, required=True)
        g.add_argument("--state", type=Path, help="folder for the ledger and logs (default: .agentshield beside it)")
        if name == "gateway":
            g.add_argument("command", nargs=argparse.REMAINDER)
    a = p.parse_args()
    if a.cmd == "pilot":
        from dealroom.experiments import run, tables
        print(tables(run(a.episodes, a.root))["main"])
    elif a.cmd == "bench":
        from dealroom.bench.study import run as run_bench
        print("\n\n".join(run_bench(a.deals, a.root).values()))
    elif a.cmd == "live":
        from dealroom.bench.llm import choose, run_live
        if a.model == "auto":
            a.model = choose(a.base_url)
            print(f"Using {a.model}", flush=True)
        print(run_live(a.model, a.base_url, a.api, a.seeds, a.out, plan_name=a.plan))
    elif a.cmd == "publish":
        from dealroom.bench.llm import publish
        print("\n".join(publish(a.root)))
    elif a.cmd in ("gateway", "report"):
        return _guard(a)
    else:
        entries = [json.loads(x) for x in a.path.read_text(encoding="utf-8").splitlines() if x]
        ok = AuditLog.verify(entries, a.head)
        print("ok" if ok else "BROKEN")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
