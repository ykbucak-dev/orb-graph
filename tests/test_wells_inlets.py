"""Wells and inlets (Kayra, 2026-11-26). Run with:  python -m pytest -q

- a well (n, k) sends n orbs from the reservoir every k ticks, as one packet that lands like any other;
- with the "inlet" rule, input orbs also land as packets (room, fit, bounce) instead of being dropped
  straight into the node;
- the numpy simulator, the plain reference and the compiled tick agree tick for tick, and the books
  balance every tick (the reservoir included);
- the compiled score agrees with the plain numpy check on graphs with wells.
"""

import numpy as np
import pytest

from orbgraph import evolve as E
from orbgraph import fasttest as F
from orbgraph import reference
from orbgraph.sim import Batch, join_graph, keep_code, push_code, rule_set, rules, split_graph

RULES = [rules(inputs="inlet"), rules(overflow="fit", inputs="inlet"), rules(overflow="fit"), rules(),
         rules(False, True, inputs="inlet"), rules(False, False, 3, "one", inputs="inlet"),
         rules(True, True, 2, "all", overflow="fit", inputs="inlet")]


def _random(rng, N):
    W = rng.integers(0, 4, (N, N + 1)) * (rng.random((N, N + 1)) < 0.5)
    R = rng.integers(-2, N + 1, (N, N)) * (rng.random((N, N)) < 0.5)
    wells = np.stack([rng.integers(0, 4, N), rng.integers(0, 5, N)], 1) * (rng.random((N, 1)) < 0.5)
    return W, R, wells


@pytest.mark.parametrize("r", RULES)
def test_batch_matches_reference_with_wells_and_inlets(r):
    rng = np.random.default_rng(41)
    for trial in range(40):
        N = int(rng.integers(2, 6))
        W, R, wells = _random(rng, N)
        b = Batch(W, r, R=R, wells=wells)
        ref = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": int(b.reservoir[0])}
        for t in range(60):
            x = rng.integers(0, 4, N) * (rng.random(N) < 0.3)
            out = b.step(x[None])[0].tolist()
            b.check_books()
            assert out == reference.step(W.tolist(), r, ref, x.tolist(), R.tolist(), wells.tolist()), (trial, t)
            assert b.stored[0].tolist() == ref["stored"] and b.reservoir[0] == ref["reservoir"], (trial, t)


@pytest.mark.parametrize("r", RULES)
def test_compiled_tick_matches_reference_with_wells_and_inlets(r):
    rng = np.random.default_rng(42)
    for trial in range(40):
        N = int(rng.integers(2, 6))
        W, R, wells = _random(rng, N)
        M = join_graph(W, R, wells)
        T = W.sum(1).astype(np.int64)
        st, Q = np.zeros(N, np.int64), np.zeros(N, np.int64)
        FL, BF, RT = np.zeros((2, N, N), np.int64), np.zeros((2, N, N), np.int64), np.zeros((2, N), np.int64)
        ref = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**9}
        p = 0
        for t in range(60):
            x = (rng.integers(0, 4, N) * (rng.random(N) < 0.3)).astype(np.int64)
            o = F._tick(M, N, T, st, Q, FL, BF, RT, p, x, push_code(r), keep_code(r), t)
            p = 1 - p
            assert o == reference.step(W.tolist(), r, ref, x.tolist(), R.tolist(), wells.tolist())[0], (trial, t)
            assert st.tolist() == ref["stored"], (trial, t)


def test_compiled_score_agrees_with_numpy_on_graphs_with_wells():
    """The compiled score restarts every script from the same tick number; if it got the wells'
    timing wrong, it would disagree with the plain numpy check on some of these."""
    rng = np.random.default_rng(4)
    r = rules(overflow="fit", inputs="inlet")
    pk = E.packed("OR")
    passes = 0
    for _ in range(500):
        W = rng.integers(0, 3, (3, 4)) * (rng.random((3, 4)) < 0.5)
        R = rng.integers(-2, 4, (3, 3)) * (rng.random((3, 3)) < 0.4)
        wells = np.stack([rng.integers(1, 3, 3), rng.integers(5, 30, 3)], 1) * (rng.random((3, 1)) < 0.3)
        M = join_graph(W, R, wells)
        for pulse in (1, 2):
            fast = E.score_single(M, pulse, r, pk) == 1.0
            assert fast == E.exact_pass(M, pulse, r, "OR", True)
            passes += fast
    assert passes > 0  # the check above saw real passes, not only failures


# ---- by hand ---------------------------------------------------------------------------------------
def test_a_well_is_a_clock():
    """Node 0: well (1, 3) and 2 into the exit. The well pumps on ticks 2, 5, 8, 11, ...; every
    second pump fills the node, so it fires every 6 ticks."""
    b = Batch([[0, 2]], rules(overflow="fit", inputs="inlet"), wells=[[1, 3]])
    out = [int(b.step()[0, 0]) for _ in range(14)]
    b.check_books()
    assert [t for t, o in enumerate(out) if o] == [5, 11]


def test_a_pump_of_n_is_one_packet():
    """A pump of 3 into a node with room 2: under fit the packet never fits, so it always goes back
    to the reservoir (unlike three 1-orb wells on three nodes). The rounded shares let 2 in."""
    fit = Batch([[0, 2]], rules(overflow="fit"), wells=[[3, 1]])
    share = Batch([[0, 2]], rules(), wells=[[3, 1]])
    assert sum(int(fit.step()[0, 0]) for _ in range(6)) == 0
    assert sum(int(share.step()[0, 0]) for _ in range(6)) > 0
    fit.check_books()
    share.check_books()


@pytest.mark.parametrize("r, out, left", [
    (rules(), 2, 2),                                     # dropped: all 4 go in, it fires 2, keeps 2
    (rules(overflow="fit", inputs="inlet"), 0, 0),       # inlet + fit: 4 don't fit room 2, all go back
    (rules(inputs="inlet"), 2, 0),                       # inlet + shares: 2 pushed back, 2 in, it fires
])
def test_inlet_inputs_obey_the_landing_rules(r, out, left):
    b = Batch([[0, 2]], r)  # one node: 2 into the exit (room 2)
    got = int(b.step([[4]])[0, 0])
    b.check_books()
    assert (got, int(b.stored[0, 0])) == (out, left)


def test_old_rule_sets_are_unchanged_and_names_parse():
    assert rules(True, True) == {"pushback": True, "keep_excess": True}
    assert rule_set("pushback+fit+inlet") == {"pushback": True, "keep_excess": True, "overflow": "fit",
                                              "inputs": "inlet"}


def test_split_and_join_round_trip():
    W, R, wells = np.ones((3, 4), int), np.full((3, 3), 2), np.full((3, 2), 5)
    M = join_graph(W, R, wells)
    assert M.shape == (3, 9)
    W2, R2, wells2 = split_graph(M)
    assert (W2 == W).all() and (R2 == R).all() and (wells2 == wells).all()
    assert join_graph(W, wells=wells).shape == (3, 9)  # rears filled with 0 (the sender)
    assert split_graph(W)[1] is None and split_graph(join_graph(W, R))[2] is None


def test_three_node_xor_still_passes_with_inlets():
    M = join_graph([[0, 0, 2, 0], [0, 0, 2, 0], [0, 0, 0, 2]], [[0, 0, -2], [0, 0, -2], [0, 0, 0]])
    r = rules(overflow="fit", inputs="inlet")
    assert E.exact_pass(M, 2, r, "XOR", True) and E.exact_pass(M, 2, r, "XOR", False)
