"""A tiny MCP tool server for the gateway tests. It writes every call that reaches it to a file."""

import json
import sys

for line in sys.stdin:
    m = json.loads(line)
    if m.get("method") == "tools/call":
        with open(sys.argv[1], "a", encoding="utf-8") as f:
            f.write(json.dumps(m["params"]) + "\n")
        if m["params"]["name"] == "crash":
            sys.exit(1)
        result = {"content": [{"type": "text", "text": "done"}]}
    elif m.get("method") == "tools/list":
        result = {"tools": [{"name": n} for n in ("pay", "read", "delete_everything", "crash")]}
    elif m.get("id") is None:
        continue
    else:
        result = {"echo": m.get("method")}
    print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": result}), flush=True)
