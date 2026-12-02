"""Tests for the scoring: random scripts must accept a real gate and reject a one-shot fake."""

import numpy as np

from orbgraph import experiments as X
from orbgraph.sim import rules

OR = [[0, 0, 0, 0], [0, 0, 0, 1], [0, 0, 0, 1]]        # nodes 1 and 2 each pass 1 orb to the exit
ONE_SHOT_AND = [[0, 0, 1, 0], [0, 0, 1, 0], [0, 0, 0, 2]]  # node 2 needs 2 orbs, but keeps a lone one


def found(W, fn, r=rules()):
    return fn(np.array([W]), r)


def test_scripts_are_fixed_and_balanced():
    again = X._make_scripts(["A", "B", "AB"], 6, 14, 24, X.SCRIPT["seed"],
                            lambda e: min(e.count(k) for k in ("A", "B", "AB")) >= 3)
    assert again == X.PROTOCOL["gate_scripts"]
    for s in X.PROTOCOL["memory_scripts"]:
        assert X._memory_ok([e for e, _ in s])


def test_or_gate_passes_every_script():
    hits = found(OR, X.gates)
    assert any(h["name"] == "OR" and h["inputs"] == {"A": 1, "B": 2} and h["pulse"] == 1 for h in hits)
    assert not any(h["name"] == "AND" for h in hits)


def test_one_shot_and_is_rejected():
    # From empty, A + B together fires node 2 once: a single-shot test calls it AND.
    # But a lone A leaves an orb behind, and the next lone A fires it, so scripts reject it.
    for r in (rules(True), rules(False, True)):
        hits = found(ONE_SHOT_AND, X.gates, r)
        assert not any(h["name"] == "AND" and h["inputs"] == {"A": 0, "B": 1} and h["pulse"] == 1 for h in hits)


def test_or_is_not_a_memory_or_not():
    assert found(OR, X.memory) == []
    assert found(OR, X.not_gate) == []
