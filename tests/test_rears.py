"""Rears and the exact "fit" overflow (Kayra, 2026-11-26). Run with:  python -m pytest -q

- the numpy simulator, the plain reference and the compiled tick agree tick for tick, with random
  rears, on both overflow rules, and the books balance every tick;
- hand-made cases show what "fit" does: whole packets, biggest size first, a size goes in only
  if every packet of that size fits, misfits bounce to their rears;
- the 3-node XOR and the game's AND gate pass with rears;
- the growing search keeps rear graphs valid.
"""

import numpy as np
import pytest

from orbgraph import evolve as E
from orbgraph import fasttest as F
from orbgraph import grow as G
from orbgraph import reference
from orbgraph.sim import DRAIN, EXIT, Batch, keep_code, push_code, rule_set, rules, split_graph

RULES = [rules(overflow="share"), rules(overflow="fit"), rules(True, True, 2, "one", overflow="fit")]


def _random(seed, B=60, N=4, K=3):
    rng = np.random.default_rng(seed)
    W = rng.integers(0, K + 1, (B, N, N + 1))
    W[rng.random(W.shape) < 0.4] = 0
    R = rng.integers(DRAIN, N + 1, (B, N, N))
    R[rng.random(R.shape) < 0.4] = 0
    return rng, W, R


@pytest.mark.parametrize("r", RULES)
def test_batch_matches_reference_with_rears(r):
    rng, W, R = _random(11)
    b = Batch(W, r, R=R)
    refs = [{"stored": [0] * b.N, "flight": {}, "returned": [0] * b.N, "reservoir": int(b.reservoir[k])}
            for k in range(b.B)]
    for t in range(150):
        x = rng.integers(0, 4, (b.B, b.N)) * (rng.random((b.B, b.N)) < 0.35)
        out = b.step(x)
        b.check_books()
        for k in range(b.B):
            o = reference.step(W[k].tolist(), r, refs[k], x[k].tolist(), R[k].tolist())
            assert o == out[k].tolist(), (k, t)
            assert refs[k]["stored"] == b.stored[k].tolist(), (k, t)


@pytest.mark.parametrize("r", RULES)
def test_compiled_tick_matches_reference_with_rears(r):
    rng, W, R = _random(12, B=40)
    N = W.shape[1]
    for k in range(len(W)):
        M = np.ascontiguousarray(np.concatenate([W[k], R[k]], 1), np.int64)
        T = W[k].sum(1).astype(np.int64)
        st, Q = np.zeros(N, np.int64), np.zeros(N, np.int64)
        FL, BF, RT = np.zeros((2, N, N), np.int64), np.zeros((2, N, N), np.int64), np.zeros((2, N), np.int64)
        ref = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**9}
        p = 0
        for t in range(120):
            x = (rng.integers(0, 4, N) * (rng.random(N) < 0.35)).astype(np.int64)
            o = F._tick(M, N, T, st, Q, FL, BF, RT, p, x, push_code(r), keep_code(r), t)
            p = 1 - p
            assert o == reference.step(W[k].tolist(), r, ref, x.tolist(), R[k].tolist())[0], (k, t)
            assert st.tolist() == ref["stored"], (k, t)


def test_every_rear_on_the_sender_is_the_old_rule():
    rng, W, _ = _random(13)
    r = rules(True, True)
    a, b = Batch(W, r), Batch(W, r, R=np.zeros((len(W), W.shape[1], W.shape[1]), np.int64))
    for t in range(150):
        x = rng.integers(0, 4, (a.B, a.N)) * (rng.random((a.B, a.N)) < 0.35)
        assert np.array_equal(a.step(x), b.step(x))
        assert np.array_equal(a.stored, b.stored)


def test_old_rule_sets_are_unchanged_and_names_parse():
    assert rules(True, True) == {"pushback": True, "keep_excess": True}
    assert rule_set("pushback+fit") == {"pushback": True, "keep_excess": True, "overflow": "fit"}
    assert rule_set("pushback+fit+leak4-one")["leak"] == 4
    with pytest.raises(ValueError):
        rules(False, True, overflow="fit")  # fit decides pushback, so it needs pushback


# ---- what "fit" does, by hand ----------------------------------------------------------------------
def _collide(a, b, stored_g=0, rear=DRAIN):
    """A -> G (weight a) and B -> G (weight b) land on G in the same tick; G fires 3 into the exit
    (threshold 3). Returns (what G holds after the landing tick, orbs that went into the rears)."""
    W = np.array([[0, 0, a, 0], [0, 0, b, 0], [0, 0, 0, 3]])
    R = np.zeros((3, 3), np.int64)
    R[0, 2] = R[1, 2] = rear
    bt = Batch(W, rules(overflow="fit"), R=R)
    bt.add([[0, 0, stored_g]])
    bt.step([[a, b, 0]])  # A and B fire
    before = bt.reservoir[0]
    out = bt.step()[0, 0]  # their batches land on G
    bt.check_books()
    return int(bt.stored[0, 2]), int(bt.reservoir[0] - before - out)


def test_fit_everything_that_fits_goes_in():
    assert _collide(2, 1) == (0, 0)  # 3 = room: G fills and fires its 3 at once, nothing bounces


def test_fit_equal_packets_share_one_fate():
    assert _collide(2, 2) == (0, 4)  # 4 > room 3, and the two 2s can't both fit: both bounce, none goes in


def test_fit_a_misfit_does_not_block_smaller_packets():
    assert _collide(3, 1, stored_g=1) == (2, 3)  # room 2: the 3 bounces, the 1 still goes in (G holds 2)


def test_fit_never_splits_a_packet():
    assert _collide(2, 0, stored_g=2) == (2, 2)  # room 1: the lone 2 bounces whole, G keeps its 2


@pytest.mark.parametrize("c_threshold, outs", [(2, [0, 2, 2, 0, 0]), (1, [0, 2, 0, 0, 2])])
def test_fit_bounce_lands_on_the_rear_and_returns_if_refused(c_threshold, outs):
    """A -> G (2); A's rear for that edge is node C (C -> exit). G is full when A's batch lands,
    so the batch bounces onto C. If C has room for it, C fires it into the exit; if not, it goes
    back into A, which fires it at G again, and G (empty by then) takes it."""
    W = np.array([[0, 2, 0, 0], [0, 0, 0, 2], [0, 0, 0, c_threshold]])  # A, G, C
    R = np.zeros((3, 3), np.int64)
    R[0, 1] = 3  # node C (index 2) is code 3
    b = Batch(W, rules(overflow="fit"), R=R)
    got = [int(b.step(x)[0, 0]) for x in ([[2, 0, 0]], [[0, 2, 0]], None, None, None)]
    b.check_books()
    assert got == outs


# ---- machines with rears ----------------------------------------------------------------------------
def test_three_node_xor_with_drain_rears():
    """From results/bounce-study/REPORT.md: A -> G <- B (2 each), G -> exit 2, both rears drains."""
    W = np.array([[0, 0, 2, 0], [0, 0, 2, 0], [0, 0, 0, 2]])
    R = np.zeros((3, 3), np.int64)
    R[0, 2] = R[1, 2] = DRAIN
    M = np.concatenate([W, R], 1)
    assert E.exact_pass(M, 2, rules(overflow="fit"), "XOR", True)
    assert E.exact_pass(M, 2, rules(overflow="fit"), "XOR", False)
    assert not E.exact_pass(W, 2, rules(overflow="fit"), "XOR", True)  # without rears it fails


def test_the_games_and_gate_with_the_exit_as_a_rear():
    """XA -> G <- XB (2 each), G -> ground node; the rear of XB -> G is the exit (the game's Q)."""
    W = np.array([[0, 0, 2, 0, 0], [0, 0, 2, 0, 0], [0, 0, 0, 2, 0], [0, 0, 0, 0, 0]])
    R = np.zeros((4, 4), np.int64)
    R[0, 2] = DRAIN
    R[1, 2] = EXIT
    M = np.concatenate([W, R], 1)
    for r in (rules(overflow="share"), rules(overflow="fit")):
        assert E.exact_pass(M, 2, r, "AND", True)
        assert E.score_single(M, 2, r, E.packed("AND")) == 1.0


def test_split_graph():
    W, R, wells = split_graph(np.zeros((3, 7)))
    assert W.shape == (3, 4) and R.shape == (3, 3) and wells is None
    assert split_graph(np.zeros((3, 4)))[1] is None


# ---- the growing search with rears ------------------------------------------------------------------
def test_grow_rear_storage_round_trip_and_split_keeps_the_rear():
    rng = np.random.default_rng(3)
    Wp = G.random_graphs(rng, 50, 3, 6, 2, rears=True)
    assert Wp.shape == (50, 6, 13) and G.is_valid(Wp, np.full(50, 3), 2)
    assert np.array_equal(G.embed(G.compact(Wp, 3), 6), Wp)
    W = np.zeros((6, 13), np.int64)
    W[0, 1] = 2
    W[0, 7 + 1] = -1  # rear of 0 -> 1 is the exit
    W2 = G.split_edge(rng, W, 2)
    assert W2[0, 2] == 2 and W2[2, 1] == 2 and W2[0, 1] == 0
    assert W2[2, 7 + 1] == -1 and W2[0, 7 + 1] == 0  # the bounce from 1 now goes to node 2, with 0's old rear
    assert G.is_valid(W2[None], np.array([3]), 2)


def test_a_tiny_run_with_rears_stays_valid_and_repeats():
    seen = []

    def check(g, W, sizes):
        assert W.shape[2] == 2 * W.shape[1] + 1
        assert G.is_valid(W, sizes, 2)
        seen.append(g)

    kw = dict(pop=40, gens=6, max_n=5, patience=1, p_grow=0.3, max_species=8, rears=0.5)
    a = G.grow("XOR", rules(overflow="fit"), 2, seed=4, check=check, **kw)
    b = G.grow("XOR", rules(overflow="fit"), 2, seed=4, **kw)
    assert a["curves"] == b["curves"] and a["best"] == b["best"] and "rears" in a["best"]
    assert len(seen) == a["generations"]


def test_seeded_pieces_get_rear_columns():
    def check(g, W, sizes):
        assert W.shape[2] == 2 * W.shape[1] + 1 and G.is_valid(W, sizes, 2)

    G.grow("A AND NOT B", rules(overflow="fit"), 2, seed=1, check=check, pop=40, gens=3, max_n=7,
           seeds=["blocker"], rears=0.5, max_species=8)
