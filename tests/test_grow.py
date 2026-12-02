"""The growing search (orbgraph/grow.py): storage, changes and species keep graphs valid, the score is
exactly evolve.py's, and a run is repeatable. These are code checks, not searches: the one run here is
40 graphs for 8 generations."""

import numpy as np
import pytest

from orbgraph import evolve as E
from orbgraph import grow as G
from orbgraph.sim import Batch, rules

ALL_RULES = [rules(True, True), rules(False, True), rules(False, False)]
# the leak (2026-11-26): both versions, on spill and on pushback
ALL_RULES += [rules(False, False, 3, "all"), rules(False, False, 3, "one"), rules(True, True, 2, "one")]
MAX_N, K = 6, 2


def _mixed(rng, P=300):
    sizes = rng.integers(2, MAX_N + 1, P)
    W = np.zeros((P, MAX_N, MAX_N + 1), np.int64)
    for s in np.unique(sizes):
        sel = sizes == s
        W[sel] = G.random_graphs(rng, sel.sum(), s, MAX_N, K)
    return W, sizes


def test_compact_and_embed_round_trip():
    rng = np.random.default_rng(1)
    for s in range(1, MAX_N + 1):
        Wc = E.random_graphs(rng, 20, s, K)
        Wp = G.embed(Wc, MAX_N)
        assert G.is_valid(Wp, np.full(20, s), K)
        assert (G.compact(Wp, s) == Wc).all()
        assert (Wp[:, :s, -1] == Wc[:, :, -1]).all()  # the exit stays the last column


@pytest.mark.parametrize("r", ALL_RULES)
@pytest.mark.parametrize("target", ["A AND NOT B", "NOT", "memory"])
def test_score_is_evolves_score_and_padding_changes_nothing(r, target):
    """Scored at its real size, at the padded size, or by evolve.py: the same number. (Padding nodes have
    threshold 0 and nothing reaches them, so they never do anything.)"""
    rng = np.random.default_rng(2)
    pk = E.packed(target)
    n_in = len(pk["names"])
    W, sizes = _mixed(rng)
    sizes = np.maximum(sizes, n_in)  # a bigger size over the same graph only adds unused nodes
    assert G.is_valid(W, sizes, K)
    pulses = rng.integers(1, 5, len(W))
    fit, shares = G.score_padded(W, sizes, pulses, r, pk)
    assert (fit == E.score(W, pulses, r, pk)).all()  # all at the padded size
    for s in np.unique(sizes):
        sel = sizes == s
        assert (fit[sel] == E.score(G.compact(W[sel], s), pulses[sel], r, pk)).all()
    assert ((shares >= 0) & (shares <= 1) | (shares == -1)).all()


def test_split_edge_keeps_the_graph_valid_and_the_weight():
    rng = np.random.default_rng(3)
    W, sizes = _mixed(rng, 200)
    for Wp, s in zip(W, sizes):
        if s == MAX_N:
            continue
        cols = G.columns(s, MAX_N)
        before = {(i, j): Wp[i, j] for i in range(s) for j in cols if Wp[i, j] > 0}
        out = G.split_edge(rng, Wp, s)
        assert G.is_valid(out[None], np.array([s + 1]), K)
        assert out[s, :].sum() == out[:, s].sum()  # the new node passes on what it gets
        if before:
            gone = [e for e in before if out[e] == 0]
            assert len(gone) == 1
            i, j = gone[0]
            assert out[i, s] == before[(i, j)] and out[s, j] == before[(i, j)]
            assert out.sum() == Wp.sum() + before[(i, j)]
        else:
            assert out.sum() == 2


@pytest.mark.parametrize("r", ALL_RULES)
def test_grown_graphs_keep_the_books(r):
    """Orbs are never made or lost in a grown graph (checked every tick)."""
    rng = np.random.default_rng(4)
    W, sizes = _mixed(rng, 64)
    keep = sizes < MAX_N
    W, sizes = W[keep], sizes[keep]
    grown = np.array([G.compact(G.split_edge(rng, w, s), s + 1) for w, s in zip(W, sizes)
                      if s + 1 == 4])
    b = Batch(grown, r)
    x = np.zeros((len(grown), 4), np.int64)
    for t in range(200):
        x[:] = 0
        x[:, t % 2] = rng.integers(0, 3, len(grown))
        b.step(x)
        b.check_books()


def test_weight_changes_stay_inside_the_graph():
    rng = np.random.default_rng(5)
    for s in range(2, MAX_N + 1):
        Wp = G.random_graphs(rng, 100, s, MAX_N, K)
        for _ in range(20):
            Wp = G.mutate_weights(rng, Wp, s, K)
        assert G.is_valid(Wp, np.full(100, s), K)


def test_species_and_shares_of_children():
    sizes = np.array([3, 3, 3, 4])
    shares = np.array([[1, .5], [1, .52], [1, .9], [1, .5]])
    sp = G.species_of(sizes, shares, 8)
    assert sp[0] == sp[1] != sp[2] and sp[0] != sp[3]  # .5 and .52 round alike; size 4 is its own species
    for n in [0, 1, 7, 100]:
        a = G.allocate(np.array([.1, .4, .01, .3]), n)
        assert a.sum() == n and (a >= 0).all()


def _tiny_run(seed, seen):
    def check(g, W, sizes):
        assert G.is_valid(W, sizes, K), g
        assert len(W) == 40 and sizes.min() >= 3
        seen.append(sizes.copy())
    return G.grow("A AND NOT B", rules(True, True), K, seed=seed, pop=40, gens=8, max_n=5, patience=1,
                  p_grow=0.3, max_species=8, check=check)


def test_a_tiny_run_stays_valid_grows_and_repeats():
    seen = []
    a = _tiny_run(7, seen)
    b = _tiny_run(7, [])
    assert a["curves"] == b["curves"] and a["best"] == b["best"]
    assert a["curves"]["allowed"][0] == 3 and max(a["curves"]["allowed"]) > 3  # it was allowed to grow ...
    assert max(s.max() for s in seen) > 3  # ... and did
    assert all(x <= y + 1e-12 for x, y in zip(a["curves"]["best"], a["curves"]["best"][1:]))  # best kept


# ---- seeds: starting from pieces (2026-11-26) -------------------------------------------------------
from orbgraph import pieces as PC  # noqa: E402

LEAKS = [rules(False, False, 4, "all"), rules(False, False, 4, "one")]


def test_the_placed_blocker_is_the_hand_graph_and_passes_with_a_leak():
    W = PC.place("blocker", 2, 7, 8)
    assert (G.compact(W, 7) == PC.BLOCKER).all()
    pk = E.packed("A AND NOT B")
    for r in LEAKS:
        fit, _ = G.score_padded(W[None], np.array([7]), np.array([3]), r, pk)
        assert fit[0] == 1.0


def test_a_piece_on_other_inputs_moves_with_them():
    """Memory has inputs S, R, Read (nodes 0-2): the blocker's A on Read and B on R, inner nodes 3-7."""
    W = PC.place("blocker", 3, 8, 8, inputs=[2, 1])
    assert G.is_valid(W[None], np.array([8]), K)
    assert W[0].sum() == 0  # S is untouched
    assert W[2, 3] == 1 and W[2, 4] == 1 and W[2, 5] == 1 and W[1, 3] == 1  # A -> X, Q, R; B -> X
    assert W[7, 8] == 2  # Z -> exit
    with pytest.raises(ValueError):
        PC.place("blocker", 3, 7, 8)  # too small


def _seeded_run(seed, seen, target="A AND NOT B", r=LEAKS[0], **kw):
    def check(g, W, sizes):
        assert G.is_valid(W, sizes, K), g
        assert len(W) == 40
        seen.append(sizes.copy())
    return G.grow(target, r, K, seed=seed, pop=40, gens=6, max_n=8, max_species=8, check=check,
                  seeds=["blocker"], **kw)


def test_a_seeded_run_stays_valid_and_repeats():
    seen = []
    a = _seeded_run(5, seen, target="memory", stop_early=False)
    b = _seeded_run(5, [], target="memory", stop_early=False)
    assert a["curves"] == b["curves"] and a["best"] == b["best"]
    assert (seen[0] == 8).sum() == 20 and (seen[0] == 4).sum() == 20  # half start from the piece
    assert a["curves"]["allowed"][0] == 8


def test_an_exact_blocker_seed_is_a_hit_at_once_with_a_leak():
    """seed_noise 0: the copies whose inputs landed as B blocks A are already perfect A AND NOT Bs."""
    out = _seeded_run(1, [], seed_noise=0)
    assert out["hits"] and out["generations"] == 1
    assert all(h["exact_official"] and h["exact_held_out"] for h in out["hits"])


def test_bad_seeds_are_refused():
    with pytest.raises(ValueError):
        G.grow("A AND NOT B", LEAKS[0], K, pop=8, gens=1, max_n=6, seeds=["blocker"])  # needs 7 nodes
    with pytest.raises(ValueError):
        G.grow("A AND NOT B", LEAKS[0], 1, pop=8, gens=1, seeds=["blocker"])  # weights up to 2
    with pytest.raises(ValueError):
        G.grow("A AND NOT B", LEAKS[0], K, pop=8, gens=1, seeds=["nope"])


# ---- the gradual score (2026-11-26) -------------------------------------------------------------------
@pytest.mark.parametrize("target", ["A AND NOT B", "memory", "XOR"])
def test_gradual_score_reaches_one_exactly_when_the_plain_score_does(target):
    rng = np.random.default_rng(11)
    plain, grad = E.packed(target), E.packed(target, gradual=True)
    n = len(plain["names"])
    changed = False
    for r in LEAKS + [rules(False, False), rules(True, True)]:
        W = E.random_graphs(rng, 400, n + 2, K, 0.6)
        pulses = rng.integers(1, 5, len(W))
        a, b = E.score(W, pulses, r, plain), E.score(W, pulses, r, grad)
        assert ((a == 1.0) == (b == 1.0)).all()
        assert ((b >= 0) & (b <= 1)).all()
        changed |= bool((a != b).any())
    assert changed  # it does change something
    if target == "A AND NOT B":
        for r in LEAKS:  # and the blocker is still perfect
            assert E.score_single(PC.BLOCKER, 3, r, grad) == 1.0


def test_gradual_gives_ignoring_b_no_extra_credit_but_rewards_less_output():
    """A -> exit answers A and B with as many orbs as A alone: the same score as before.
    A graph that answers A and B with fewer orbs than A alone gets credit it did not get before."""
    r = rules(False, False, 4, "all")
    plain, grad = E.packed("A AND NOT B"), E.packed("A AND NOT B", gradual=True)
    ignore = np.array([[0, 0, 1], [0, 0, 0]])
    assert E.score_single(ignore, 1, r, grad) == E.score_single(ignore, 1, r, plain) == 0.8333333333333333
    # The blocker with Z -> exit weight 1 instead of 2: A alone still gives 2 orbs (Z fires twice),
    # A and B gives 1 orb instead of 0. Half a blocker: the plain score can't tell it from ignoring B.
    half = PC.BLOCKER.copy()
    half[6, 7] = 1
    for r in LEAKS:
        assert E.score_single(half, 3, r, plain) == 0.8333333333333333
        assert E.score_single(half, 3, r, grad) == 0.875


# ---- wells in the growing search (2026-11-26) ----------------------------------------------------------
from orbgraph.sim import rule_set  # noqa: E402

OFFICIAL = rule_set("pushback+fit+inlet")


@pytest.mark.parametrize("rears", [False, True])
def test_well_storage_round_trip_and_columns(rears):
    rng = np.random.default_rng(11)
    for s in range(2, MAX_N + 1):
        Wp = G.random_graphs(rng, 60, s, MAX_N, K, rears=rears, wells=4)
        assert Wp.shape == (60, MAX_N, 2 * MAX_N + 3)
        assert G.is_valid(Wp, np.full(60, s), K, well_k=4)
        Wc = G.compact(Wp, s)
        assert Wc.shape == (60, s, 2 * s + 3)
        assert np.array_equal(G.embed(Wc, MAX_N), Wp)
        wl = G.wells_of(Wc)
        assert ((wl[..., 0] > 0) == (wl[..., 1] > 0)).all() and wl[..., 1].max() <= 4
        assert (wl[..., 0] > 0).any()  # some nodes did get a well
        if not rears:
            assert not G.rears_of(Wp).any()  # rear columns are there, every rear on the sender


def test_wells_off_means_no_well_columns():
    rng = np.random.default_rng(12)
    assert G.random_graphs(rng, 5, 3, MAX_N, K).shape[-1] == MAX_N + 1
    assert G.random_graphs(rng, 5, 3, MAX_N, K, rears=True).shape[-1] == 2 * MAX_N + 1


def test_bad_wells_are_invalid():
    rng = np.random.default_rng(13)
    Wp = G.random_graphs(rng, 1, 3, MAX_N, K, wells=4)
    bad = Wp.copy()
    bad[0, 0, 2 * MAX_N + 1:] = [1, 0]  # n without k
    assert not G.is_valid(bad, np.array([3]), K)
    bad[0, 0, 2 * MAX_N + 1:] = [K + 1, 2]  # n above K
    assert not G.is_valid(bad, np.array([3]), K)
    bad[0, 0, 2 * MAX_N + 1:] = [1, 5]  # k above well_k
    assert not G.is_valid(bad, np.array([3]), K, well_k=4)
    bad = Wp.copy()
    bad[0, 4, 2 * MAX_N + 1:] = [1, 1]  # a well on a node the graph doesn't have
    assert not G.is_valid(bad, np.array([3]), K)


def test_split_and_well_changes_keep_wells_valid():
    rng = np.random.default_rng(14)
    for rears in (False, True):
        for s in range(2, MAX_N):
            Wp = G.random_graphs(rng, 40, s, MAX_N, K, rears=rears, wells=3)
            Wm = G.mutate_wells(rng, Wp, s, 1.0, K, 3)
            assert G.is_valid(Wm, np.full(40, s), K, well_k=3)
            assert (Wm != Wp).any()
            for W in Wm:
                W2 = G.split_edge(rng, W, s)
                assert G.is_valid(W2[None], np.array([s + 1]), K, well_k=3)
                assert np.array_equal(G.wells_of(W2)[:s], G.wells_of(W)[:s])  # old wells stay
                assert not G.wells_of(W2)[s].any()  # the new node has none


@pytest.mark.parametrize("target", ["A AND NOT B", "XOR"])
def test_score_with_wells_is_evolves_score_and_matches_the_plain_check(target):
    """Wells change the score through the same compiled tick as everywhere else; padding changes nothing,
    and a graph the compiled score calls perfect also passes the plain numpy check."""
    rng = np.random.default_rng(15)
    pk = E.packed(target)
    s = len(pk["names"]) + 2
    Wp = G.random_graphs(rng, 300, s, MAX_N, K, rears=True, wells=4)
    pulses = rng.integers(1, 5, len(Wp))
    fit, _ = G.score_padded(Wp, np.full(len(Wp), s), pulses, OFFICIAL, pk)
    assert (fit == E.score(G.compact(Wp, s), pulses, OFFICIAL, pk)).all()
    assert (fit == E.score(Wp, pulses, OFFICIAL, pk)).all()
    # wells do something: the same graphs without their wells score differently somewhere
    nowell = Wp.copy()
    nowell[:, :, 2 * MAX_N + 1:] = 0
    assert (E.score(nowell, pulses, OFFICIAL, pk) != fit).any()


def _well_run(seed, seen, target="A AND NOT B", **kw):
    def check(g, W, sizes):
        assert W.shape[2] == 2 * W.shape[1] + 3 and G.is_valid(W, sizes, K, well_k=3), g
        seen.append(W.copy())
    args = dict(pop=40, gens=8, max_n=5, patience=1, p_grow=0.3, max_species=8, wells=0.5, well_k=3)
    args.update(kw)
    return G.grow(target, OFFICIAL, K, seed=seed, check=check, **args)


@pytest.mark.parametrize("kw", [{}, {"rears": 0.3}, {"seeds": ["blocker"], "max_n": 8}])
def test_a_tiny_well_run_stays_valid_and_repeats(kw):
    seen = []
    a = _well_run(5, seen, **kw)
    b = _well_run(5, [], **kw)
    assert a["curves"] == b["curves"] and a["best"] == b["best"]
    assert "wells" in a["best"] and len(a["best"]["wells"]) == a["best"]["N"]
    assert any((G.wells_of(W)[..., 0] > 0).any() for W in seen)  # wells really were in play


def test_well_hits_are_labelled_blind_and_say_whether_they_run_on_wells():
    out = _well_run(0, [], target="OR", gens=40)
    assert out["hits"], "OR should be found in a few generations"
    for h in out["hits"]:
        assert h["label"] == "blind-controlled" and h["outside"]["orbs_fed"]
        assert len(h["wells"]) == h["N"] and "rears" not in h  # rears off: every rear on the sender
        assert h["runs_on_wells"] == any(n > 0 for n, _ in h["wells"])
        assert h["exact_official"]
