from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .audit import AuditLog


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
    live.add_argument("--model", required=True)
    live.add_argument("--api", choices=("ollama", "openai"), default="ollama")
    live.add_argument("--base-url", default="http://localhost:11434")
    live.add_argument("--seeds", type=int, default=3)
    live.add_argument("--out", type=Path, default=Path("results/live.json"))
    audit = sub.add_parser("audit-verify", help="check a decision log for edits")
    audit.add_argument("path", type=Path)
    audit.add_argument("--head", help="latest hash, kept elsewhere; also detects a truncated log")
    a = p.parse_args()
    if a.cmd == "pilot":
        from dealroom.experiments import run, tables
        print(tables(run(a.episodes, a.root))["main"])
    elif a.cmd == "bench":
        from dealroom.bench.study import run as run_bench
        print("\n\n".join(run_bench(a.deals, a.root).values()))
    elif a.cmd == "live":
        from dealroom.bench.llm import run_live
        print(run_live(a.model, a.base_url, a.api, a.seeds, a.out))
    else:
        entries = [json.loads(x) for x in a.path.read_text(encoding="utf-8").splitlines() if x]
        ok = AuditLog.verify(entries, a.head)
        print("ok" if ok else "BROKEN")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
