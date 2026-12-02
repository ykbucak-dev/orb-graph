"""Tests for the simulator. Run with:  python -m pytest -q"""

import numpy as np
import pytest

from orbgraph import fasttest as FT
from orbgraph import graphs, reference
from orbgraph.sim import DRAIN, Batch, join_graph, keep_code, push_code, rule_set, rules, split_graph

ALL_RULES = [rules(True, True), rules(False, True), rules(False, False)]
# the leak (2026-11-26): both versions, on spill and on pushback
ALL_RULES += [rules(False, False, 3, "all"), rules(False, False, 3, "one"), rules(True, True, 2, "one")]


def random_batch(seed, B=200, N=4, E=1, K=3):
    rng = np.random.default_rng(seed)
    W = rng.integers(0, K + 1, size=(B, N, N + E))
    W[rng.random(W.shape) < 0.4] = 0  # sparser graphs fire more often
    return rng, W


def random_inputs(rng, B, N, t):
    x = rng.integers(0, 4, size=(B, N))
    x[rng.random((B, N)) < 0.6] = 0
    return x


# ---- conservation ------------------------------------------------------------------------
@pytest.mark.parametrize("r", ALL_RULES)
def test_conservation_every_tick(r):
    rng, W = random_batch(1)
    b = Batch(W, r)
    b.add(rng.integers(0, 6, size=(b.B, b.N)))
    b.total = b.books()
    for t in range(300):
        b.step(random_inputs(rng, b.B, b.N, t))
        b.check_books()


# ---- determinism ---------------------------------------------------------------------------
@pytest.mark.parametrize("r", ALL_RULES)
def test_same_run_twice_is_identical(r):
    outs = []
    for _ in range(2):
        rng, W = random_batch(7)
        b = Batch(W, r)
        outs.append(np.stack([b.step(random_inputs(rng, b.B, b.N, t)) for t in range(150)]))
        outs.append(b.state_matrix())
    assert np.array_equal(outs[0], outs[2]) and np.array_equal(outs[1], outs[3])


@pytest.mark.parametrize("r", ALL_RULES)
def test_batch_matches_plain_reference(r):
    """The fast simulator against the slow, plain copy, tick for tick, graph by graph."""
    rng, W = random_batch(3, B=60)
    b = Batch(W, r)
    refs = [
        {"stored": [0] * b.N, "flight": {}, "returned": [0] * b.N, "reservoir": int(b.reservoir[k])}
        for k in range(b.B)
    ]
    for t in range(200):
        x = random_inputs(rng, b.B, b.N, t)
        out = b.step(x)
        for k in range(b.B):
            ex = reference.step(W[k].tolist(), r, refs[k], x[k].tolist())
            assert ex == out[k].tolist(), (t, k)
            assert refs[k]["stored"] == b.stored[k].tolist(), (t, k)
            assert refs[k]["returned"] == b.returned[k].tolist(), (t, k)
            fl = np.zeros((b.N, b.N), int)
            for (i, j), n in refs[k]["flight"].items():
                fl[i, j] = n
            assert np.array_equal(fl, b.flight[k]), (t, k)


# ---- several exits (Kayra, 2026-11-30: a format change, not a rule change) ------------------
SEVERAL_RULES = [rule_set("pushback+fit+inlet"), rules(overflow="share"), rules(True, True, 2, "one", overflow="fit")]


@pytest.mark.parametrize("r", SEVERAL_RULES)
def test_several_exits_match_the_plain_reference(r):
    """Graphs with 3 exits, rears (into the exit too) and wells: the numpy simulator against the
    plain copy, tick for tick, every exit counted on its own."""
    rng = np.random.default_rng(23)
    B, N, Ex = 40, 4, 3
    W = rng.integers(0, 4, (B, N, N + Ex)) * (rng.random((B, N, N + Ex)) < 0.5)
    R = rng.integers(DRAIN, N + 1, (B, N, N)) * (rng.random((B, N, N)) < 0.5)
    wells = np.stack([rng.integers(0, 4, (B, N)), rng.integers(0, 5, (B, N))], 2) * (rng.random((B, N, 1)) < 0.5)
    b = Batch(W, r, R=R, wells=wells)
    refs = [{"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": int(b.reservoir[k])} for k in range(B)]
    for t in range(150):
        x = rng.integers(0, 4, (B, N)) * (rng.random((B, N)) < 0.35)
        out = b.step(x)
        b.check_books()
        assert out.shape == (B, Ex)
        for k in range(B):
            o = reference.step(W[k].tolist(), r, refs[k], x[k].tolist(), R[k].tolist(), wells[k].tolist())
            assert o == out[k].tolist(), (k, t)
            assert refs[k]["stored"] == b.stored[k].tolist() and refs[k]["reservoir"] == b.reservoir[k], (k, t)


@pytest.mark.parametrize("r", SEVERAL_RULES)
def test_old_one_exit_graphs_repeat_tick_for_tick(r):
    """An old graph file (N + 1 columns) loads as one exit, exit 0, and runs exactly as before, in all
    three simulators (numpy, plain, compiled). Cutting its exit edges over several exits changes
    nothing either: every node, flight, bounce and well matches tick for tick, and the exits add up to
    the old exit."""
    rng = np.random.default_rng(29)
    B, N = 40, 4
    W = rng.integers(0, 5, (B, N, N + 1)) * (rng.random((B, N, N + 1)) < 0.5)
    R = rng.integers(DRAIN, N + 1, (B, N, N)) * (rng.random((B, N, N)) < 0.5)
    wells = np.stack([rng.integers(0, 4, (B, N)), rng.integers(0, 5, (B, N))], 2) * (rng.random((B, N, 1)) < 0.5)
    M = join_graph(W, R, wells)
    W1, R1, wells1 = split_graph(M)  # the default: one exit
    assert np.array_equal(W1, W) and np.array_equal(R1, R) and np.array_equal(wells1, wells)
    cut = rng.integers(0, 5, (B, N, 1))  # how much of each exit edge goes to exit 1
    cut = np.minimum(cut, W[:, :, N:])
    W3 = np.concatenate([W[:, :, :N], W[:, :, N:] - cut, cut, np.zeros((B, N, 1), np.int64)], 2)
    W3c, R3, wells3 = split_graph(join_graph(W3, R, wells), exits=3)
    assert np.array_equal(W3c, W3) and np.array_equal(R3, R) and np.array_equal(wells3, wells)
    one, several = Batch(W, r, R=R, wells=wells), Batch(W3, r, R=R, wells=wells)
    st, Q = np.zeros((B, N), np.int64), np.zeros((B, N), np.int64)
    FL, BF, RT = np.zeros((B, 2, N, N), np.int64), np.zeros((B, 2, N, N), np.int64), np.zeros((B, 2, N), np.int64)
    T = W.sum(2).astype(np.int64)
    p = 0
    for t in range(150):
        x = rng.integers(0, 4, (B, N)) * (rng.random((B, N)) < 0.35)
        o1, o3 = one.step(x), several.step(x)
        assert o1.shape == (B, 1) and np.array_equal(o3.sum(1), o1[:, 0]), t
        assert np.array_equal(one.state_matrix(), several.state_matrix()), t
        for k in range(B):
            c = FT._tick(M[k], N, T[k], st[k], Q[k], FL[k], BF[k], RT[k], p, x[k].astype(np.int64),
                         push_code(r), keep_code(r), t)
            assert c == o1[k, 0] and st[k].tolist() == one.stored[k].tolist(), (k, t)
        p = 1 - p


def test_graphs_in_a_batch_do_not_affect_each_other():
    rng, W = random_batch(5, B=30)
    x = [random_inputs(rng, 30, 4, t) for t in range(80)]
    together = Batch(W, rules())
    out_t = np.stack([together.step(xi) for xi in x])
    for k in range(30):
        alone = Batch(W[k], rules())
        out_a = np.stack([alone.step(xi[k : k + 1]) for xi in x])
        assert np.array_equal(out_a[:, 0], out_t[:, k])


# ---- one hand-made example per rule switch -------------------------------------------------
# Nodes: 0 = big sender (gives 4 to X), 1 = small sender (gives 1 to X),
#        2 = X (gives 4 to the exit, so its threshold is 4). X starts with 3 stored.
# This is the SPEC's example: threshold 4, 3 stored (room 1), batches of 4 and 1.
HAND = [[0, 0, 4, 0], [0, 0, 1, 0], [0, 0, 0, 4]]


def hand_run(r, ticks=4):
    b = Batch(HAND, r)
    b.add([[4, 1, 3]])
    b.total = b.books()
    outs = []
    for _ in range(ticks):
        outs.append(int(b.step()[0, 0]))
        b.check_books()
        yield outs[-1], b


def test_pushback_on():
    run = hand_run(rules(pushback=True))
    out, b = next(run)  # tick 1: both senders fire; X (3 < 4) waits
    assert out == 0 and b.stored[0].tolist() == [0, 0, 3]
    out, b = next(run)  # tick 2: excess 4, shares 3 and 0; X keeps 3 + 5 - 3 = 5, fires 4
    assert out == 4
    assert b.stored[0].tolist() == [0, 0, 1]
    assert b.returned[0].tolist() == [3, 0, 0]
    out, b = next(run)  # tick 3: the 3 land back on the big sender (threshold 4: no firing)
    assert out == 0 and b.stored[0].tolist() == [3, 0, 1]


def test_pushback_off_keep_excess():
    run = hand_run(rules(pushback=False, keep_excess=True))
    next(run)
    out, b = next(run)  # X: 3 + 5 = 8, fires 4, keeps 4
    assert out == 4 and b.stored[0].tolist() == [0, 0, 4]
    out, b = next(run)  # and fires the kept 4 a tick later
    assert out == 4 and b.stored[0].tolist() == [0, 0, 0]


def test_pushback_off_spill_excess():
    run = hand_run(rules(pushback=False, keep_excess=False))
    next(run)
    out, b = next(run)  # X: 3 + 5 = 8, fires 4, the other 4 spill into the reservoir
    assert out == 4 and b.stored[0].tolist() == [0, 0, 0]
    out, b = next(run)
    assert out == 0


def test_returned_orbs_are_never_pushed_back():
    # A self-loop node with threshold 1 that already holds 1 orb gets a pushback of its own
    # flight; the returned orb lands next tick and stays even though the node is full.
    W = [[1, 0, 0], [0, 0, 1]]  # node 0 gives 1 to itself; node 1 gives 1 to the exit
    b = Batch(W, rules())
    b.add([[3, 0]])
    b.total = b.books()
    for _ in range(10):
        b.step()
        b.check_books()


def _leak_run(mode, ticks):
    # node 0 holds 3 orbs below its threshold 5 (edge 0 -> exit), nothing arrives
    b = Batch(np.array([[0, 5]]), rules(False, False, 2, mode))
    b.add(np.array([[3]]))
    b.total = b.books()
    seen = []
    for _ in range(ticks):
        b.step()
        b.check_books()
        seen.append(int(b.stored[0, 0]))
    return seen


def test_leak_all_drops_everything_after_the_quiet_ticks():
    assert _leak_run("all", 4) == [3, 0, 0, 0]


def test_leak_one_drops_one_orb_every_quiet_stretch():
    assert _leak_run("one", 7) == [3, 2, 2, 1, 1, 0, 0]


def test_leak_waits_while_orbs_keep_arriving():
    # 1 orb a tick into a node with threshold 5: it is never quiet, so it fills and fires
    b = Batch(np.array([[0, 5]]), rules(False, False, 1, "all"))
    out = [int(b.step(np.array([[1]]))[0, 0]) for _ in range(5)]
    assert out == [0, 0, 0, 0, 5]


def test_old_rule_sets_have_no_leak():
    assert rules(True, True) == {"pushback": True, "keep_excess": True}


def test_threshold_zero_keeps_everything():
    W = [[0, 2, 0], [0, 0, 0]]  # node 1 has no outgoing weight
    b = Batch(W, rules())
    for t in range(10):
        b.step([[2, 0]])
        b.check_books()
    assert b.stored[0, 1] == 18  # 9 firings of 2 have landed by tick 10


# ---- enumeration -------------------------------------------------------------------------
def brute_force_classes(N, K, E):
    """Count machines up to renaming the slow, obvious way."""
    from itertools import permutations, product

    seen = set()
    L = N * (N + E)
    for digits in product(range(K + 1), repeat=L):
        M = [list(digits[r * (N + E) : (r + 1) * (N + E)]) for r in range(N)]
        forms = []
        for p in permutations(range(N)):
            # rename node i to p[i]
            R = [[0] * (N + E) for _ in range(N)]
            for i in range(N):
                for j in range(N):
                    R[p[i]][p[j]] = M[i][j]
                for e in range(E):
                    R[p[i]][N + e] = M[i][N + e]
            forms.append(tuple(map(tuple, R)))
        seen.add(min(forms))
    return len(seen)


@pytest.mark.parametrize("N,K", [(2, 1), (2, 2), (3, 1)])
def test_enumeration_matches_brute_force(N, K):
    codes, W = graphs.all_canonical(N, K)
    assert len(codes) == brute_force_classes(N, K, 1)
    assert len(set(codes.tolist())) == len(codes)
    assert np.array_equal(graphs.canonical_codes(W, K), codes)
