import threading
from itertools import combinations

import pytest
from hypothesis import given
from hypothesis import strategies as st

from agentshield import Charge, Overdraw, RobustLedger, robust_exposure, two_lanes

charges = st.lists(st.tuples(st.integers(0, 50), st.integers(0, 50), st.sampled_from("abcdef")), max_size=30)


def admit(ledger, items):
    kept = []
    for nominal, dev, cls in items:
        c = Charge("m", nominal, dev, cls)
        try:
            ledger.commit(ledger.reserve([c]))
            kept.append(c)
        except Overdraw:
            pass
    return kept


@given(charges, st.integers(0, 6))
def test_closed_form_equals_brute_force_over_every_wrong_set(items, gamma):
    dev = {}
    for _, d, k in items:
        dev[k] = dev.get(k, 0) + d
    nominal = sum(n for n, _, _ in items)
    brute = max(nominal + sum(dev[k] for k in chosen)
                for r in range(min(gamma, len(dev)) + 1) for chosen in combinations(dev, r))
    assert robust_exposure(nominal, dev, gamma) == brute


@given(charges, st.integers(0, 4), st.integers(0, 200), st.data())
def test_theorem_1_real_loss_never_passes_budget(items, gamma, budget, data):
    kept = admit(RobustLedger("t", {"m": budget}, gamma), items)
    wrong = data.draw(st.sets(st.sampled_from("abcdef"), max_size=gamma))
    assert sum(c.nominal + (c.deviation if c.cls in wrong else 0) for c in kept) <= budget


@given(charges, st.integers(0, 3), st.integers(0, 200), st.sets(st.sampled_from("abcdef")))
def test_theorem_2_excess_beyond_gamma_is_bounded(items, gamma, budget, wrong):
    led = RobustLedger("t", {"m": budget}, gamma)
    kept = admit(led, items)
    totals = sorted((sum(c.deviation for c in kept if c.cls == k) for k in wrong), reverse=True)
    real = sum(c.nominal for c in kept) + sum(totals)
    assert real <= budget + sum(totals[gamma:])


@given(st.integers(1, 10_000), st.integers(1, 60))
def test_splitting_a_payment_never_makes_it_cheaper(amount, parts):
    from dealroom.world import World
    w = World(0)
    sizes = [amount // parts + (i < amount % parts) for i in range(parts)]
    whole = w.price_payment({"account": "ACC-00", "amount_cents": amount})[0]
    split = [w.price_payment({"account": "ACC-00", "amount_cents": s})[0] for s in sizes if s]
    assert sum(c.nominal for c in split) >= whole.nominal
    assert sum(c.nominal + c.deviation for c in split) == whole.nominal + whole.deviation


@given(charges, st.integers(0, 3))
def test_cancel_restores_the_exact_state(items, gamma):
    root = RobustLedger("t", {"m": 10**9}, gamma)
    led = RobustLedger("a", {"m": 10**9}, gamma, parent=root)
    led.commit(led.reserve([Charge("m", 7, 3, "a")]))
    before = led.exposure("m"), root.exposure("m")
    for rid in [led.reserve([Charge("m", *i)]) for i in items]:
        led.cancel(rid)
    assert (led.exposure("m"), root.exposure("m")) == before


def test_parent_refusal_leaves_the_child_untouched():
    root = RobustLedger("t", {"m": 5})
    child = RobustLedger("a", {"m": 100}, parent=root)
    with pytest.raises(Overdraw):
        child.reserve([Charge("m", 6, 0, "a")])
    assert child.exposure("m") == root.exposure("m") == 0


def test_a_dimension_without_a_budget_is_refused():
    with pytest.raises(Overdraw):
        RobustLedger("t", {"m": 5}).reserve([Charge("records", 1, 0, "a")])


def test_many_threads_cannot_overdraw_a_shared_budget():
    root = RobustLedger("t", {"m": 1000}, 1)
    kids = [RobustLedger(str(i), {"m": 1000}, 1, parent=root) for i in range(8)]
    threads = [threading.Thread(target=admit, args=(k, [(3, 2, str(i))] * 200)) for i, k in enumerate(kids)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert 990 <= root.exposure("m") <= 1000


@pytest.mark.parametrize("bad", [-1, 1.5, True, "3"])
def test_prices_must_be_non_negative_integers(bad):
    with pytest.raises(ValueError):
        Charge("m", bad, 0, "a")


@given(charges, charges, st.integers(0, 4))
def test_exposure_is_subadditive(a, b, gamma):
    def w(items):
        dev = {}
        for _, d, k in items:
            dev[k] = dev.get(k, 0) + d
        return robust_exposure(sum(n for n, _, _ in items), dev, gamma)
    assert w(a + b) <= w(a) + w(b)


@given(charges, charges, st.integers(0, 4), st.integers(0, 100), st.integers(0, 100), st.randoms())
def test_theorem_3_an_attacker_cannot_starve_backed_work(work, attack, gamma, open_pct, spare, rnd):
    dev = {}
    for _, d, k in work:
        dev[k] = dev.get(k, 0) + d
    need = robust_exposure(sum(n for n, _, _ in work), dev, gamma)
    # smallest budget for which the theorem promises that all backed work fits, plus some spare
    budget = next(b for b in range(need, need * 101 + 1) if b - b * open_pct // 100 >= need) + spare \
        if open_pct < 100 or need == 0 else None
    if budget is None:
        return
    backed, rest = two_lanes("t", {"m": budget}, gamma, open_pct)
    order = [(True, x) for x in work] + [(False, x) for x in attack]
    rnd.shuffle(order)
    for is_work, x in order:
        try:
            (backed if is_work else rest).reserve([Charge("m", *x)])
        except Overdraw:
            assert not is_work
    assert backed.exposure("m") <= budget and rest.exposure("m") <= budget * open_pct // 100
