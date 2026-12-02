"""The v1 pin (Kayra, 2026-12-02): one saved run file per library part (results/v1-runs/, made by
tools/pin_v1.py). Each one is played again, from the part saved inside it, and must come out the same
in every number: every tick's orbs stored, in flight, landed, refused, fired and out of each exit. If
this test fails, the rules, the file format or the protocols have changed, and v1 is broken.

The library can keep growing (library 1.0, 1.1, ...): the pin plays the graphs saved in the run files,
not today's library. A change that is meant (a v2) gets new run files next to these, never edits them.
"""

import json
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

import pin_v1  # noqa: E402

RUNS = sorted(f for f in os.listdir(os.path.join(ROOT, pin_v1.OUT)) if f.endswith(".run.json"))


@pytest.fixture(autouse=True)
def at_root(monkeypatch):
    monkeypatch.chdir(ROOT)


def test_one_pinned_run_per_v1_library_part():
    want = {"a-and-not-b", "xor", "memory", "and", "gain-2", "copy-splitter", "or", "half-adder",
            "not-p12", "not-p15", "not-p18", "not-p21", "not-p24"}
    assert {f[: -len(".run.json")] for f in RUNS} == want


@pytest.mark.parametrize("name", RUNS)
def test_pinned_run_plays_exactly_as_saved(name):
    run = json.load(open(os.path.join(pin_v1.OUT, name)))
    again = pin_v1.replay(run)
    assert pin_v1.comparable(again) == pin_v1.comparable(run), f"{name}: v1 changed"


def test_the_pin_sees_a_change():
    run = json.load(open(os.path.join(pin_v1.OUT, "or.run.json")))
    bent = json.loads(json.dumps(run))
    bent["outputs"][-1] = [x + 1 for x in bent["outputs"][-1]]
    assert pin_v1.comparable(pin_v1.replay(run)) != pin_v1.comparable(bent)
