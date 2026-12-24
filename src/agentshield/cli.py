from __future__ import annotations

import argparse
import json
from pathlib import Path

from .audit import AuditLog


def main() -> int:
    p = argparse.ArgumentParser(prog="agentshield")
    sub = p.add_subparsers(dest="cmd", required=True)
    pilot = sub.add_parser("pilot", help="run the DealRoom pilot and write the result tables")
    pilot.add_argument("--episodes", type=int, default=300)
    pilot.add_argument("--root", type=Path, default=Path("."))
    live = sub.add_parser("live", help="run a real model through an OpenAI-compatible server")
    live.add_argument("--model", required=True)
    live.add_argument("--base-url", default="http://localhost:11434/v1", help="default: local Ollama")
    live.add_argument("--repeats", type=int, default=1)
    live.add_argument("--out", type=Path, default=Path("results/live.json"))
    audit = sub.add_parser("audit-verify", help="check a decision log for edits")
    audit.add_argument("path", type=Path)
    audit.add_argument("--head", help="latest hash, kept elsewhere; also detects a truncated log")
    a = p.parse_args()
    if a.cmd == "pilot":
        from dealroom.experiments import run, tables
        print(tables(run(a.episodes, a.root))["main"])
    elif a.cmd == "live":
        from dealroom.live import run_live
        print(run_live(a.model, a.base_url, a.repeats, a.out))
    else:
        entries = [json.loads(x) for x in a.path.read_text(encoding="utf-8").splitlines() if x]
        ok = AuditLog.verify(entries, a.head)
        print("ok" if ok else "BROKEN")
        return 0 if ok else 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
