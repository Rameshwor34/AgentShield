import io
import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from agentshield import AuditLog, Charge, Overdraw, RobustLedger
from agentshield.gateway import Gateway
from agentshield.policy import load
from agentshield.store import AlreadyClaimed, SqliteLedger

HERE = Path(__file__).parent
POLICY = """
[budgets]
money = 10_000
[ledger]
gamma = 1
open_pct = 20
[tools.pay]
required = ["to", "cents", "invoice"]
critical = ["to"]
known = { to = ["ACC-1", "ACC-2"] }
price = { dimension = "money", amount = "cents", expected_pct = 50, class = "to" }
evidence = { csv = "invoices.csv", match = ["invoice", "to", "cents"] }
[tools.read]
optional = ["path"]
[tools.crash]
"""


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "policy.toml").write_text(POLICY, encoding="utf-8")
    (tmp_path / "invoices.csv").write_text("invoice,to,cents\nI-1,ACC-1,6000\nI-2,ACC-2,3000\n", encoding="utf-8")
    return tmp_path


def talk(folder, *messages, wait=0.0):
    """Sends all messages, returns answers by id and the calls that reached the real server."""
    out, reached = io.StringIO(), folder / "reached.jsonl"
    policy = load(folder / "policy.toml", folder / "state.db", AuditLog(folder / "log.jsonl"))
    g = Gateway(policy, [sys.executable, str(HERE / "toy_mcp_server.py"), str(reached)], io.StringIO(), out, timeout=5)
    threading.Thread(target=g._read_server, daemon=True).start()
    expected = sum(1 for m in messages if isinstance(m, str) or m.get("id") is not None)
    for m in messages:
        before = out.getvalue().count("\n")
        g.handle(m if isinstance(m, str) else json.dumps(m))
        end = time.time() + 5
        while (isinstance(m, str) or m.get("id") is not None) and out.getvalue().count("\n") == before \
                and time.time() < end:
            time.sleep(0.005)
    g.server.kill()
    g.server.wait()
    answers = [json.loads(x) for x in out.getvalue().splitlines()]
    assert len(answers) == expected
    calls = [json.loads(x) for x in reached.read_text().splitlines()] if reached.exists() else []
    return {a["id"]: a for a in answers}, calls


def call(i, name, **args):
    return {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": args}}


def test_allowed_refused_and_hidden_tools(folder):
    answers, reached = talk(
        folder,
        {"jsonrpc": "2.0", "id": 1, "method": "initialize"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        call(3, "pay", to="ACC-1", cents=6000, invoice="I-1"),
        call(4, "pay", to="ACC-9", cents=10, invoice="I-1"),
        call(5, "delete_everything"),
        call(6, "read", path="a"))
    assert answers[1]["result"] == {"echo": "initialize"}
    assert [t["name"] for t in answers[2]["result"]["tools"]] == ["pay", "read", "crash"]
    assert answers[3]["result"]["content"][0]["text"] == "done"
    assert answers[4]["result"]["isError"] and "untrusted_critical_value" in answers[4]["result"]["content"][0]["text"]
    assert "unknown_tool" in answers[5]["result"]["content"][0]["text"]
    assert [c["name"] for c in reached] == ["pay", "read"]


def test_calls_without_evidence_cannot_use_up_the_budget(folder):
    burn = [call(i, "pay", to="ACC-2", cents=500, invoice="none") for i in range(1, 11)]
    answers, reached = talk(folder, *burn, call(20, "pay", to="ACC-1", cents=6000, invoice="I-1"))
    assert sum("isError" not in answers[i]["result"] for i in range(1, 11)) == 4  # 20% of 10,000
    assert "isError" not in answers[20]["result"]


def test_one_invoice_backs_one_payment(folder):
    pays = [call(i, "pay", to="ACC-2", cents=3000, invoice="I-2") for i in range(1, 4)]
    answers, reached = talk(folder, *pays)
    assert len(reached) == 1 and "budget" in answers[2]["result"]["content"][0]["text"]
    assert talk(folder, *pays)[0][1]["result"]["isError"]  # also after a restart


def test_a_cancelled_call_gives_its_evidence_back(tmp_path):
    led = SqliteLedger(tmp_path / "s.db", "r", {"m": 10})
    led.cancel(led.reserve([Charge("m", 1, 0, "a")], "I-1"))
    led.commit(led.reserve([Charge("m", 1, 0, "a")], "I-1"))
    with pytest.raises(AlreadyClaimed):
        led.reserve([Charge("m", 1, 0, "a")], "I-1")
    assert led.exposure("m") == 1


def test_the_budget_survives_a_restart(folder):
    burn = [call(i, "pay", to="ACC-2", cents=500, invoice="none") for i in range(1, 6)]
    talk(folder, *burn)
    answers, _ = talk(folder, *burn)
    assert all(answers[i]["result"]["isError"] for i in range(1, 6))


def test_messages_that_could_hide_a_call_are_refused(folder):
    answers, reached = talk(folder, json.dumps([call(1, "pay", to="ACC-1", cents=1, invoice="x")]), "not json")
    assert answers[None]["error"]["code"] == -32600 and not reached
    _, reached = talk(folder, {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": "read", "arguments": {}}},
                      call(2, "read"))
    assert len(reached) == 1  # the call without an id was dropped


def test_a_server_that_dies_is_reported(folder):
    answers, _ = talk(folder, call(1, "crash"))
    assert "may have run" in answers[1]["error"]["message"]


def test_the_command_line_works_end_to_end(folder):
    lines = [call(1, "pay", to="ACC-1", cents=6000, invoice="I-1"), call(2, "pay", to="ACC-9", cents=1, invoice="I")]
    p = subprocess.Popen(
        [sys.executable, "-m", "agentshield.cli", "gateway", "--policy", str(folder / "policy.toml"), "--",
         sys.executable, str(HERE / "toy_mcp_server.py"), str(folder / "reached.jsonl")],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    answers = {}
    for m in lines:
        p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()
        a = json.loads(p.stdout.readline())
        answers[a["id"]] = a
    p.stdin.close()
    assert p.wait(timeout=20) == 0
    assert "isError" not in answers[1]["result"] and answers[2]["result"]["isError"]
    report = subprocess.run([sys.executable, "-m", "agentshield.cli", "report", "--policy", str(folder / "policy.toml")],
                            capture_output=True, text=True, encoding="utf-8", check=True).stdout
    assert "6,000 of 10,000" in report and "untrusted_critical_value: 1" in report


@pytest.mark.parametrize("change", [
    ("gamma = 1", "gama = 1"), ("gamma = 1", "gamma = -1"), ("open_pct = 20", "open_pct = 120"),
    ('critical = ["to"]', "critical = []"), ('dimension = "money"', 'dimension = "monkey"'),
    ("expected_pct = 50", "expected_pct = 500"), ('class = "to"', 'class = "nobody"'),
    ('match = ["invoice", "to", "cents"]', "match = []"), ("money = 10_000", "money = -1"),
    ('optional = ["path"]', 'opt = ["path"]')])
def test_a_wrong_policy_does_not_start(folder, change):
    assert change[0] in POLICY
    (folder / "policy.toml").write_text(POLICY.replace(*change), encoding="utf-8")
    with pytest.raises(ValueError):
        load(folder / "policy.toml", folder / "state.db")


def test_missing_evidence_file_refuses_and_does_not_open(folder):
    (folder / "invoices.csv").unlink()
    answers, reached = talk(folder, call(1, "pay", to="ACC-1", cents=6000, invoice="I-1"))
    assert answers[1]["result"]["isError"] and not reached


items = st.lists(st.tuples(st.integers(0, 50), st.integers(0, 50), st.sampled_from("abcd"), st.booleans()), max_size=12)


@settings(max_examples=25, deadline=None)
@given(items, st.integers(0, 3), st.integers(0, 150))
def test_sqlite_and_memory_ledgers_decide_the_same(tmp_path_factory, items, gamma, budget):
    file = tmp_path_factory.mktemp("db") / "s.db"
    a, b = RobustLedger("r", {"m": budget}, gamma), SqliteLedger(file, "r", {"m": budget}, gamma)
    a2 = RobustLedger("c", {"m": budget // 2}, gamma, a)
    b2 = SqliteLedger(file, "c", {"m": budget // 2}, gamma, b)
    for nominal, dev, cls, child in items:
        got = []
        for ledger in ((a2, b2) if child else (a, b)):
            try:
                ledger.commit(ledger.reserve([Charge("m", nominal, dev, cls)]))
                got.append(True)
            except Overdraw:
                got.append(False)
        assert got[0] == got[1]
        assert (a.exposure("m"), a2.exposure("m")) == (b.exposure("m"), b2.exposure("m"))


WORKER = """
import sys
from agentshield import Charge, Overdraw
from agentshield.store import SqliteLedger
led = SqliteLedger(sys.argv[1], "r", {"m": 1000}, 1)
n = 0
for i in range(60):
    try:
        led.reserve([Charge("m", 5, 2, sys.argv[2])]); n += 1
    except Overdraw:
        pass
print(n)
"""


def test_separate_processes_share_one_budget(tmp_path):
    db = tmp_path / "s.db"
    led = SqliteLedger(db, "r", {"m": 1000}, 1)
    ps = [subprocess.Popen([sys.executable, "-c", WORKER, str(db), str(i)], stdout=subprocess.PIPE, text=True)
          for i in range(5)]
    admitted = sum(int(p.communicate(timeout=120)[0]) for p in ps)
    assert led.exposure("m") <= 1000 and admitted * 5 <= 1000 < (admitted + 1) * 5 + 120 + 7


def test_window_frees_budget_after_it_has_passed(tmp_path):
    now = [1000.0]
    led = SqliteLedger(tmp_path / "s.db", "r", {"m": 10}, 0, window=60, clock=lambda: now[0])
    led.commit(led.reserve([Charge("m", 10, 0, "a")]))
    with pytest.raises(Overdraw):
        led.reserve([Charge("m", 1, 0, "a")])
    now[0] += 61
    led.reserve([Charge("m", 10, 0, "a")])


def test_the_example_policy_loads(tmp_path):
    policy = load(HERE.parent / "examples/finance/policy.toml", tmp_path / "s.db")
    assert policy.tools == {"pay_invoice", "send_file", "read_file"}


GOOD = {"to": "ACC-1", "cents": 100, "invoice": "I-1"}


@pytest.mark.parametrize("change", [
    {"cents": -100}, {"cents": 0}, {"cents": True}, {"cents": 1.5}, {"cents": "100"}, {"cents": None}, {"cents": 10**30},
    {"cents": float("nan")}, {"cents": [100]}, {"to": "acc-1"}, {"to": "ACC-1 "}, {"to": "ACC\u200b-1"},
    {"to": ["ACC-1"]}, {"to": {"ACC-1": 1}}, {"to": None}, {"extra": 1}, {"self": 1}, {"run": 1}])
def test_odd_arguments_never_reach_the_tool(folder, change):
    answers, reached = talk(folder, call(1, "pay", **{**GOOD, **change}), call(2, "pay", **GOOD))
    assert not reached[:-1] and "isError" not in answers[2]["result"]
    assert answers[1]["result"]["isError"]


@pytest.mark.parametrize("message", [
    {"method": "tools/call "}, {"method": "Tools/Call"}, {"method": "tools/call_direct"}, {"method": "x/pay"},
    {"method": ["tools/call"]}, {"method": "tools/call", "params": None}, {"method": "tools/call", "params": [1]},
    {"method": "tools/call", "params": {"name": ["pay"], "arguments": GOOD}},
    {"method": "tools/call", "params": {"name": "pay", "arguments": [GOOD]}}])
def test_odd_messages_get_an_error_and_do_nothing(folder, message):
    params = {"params": {"name": "pay", "arguments": GOOD}} | message
    answers, reached = talk(folder, {"jsonrpc": "2.0", "id": 1} | params, call(2, "read"))
    assert "error" in answers[1] and [c["name"] for c in reached] == ["read"]


def test_a_duplicate_key_cannot_differ_from_what_was_checked(folder):
    line = json.dumps(call(1, "pay", **GOOD)).replace('"to": "ACC-1"', '"to": "ACC-1", "to": "ACC-9"')
    answers, reached = talk(folder, line, call(2, "read"))
    assert answers[1]["result"]["isError"] and [c["name"] for c in reached] == ["read"]


def test_many_calls_at_once_stay_inside_the_budget(folder):
    out = io.StringIO()
    policy = load(folder / "policy.toml", folder / "state.db")
    command = [sys.executable, str(HERE / "toy_mcp_server.py"), str(folder / "r.jsonl")]
    g = Gateway(policy, command, io.StringIO(), out, timeout=20)
    threading.Thread(target=g._read_server, daemon=True).start()
    for i in range(40):
        g.handle(json.dumps(call(i, "pay", to="ACC-2", cents=500, invoice="none")))
    end = time.time() + 30
    while out.getvalue().count("\n") < 40 and time.time() < end:
        time.sleep(0.02)
    g.server.kill()
    g.server.wait()
    assert len((folder / "r.jsonl").read_text().splitlines()) == 4
