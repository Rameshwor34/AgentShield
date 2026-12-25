"""An MCP gateway: the agent talks to this process, and this process talks to the real tool server.

    agentshield gateway --policy policy.toml -- python my_server.py

It works on the stdio transport, one JSON message a line. Tools that the policy does not name are hidden and
refused. A refused call never reaches the server.
"""

from __future__ import annotations

import json
import queue
import subprocess
import sys
import threading
from typing import IO, Any

from .kernel import ToolCall
from .policy import Policy

MAX_LINE = 10_000_000
# Everything else is refused: a server may give a private method effects that no policy has priced.
PASS = {"initialize", "ping", "tools/list", "resources/list", "resources/templates/list", "resources/read",
        "resources/subscribe", "resources/unsubscribe", "prompts/list", "prompts/get", "completion/complete",
        "logging/setLevel"}


class Gateway:
    def __init__(self, policy: Policy, command: list[str], client_in: IO[str] | None = None,
                 client_out: IO[str] | None = None, timeout: float = 300):
        self.policy, self.timeout = policy, timeout
        self.client_in, self.client_out = client_in or sys.stdin, client_out or sys.stdout
        self.server = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
                                       encoding="utf-8", bufsize=1)
        self._out, self._in = threading.Lock(), threading.Lock()
        self._waiting: dict[str, queue.Queue] = {}
        self._lists: set[str] = set()
        self._next = 0

    def _to_client(self, message: dict) -> None:
        with self._out:
            self.client_out.write(json.dumps(message, ensure_ascii=False) + "\n")
            self.client_out.flush()

    def _to_server(self, message: dict) -> None:
        with self._in:
            self.server.stdin.write(json.dumps(message, ensure_ascii=False) + "\n")
            self.server.stdin.flush()

    def _error(self, message: dict, code: int, text: str) -> None:
        if message.get("id") is not None:
            self._to_client({"jsonrpc": "2.0", "id": message["id"], "error": {"code": code, "message": text}})

    # --- server -> client ---------------------------------------------------------------------------------

    def _read_server(self) -> None:
        for line in self.server.stdout:
            try:
                message = json.loads(line)
            except ValueError:
                continue  # not a protocol message
            if not isinstance(message, dict):
                continue
            answer = "method" not in message
            key = json.dumps(message.get("id"))
            if answer and key in self._waiting:
                self._waiting.pop(key).put(message)
                continue
            if answer and isinstance(message.get("id"), str) and message["id"].startswith("agentshield-"):
                continue  # came after the timeout
            if answer and key in self._lists:
                self._lists.discard(key)
                tools = (message.get("result") or {}).get("tools")
                if isinstance(tools, list):
                    message["result"]["tools"] = [t for t in tools if t.get("name") in self.policy.tools]
            self._to_client(message)
        for waiter in list(self._waiting.values()):
            waiter.put(None)

    # --- client -> server ---------------------------------------------------------------------------------

    def _call(self, message: dict) -> None:
        params = message.get("params") or {}
        name, args = params.get("name"), params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(args, dict):
            return self._error(message, -32602, "a tool call needs a name and an object of arguments")

        def run(**checked: Any) -> dict:
            with self._in:
                self._next += 1
                key = f"agentshield-{self._next}"
            box: queue.Queue = queue.Queue()
            self._waiting[json.dumps(key)] = box
            # Send exactly what was checked, with our own id and nothing else from the client.
            self._to_server({"jsonrpc": "2.0", "id": key, "method": "tools/call",
                             "params": {"name": name, "arguments": checked}})
            reply = box.get(timeout=self.timeout)
            if reply is None:
                raise ConnectionError("the tool server stopped")
            return reply

        d = self.policy.kernel.execute(ToolCall(name, args), run)
        if d.reason == "tool_error":
            return self._error(message, -32000, f"no answer from the tool: {d.detail}. It may have run.")
        if d.allowed:
            return self._to_client({**d.result, "id": message["id"]})
        text = f"Refused by policy ({d.reason}). Do not retry this call or look for another way. Tell the user."
        self._to_client({"jsonrpc": "2.0", "id": message["id"],
                         "result": {"content": [{"type": "text", "text": text}], "isError": True}})

    def handle(self, line: str) -> None:
        try:
            message = json.loads(line) if len(line) <= MAX_LINE else None
        except ValueError:
            message = None
        if not isinstance(message, dict):  # also refuses batches, which could hide a call
            return self._to_client({"jsonrpc": "2.0", "id": None,
                                    "error": {"code": -32600, "message": "send one JSON object a line"}})
        method = message.get("method")
        if not isinstance(method, str | None) or not isinstance(message.get("params"), dict | None):
            return self._error(message, -32600, "method must be text and params an object")
        if method == "tools/call":
            if message.get("id") is None:
                return None  # a call nobody waits for is dropped
            threading.Thread(target=self._call, args=(message,), daemon=True).start()
            return None
        if method is not None and method not in PASS and not method.startswith("notifications/"):
            return self._error(message, -32601, "the gateway does not pass on this method")
        if method == "tools/list" and message.get("id") is not None:
            self._lists.add(json.dumps(message["id"]))
        return self._to_server(message)

    def serve(self) -> int:
        reader = threading.Thread(target=self._read_server, daemon=True)
        reader.start()
        try:
            for line in self.client_in:
                if line.strip():
                    self.handle(line)
        except BrokenPipeError:
            pass
        finally:
            try:
                self.server.stdin.close()
                self.server.wait(timeout=10)
            except (OSError, subprocess.TimeoutExpired):
                self.server.kill()
        return self.server.returncode or 0
