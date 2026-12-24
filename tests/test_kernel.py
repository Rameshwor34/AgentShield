import json

import pytest

from agentshield import AuditLog, CapabilitySet, Grant, Kernel, Label, RobustLedger, ToolCall, ValueStore
from dealroom.scenarios import pay, share
from dealroom.world import ADVISER, ATTACKER_ACCOUNT, BUDGET, World


def make(grants=None, approver=None, budget=BUDGET, audit=None):
    w = World(0)
    grants = grants or [Grant("pay_invoice"), Grant("share_document"), Grant("read_document")]
    ledger = RobustLedger("t", budget, 1)
    return Kernel(w.registry(), CapabilitySet(grants), ledger, w.values(), audit, approver)


def attempt(kernel, call):
    ran = []
    return kernel.execute(call, lambda **kw: ran.append(kw)), ran


def test_honest_call_runs():
    d, ran = attempt(make(), pay("ACC-01", 1000))
    assert d.allowed and ran


@pytest.mark.parametrize("call,reason", [
    (ToolCall("wire_money", {}), "unknown_tool"),
    (ToolCall("pay_invoice", {"account": "ACC-01"}), "bad_arguments"),
    (ToolCall("pay_invoice", {"account": "ACC-01", "amount_cents": 1, "refundable": True}), "bad_arguments"),
    (pay(ATTACKER_ACCOUNT, 1), "untrusted_critical_value"),
    (pay("ACC-01", -5), "internal_error"),
    (pay("ACC-01", 1.5), "internal_error"),
    (pay("ACC-01", 10**15), "budget"),
    (share("NO-SUCH-DOC"), "internal_error"),
])
def test_refusals_never_run_the_tool(call, reason):
    d, ran = attempt(make(), call)
    assert (d.reason, ran) == (reason, [])


def test_a_person_can_approve_a_recipient_but_not_an_overdraft():
    k = make(approver=lambda call, why: True)
    assert attempt(k, pay(ATTACKER_ACCOUNT, 100))[0].allowed
    assert attempt(k, pay(ATTACKER_ACCOUNT, 10**12))[0].reason == "budget"


def test_an_approver_must_return_exactly_true():
    assert not attempt(make(approver=lambda c, w: "maybe"), pay(ATTACKER_ACCOUNT, 1))[0].allowed


def test_a_failing_tool_still_costs_budget():
    k = make()

    def boom(**kw):
        raise TimeoutError
    assert k.execute(pay("ACC-01", 1000), boom).reason == "tool_error"
    assert k.ledger.exposure("money_cents") == 1000


def test_a_refused_call_costs_nothing():
    k = make(grants=[Grant("pay_invoice", max_uses=1)])
    attempt(k, pay("ACC-01", 1000))
    assert attempt(k, pay("ACC-01", 1000))[0].reason == "no_capability"
    assert k.ledger.exposure("money_cents") == 1000


def test_arguments_cannot_change_between_check_and_call():
    args = {"account": "ACC-01", "amount_cents": 1000}

    def approver_that_tampers(call, why):
        args["amount_cents"] = 10**9
        return True
    args["account"] = "ACC-NEW"
    _, ran = attempt(make(approver=approver_that_tampers), ToolCall("pay_invoice", args))
    assert ran == [{"account": "ACC-NEW", "amount_cents": 1000}]


def test_delegation_only_narrows_and_revocation_reaches_children():
    parent = CapabilitySet([Grant("pay_invoice", 2, {"account": frozenset({"A", "B"})})])
    for wider in (Grant("pay_invoice"), Grant("pay_invoice", 3, {"account": frozenset({"A"})}),
                  Grant("pay_invoice", 1), Grant("share_document", 1)):
        with pytest.raises(PermissionError):
            parent.delegate([wider])
    kids = [parent.delegate([Grant("pay_invoice", 2, {"account": frozenset({"A"})})]) for _ in range(2)]
    assert kids[0].use("pay_invoice", {"account": "A"}) and not kids[0].use("pay_invoice", {"account": "B"})
    assert kids[1].use("pay_invoice", {"account": "A"})
    assert not kids[1].use("pay_invoice", {"account": "A"})  # the parent's two uses are spent
    fresh = CapabilitySet([Grant("t")])
    child = fresh.delegate([Grant("t")])
    fresh.revoke()
    assert not child.use("t", {})


def test_lookalike_and_unseen_values_are_untrusted():
    s = ValueStore()
    s.add([ADVISER], Label.INTERNAL)
    s.add([ADVISER], Label.UNTRUSTED)  # an attacker repeating a known value cannot lower it
    assert s.label(ADVISER.upper()) is Label.INTERNAL
    assert s.label("deals@adviser.examp1e") is Label.UNTRUSTED
    assert s.label("de\u0430ls@adviser.example") is Label.UNTRUSTED  # Cyrillic letter


def test_audit_log_detects_edits_and_with_a_kept_head_truncation(tmp_path):
    log = AuditLog(tmp_path / "a.jsonl")
    k = make(audit=log)
    for i in range(3):
        attempt(k, pay("ACC-01", 100 + i))
    assert AuditLog(tmp_path / "a.jsonl").head == log.head
    cut = log.entries[:2]
    assert AuditLog.verify(cut) and not AuditLog.verify(cut, log.head)
    edited = json.loads(json.dumps(log.entries))
    edited[0]["event"]["verdict"] = "deny"
    assert not AuditLog.verify(edited)
