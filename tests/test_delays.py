"""Edge delays (Kayra's design of 2026-11-27, built 2026-11-30). Run with:  python -m pytest -q

- old graphs behave exactly as before: no delays and "every delay 1" give the same exits and the
  same stored orbs on every tick, in all three simulators (numpy, plain reference, compiled tick);
- with random delays 0..4 (rears, wells, inlets, every overflow and a leak) the three simulators
  agree tick for tick, and the books balance every tick;
- hand-made cases show each rule: a long edge as a pipeline, delay-0 waves (a chain answers in the
  same tick, a loop of them ends with each node firing once), long echoes, delayed exits, and a
  delay-0 packet reaching a node that already fired;
- code that doesn't know about delays can't drop them silently;
- the compiled score takes delay graphs and agrees with the exact numpy check.
"""

import numpy as np
import pytest

from orbgraph import evolve as E
from orbgraph import fasttest as F
from orbgraph import reference
from orbgraph.sim import (DRAIN, EXIT, Batch, has_delays, join_graph, keep_code, push_code, rule_set, rules,
                          split_graph)

RULES = [rules(overflow="share"), rule_set("pushback+fit+inlet"), rule_set("pushback+inlet"),
         rules(True, True, 2, "one", overflow="fit", inputs="inlet"), rules(False, True), rules(False, False, 3)]


def _random(seed, B=40, N=4, K=3, dmax=4, wells=True):
    rng = np.random.default_rng(seed)
    W = rng.integers(0, K + 1, (B, N, N + 1))
    W[rng.random(W.shape) < 0.45] = 0
    R = rng.integers(DRAIN, N + 1, (B, N, N))
    R[rng.random(R.shape) < 0.4] = 0
    D = rng.integers(0, dmax + 1, (B, N, N + 1))
    D[rng.random(D.shape) < 0.3] = 1
    Wl = np.zeros((B, N, 2), np.int64)
    if wells:
        has = rng.random((B, N)) < 0.3
        Wl[..., 0] = np.where(has, rng.integers(1, 3, (B, N)), 0)
        Wl[..., 1] = np.where(has, rng.integers(1, 5, (B, N)), 0)
    return rng, W, R, Wl, D


def _inputs(rng, B, N):
    return rng.integers(0, 4, (B, N)) * (rng.random((B, N)) < 0.3)


def _compiled_run(M, r, xs):
    """Run the compiled tick on one graph (any form) for len(xs) ticks: (exits, stored) per tick."""
    M = np.ascontiguousarray(M, np.int64)
    N = M.shape[0]
    L = F.ring_size(M)
    T = M[:, : N + 1].sum(1).astype(np.int64)
    st, Q = np.zeros(N, np.int64), np.zeros(N, np.int64)
    FL, BF, RT = np.zeros((L, N, N), np.int64), np.zeros((L, N, N), np.int64), np.zeros((L, N + 1), np.int64)
    p, outs, sts = 0, [], []
    for t, x in enumerate(xs):
        tick = F._tick_delays if has_delays(M) else F._tick
        outs.append(int(tick(M, N, T, st, Q, FL, BF, RT, p, np.asarray(x, np.int64), push_code(r), keep_code(r), t)))
        sts.append(st.tolist())
        p = (p + 1) % L
    return outs, sts


# ---- old graphs: no delays and "every delay 1" are the same, tick for tick -------------------
@pytest.mark.parametrize("r", RULES)
def test_every_delay_1_is_the_old_tick_numpy(r):
    rng, W, R, Wl, _ = _random(1)
    a = Batch(W, r, R=R, wells=Wl)
    b = Batch(W, r, R=R, wells=Wl, D=np.ones_like(W))
    for t in range(150):
        x = _inputs(rng, a.B, a.N)
        assert np.array_equal(a.step(x), b.step(x)), t
        assert np.array_equal(a.stored, b.stored), t
        assert np.array_equal(a.refused_inlet, b.refused_inlet), t
        b.check_books()


@pytest.mark.parametrize("r", RULES)
def test_every_delay_1_is_the_old_tick_reference_and_compiled(r):
    rng, W, R, Wl, _ = _random(2, B=12)
    N = W.shape[1]
    for k in range(len(W)):
        xs = [_inputs(rng, 1, N)[0].tolist() for _ in range(100)]
        old = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**9}
        new = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**9}
        ones = np.ones((N, N + 1), np.int64).tolist()
        c_old = _compiled_run(join_graph(W[k], R[k], Wl[k]), r, xs)
        c_new = _compiled_run(join_graph(W[k], R[k], Wl[k], ones), r, xs)
        assert c_old == c_new, k
        for t, x in enumerate(xs):
            o1 = reference.step(W[k].tolist(), r, old, x, R[k].tolist(), Wl[k].tolist())
            o2 = reference.step(W[k].tolist(), r, new, x, R[k].tolist(), Wl[k].tolist(), ones)
            assert o1 == o2 == [c_old[0][t]], (k, t)
            assert old["stored"] == new["stored"] == c_old[1][t], (k, t)


def test_old_part_files_check_the_same():
    """Every derived part, NOT family member and fan-out part (several exits) gets the same check result (six checks on the
    official scripts, clock 12) with and without "every delay 1"."""
    import json
    from orbgraph import standard as S
    parts = sum((json.load(open(f))["hits"] for f in
                 ("parts/derived.json", "parts/not-family.json", "parts/fanout.json")), [])
    for h in parts:
        h1 = dict(h, delays=np.ones_like(np.array(h["weights"])).tolist())
        nt = E.hit_not_test(h) if h["target"] == "NOT" else None
        scripts = E._scripts_for(h["target"], True, None, nt)[0]
        P = h.get("clock", 12)
        assert S.check_part(h, scripts, P=P) == S.check_part(h1, scripts, P=P), h["name"]


# ---- random delays: the three simulators agree ----------------------------------------------
@pytest.mark.parametrize("r", RULES)
def test_random_delays_numpy_matches_reference(r):
    rng, W, R, Wl, D = _random(3)
    b = Batch(W, r, R=R, wells=Wl, D=D)
    refs = [{"stored": [0] * b.N, "flight": {}, "returned": [0] * b.N, "reservoir": int(b.reservoir[k])}
            for k in range(b.B)]
    for t in range(150):
        x = _inputs(rng, b.B, b.N)
        out = b.step(x)
        b.check_books()
        for k in range(b.B):
            o = reference.step(W[k].tolist(), r, refs[k], x[k].tolist(), R[k].tolist(), Wl[k].tolist(), D[k].tolist())
            assert o == out[k].tolist(), (k, t)
            assert refs[k]["stored"] == b.stored[k].tolist(), (k, t)
            assert reference.books(refs[k]) == b.total[k], (k, t)


@pytest.mark.parametrize("r", RULES)
def test_random_delays_compiled_matches_reference(r):
    rng, W, R, Wl, D = _random(4, B=30)
    N = W.shape[1]
    for k in range(len(W)):
        xs = [_inputs(rng, 1, N)[0].tolist() for _ in range(120)]
        outs, sts = _compiled_run(join_graph(W[k], R[k], Wl[k], D[k]), r, xs)
        ref = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**9}
        for t, x in enumerate(xs):
            o = reference.step(W[k].tolist(), r, ref, x, R[k].tolist(), Wl[k].tolist(), D[k].tolist())
            assert o == [outs[t]], (k, t)
            assert ref["stored"] == sts[t], (k, t)


def test_many_exits_with_delays():
    """sim.py and the reference take several exits, each exit edge with its own delay."""
    rng = np.random.default_rng(5)
    B, N, Ex = 30, 4, 3
    W = rng.integers(0, 3, (B, N, N + Ex))
    W[rng.random(W.shape) < 0.4] = 0
    D = rng.integers(0, 5, W.shape)
    r = rule_set("pushback+fit+inlet")
    b = Batch(W, r, D=D)
    refs = [{"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": int(b.reservoir[k])} for k in range(B)]
    for t in range(100):
        x = _inputs(rng, B, N)
        out = b.step(x)
        b.check_books()
        for k in range(B):
            assert reference.step(W[k].tolist(), r, refs[k], x[k].tolist(), None, None, D[k].tolist()) == out[k].tolist()


# ---- hand-made cases -------------------------------------------------------------------------
OFFICIAL = rule_set("pushback+fit+inlet")


def _run(W, D, feeds, ticks, R=None, r=OFFICIAL):
    """Exit orbs per tick for one graph; feeds: {tick: [orbs per node]}."""
    b = Batch(np.array(W)[None], r, R=None if R is None else np.array(R)[None], D=np.array(D)[None])
    out = []
    for t in range(ticks):
        x = feeds.get(t)
        out.append(int(b.step(None if x is None else np.array([x])).sum()))
        b.check_books()
    return out, b


def test_long_edge_is_a_pipeline():
    # node 0 (room 1) passes each orb on, over a delay-3 edge, to node 1 (room 1), which gives to the exit
    W = [[0, 1, 0], [0, 0, 1]]
    D = [[1, 3, 1], [1, 1, 1]]
    out, _ = _run(W, D, {0: [1, 0], 1: [1, 0], 3: [1, 0]}, 10)
    # fed on ticks 0, 1, 3: node 0 fires those ticks, node 1 gets them 3 ticks later and fires
    assert out == [0, 0, 0, 1, 1, 0, 1, 0, 0, 0]


def test_delay_0_chain_answers_the_same_tick():
    W = [[0, 1, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]]
    out1, _ = _run(W, [[1] * 4] * 3, {0: [1, 0, 0]}, 5)
    out0, _ = _run(W, [[0] * 4] * 3, {0: [1, 0, 0]}, 5)
    assert out1 == [0, 0, 1, 0, 0]  # one tick per edge
    assert out0 == [1, 0, 0, 0, 0]  # a wire with no delay


def test_delay_0_loop_ends_each_node_fires_once():
    # A => B => A, both room 1, plus B -> exit: one orb goes round once per tick, never hangs
    W = [[0, 1, 0], [1, 0, 1]]  # B's threshold is 2: it needs two orbs
    D = [[0, 0, 0], [0, 0, 0]]
    b = Batch(np.array(W)[None], OFFICIAL, D=np.array(D)[None])
    b.add([[1, 1]])
    out = int(b.step().sum())  # A fires (wave 0), B gets 1 and fires (wave 1), A gets 1 back but already fired
    b.check_books()
    assert out == 1
    assert b.stored[0].tolist() == [1, 0]


def test_delay_0_packet_on_a_node_that_already_fired_waits():
    # A and B both fire in wave 0; A's delay-0 packet reaches B, which keeps it for next tick
    W = [[0, 1, 0], [0, 0, 1]]
    D = [[0, 0, 1], [1, 1, 1]]
    b = Batch(np.array(W)[None], OFFICIAL, D=np.array(D)[None])
    b.add([[1, 1]])
    assert int(b.step().sum()) == 1  # only B's own firing
    assert b.stored[0].tolist() == [0, 1]
    assert int(b.step().sum()) == 1  # B fires the kept orb next tick


def test_echo_takes_as_long_as_the_wire():
    # node 0 (threshold 2) sends 2 over a delay-3 edge to node 1 (room 1, full of nothing but fit refuses 2)
    W = [[0, 2, 0], [0, 0, 1]]
    D = [[1, 3, 1], [1, 1, 1]]
    b = Batch(np.array(W)[None], OFFICIAL, D=np.array(D)[None])
    b.add([[2, 0]])
    in_echo = []
    for t in range(8):
        b.step()
        b.check_books()
        in_echo.append(int(b.ring_rt.sum()))
    # fired at tick 0, refused at tick 3, back into node 0 at tick 6 (3 ticks later), which fires again
    assert in_echo == [0, 0, 0, 2, 2, 2, 0, 0]
    assert int(b.ring_fl.sum()) == 2  # in flight again after firing at tick 6


def test_echo_into_an_exit_rear_counts_max_d_1_minus_1_ticks_later():
    # node 0 (threshold 2) sends 2 over a delay-d edge to node 1 (room 1), which refuses it; the rear
    # is the exit. Refused when it lands (tick d), counted max(d, 1) - 1 ticks after that (Kayra,
    # 2026-11-30): delay 1 counts at once, as before delays.
    for d, when in [(0, 0), (1, 1), (2, 3), (4, 7)]:
        W = [[0, 2, 0], [0, 0, 1]]
        bt = Batch(np.array(W)[None], OFFICIAL, R=np.array([[0, EXIT], [0, 0]])[None],
                   D=np.array([[1, d, 1], [1, 1, 1]])[None])
        bt.add([[2, 0]])
        out = []
        for t in range(10):
            out.append(int(bt.step().sum()))
            bt.check_books()
        assert out.index(2) == when and sum(out) == 2, (d, out)


def test_echo_into_a_drain_waits_too_and_the_books_balance():
    W = [[0, 2, 0], [0, 0, 1]]
    R = [[0, DRAIN], [0, 0]]
    D = [[1, 4, 1], [1, 1, 1]]
    b = Batch(np.array(W)[None], OFFICIAL, R=np.array(R)[None], D=np.array(D)[None])
    b.add([[2, 0]])
    ref = {"stored": [2, 0], "flight": {}, "returned": [0, 0], "reservoir": int(b.reservoir[0])}
    on_way = []
    for t in range(10):
        b.step()
        b.check_books()
        reference.step(W, OFFICIAL, ref, [0, 0], R, None, D)
        assert reference.books(ref) == b.total[0]
        on_way.append(int(b.ring_dr.sum()))
    assert on_way == [0, 0, 0, 0, 2, 2, 2, 0, 0, 0]  # refused at tick 4, in the drain at tick 7


def test_delayed_exit_counts_d_minus_1_ticks_later():
    for d, when in [(0, 0), (1, 0), (2, 1), (4, 3)]:
        out, _ = _run([[0, 1]], [[1, d]], {0: [1]}, 6)
        assert out.index(1) == when, d


@pytest.mark.parametrize("target", ["XOR", "A AND NOT B", "NOT", "memory"])
def test_compiled_score_with_delays_agrees_with_the_exact_check(target):
    """The compiled score (evolve._score_one_d, also inside the growing search's scorer) gives 1.0
    exactly on the delay graphs the numpy check passes, and the same score through every entry."""
    from orbgraph import grow as G
    rng = np.random.default_rng(6)
    pk = E.packed(target)
    Ms, ps = [], []
    for _ in range(25):
        N = 4
        W = rng.integers(0, 4, (N, N + 1))
        W[rng.random(W.shape) < 0.5] = 0
        R = rng.integers(DRAIN, N + 1, (N, N))
        R[rng.random(R.shape) < 0.5] = 0
        wl = np.zeros((N, 2), np.int64)
        if rng.random() < 0.5:
            wl[0] = [1, rng.integers(1, 5)]
        Ms.append(join_graph(W, R, wl, rng.integers(0, 3, (N, N + 1))))
        ps.append(int(rng.choice([1, 2, 3])))
    Ms, ps = np.array(Ms), np.array(ps)
    every = E.score(Ms, ps, OFFICIAL, pk)
    grouped, _ = G.score_groups(Ms, ps, OFFICIAL, pk)
    for M, p, a, b in zip(Ms, ps, every, grouped):
        one = E.score_single(M, p, OFFICIAL, pk)
        assert one == a == b
        assert (one == 1.0) == E.exact_pass(M, p, OFFICIAL, target)


def test_old_graph_files_need_no_delays_and_delay_columns_are_never_dropped():
    W = np.array([[0, 1, 0], [0, 0, 1]])
    M = join_graph(W, None, None, np.ones((2, 3), np.int64))
    assert has_delays(M) and M.shape == (2, 10)
    with pytest.raises(ValueError):
        split_graph(M)
    W2, R2, wl2, D2 = split_graph(M, delays=True)
    assert np.array_equal(W2, W) and not R2.any() and not wl2.any() and (D2 == 1).all()
    assert split_graph(join_graph(W), delays=True)[3] is None


# ---- the growing search places delays (Kayra's review of PR #19) -------------------------------
def _delay_run(seed, seen, **kw):
    from orbgraph import grow as G

    def check(g, W, sizes):
        assert G.has_delays(W)
        assert G.is_valid(W, sizes, 2, well_k=4, delays=(0, 1, 2)), g
        for s in np.unique(sizes):  # every real graph is a valid delay graph for the simulators
            Wc = G.compact(W[sizes == s], int(s))
            assert Wc.shape[-1] == 3 * s + 4 and (G.delays_of(Wc) >= 0).all()
        seen.append(sizes.copy())
    return G.grow("A AND NOT B", OFFICIAL, 2, seed=seed, pop=40, gens=8, max_n=5, patience=1, p_grow=0.3,
                  max_species=8, rears=0.3, wells=0.3, delays=(0, 1, 2), p_delay=0.5, check=check,
                  stop_early=False, **kw)


def test_a_growing_run_with_delays_stays_valid_grows_and_repeats():
    seen = []
    a = _delay_run(3, seen)
    b = _delay_run(3, [])
    assert a["curves"] == b["curves"] and a["best"] == b["best"]
    assert max(s.max() for s in seen) > 3
    assert "delays" in a["best"]
    for h in a["hits"]:  # every hit is checked on the numpy simulator with its delays
        assert "delays" in h


def test_split_edge_with_delays_keeps_the_old_delay_on_the_first_half():
    from orbgraph import grow as G
    rng = np.random.default_rng(0)
    max_n, s = 5, 3
    Wc = np.zeros((s, 3 * s + 4), np.int64)
    Wc[0, 1] = 2  # the only edge: 0 -> 1, weight 2, delay 2
    Wc[:, 2 * s + 3:] = 1
    Wc[0, 2 * s + 3 + 1] = 2
    out = G.compact(G.split_edge(rng, G.embed(Wc, max_n), s), s + 1)
    D = G.delays_of(out)
    assert out[0, 3] == 2 and out[3, 1] == 2 and out[0, 1] == 0  # 0 -> 3 -> 1
    assert D[0, 3] == 2 and D[3, 1] == 1  # i -> s keeps the delay, s -> j is plain
    assert D[3].tolist() == [1, 1, 1, 1, 1] and D[:, 3].tolist() == [2, 1, 1, 1]


def test_no_delays_draws_no_new_random_numbers():
    """With delays off the growing search is exactly the one from before (same curves, same best)."""
    from orbgraph import grow as G
    kw = dict(pop=40, gens=6, max_n=5, patience=1, p_grow=0.3, max_species=8, rears=0.3, wells=0.3,
              stop_early=False)
    a = G.grow("A AND NOT B", OFFICIAL, 2, seed=4, **kw)
    b = G.grow("A AND NOT B", OFFICIAL, 2, seed=4, delays=(), **kw)
    assert a["curves"] == b["curves"] and a["best"] == b["best"] and "delays" not in a["best"]
