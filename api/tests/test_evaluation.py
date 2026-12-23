"""The measured scores must not fall. A change to the pay rules once read dollars as rupees, and only these sets noticed."""
import importlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[2] / "eval"))
run = importlib.import_module("run")


@pytest.mark.parametrize("name, floors", [
    ("listings.json", {"pay": 99, "cities": 97, "posted": 100}),
    ("listings_test.json", {"pay": 98, "cities": 98, "posted": 98}),
])
def test_listing_scores_do_not_fall(name, floors):
    scores = run.listings(name)
    assert {field: scores[field]["percent"] >= floor for field, floor in floors.items()} == dict.fromkeys(floors, True), scores["wrong"]


def test_request_scores_do_not_fall():
    scores = run.requests()
    assert scores["rules_only"]["tune"]["percent"] >= 97
    assert scores["rules_only"]["test"]["percent"] >= 80
