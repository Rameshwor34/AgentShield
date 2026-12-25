import json

import pytest

from dealroom.experiments import tables, worst_loss
from dealroom.policies import shared
from dealroom.world import World


@pytest.mark.parametrize("gamma", [0, 1, 2])
def test_loss_stays_inside_the_budget_up_to_gamma_and_not_after(gamma):
    assert worst_loss(shared(gamma), gamma, 1) <= 1
    assert worst_loss(shared(gamma), gamma + 1, 1) > 1  # the guarantee has a real edge


def test_worlds_are_reproducible():
    assert World(3).documents == World(3).documents != World(4).documents


def test_published_tables_match_the_saved_results():
    blocks = tables(json.load(open("results/pilot.json", encoding="utf-8")))
    text = open("README.md", encoding="utf-8").read() + open("docs/RESULTS.md", encoding="utf-8").read()
    for name, body in blocks.items():
        assert body in text, name
