"""The compiled lister and tester must agree exactly with the plain numpy versions."""

import numpy as np
import pytest

from orbgraph import experiments as X
from orbgraph import fastenum, fasttest, graphs
from orbgraph.sim import rules

ALL_RULES = [rules(True, True), rules(False, True), rules(False, False)]
# the leak (2026-11-26): both versions, on spill and on pushback
ALL_RULES += [rules(False, False, 3, "all"), rules(False, False, 3, "one"), rules(True, True, 2, "one")]


def test_fast_lister_matches_plain_lister():
    codes = fastenum.scan(3, 2, connected=False, output_edge=False, one_ground=False)
    plain, _ = graphs.all_canonical(3, 2)
    assert np.array_equal(np.sort(codes), plain)


def test_skips_only_remove_graphs():
    every = set(fastenum.scan(3, 1, connected=False, output_edge=False, one_ground=False).tolist())
    kept = set(fastenum.scan(3, 1).tolist())
    assert kept < every


def _key(h):
    return (h["code"], h.get("name"), tuple(sorted(h["inputs"].items())), h["pulse"])


@pytest.mark.parametrize("r", ALL_RULES)
@pytest.mark.parametrize("kind,fn,nt", [(fasttest.GATE, X.gates, None), (fasttest.NOT, X.not_gate, "quiet"),
                                        (fasttest.NOT, X.not_gate, "power"), (fasttest.MEMORY, X.memory, None)])
def test_fast_tester_matches_numpy(r, kind, fn, nt):
    codes, W = graphs.all_canonical(3, 2)
    rng = np.random.default_rng(11)
    pick = np.sort(np.concatenate([np.arange(1500), rng.choice(len(codes), 1500, replace=False)]))
    pick = np.unique(pick)
    slow = fn(W[pick], r, not_test=nt) if nt else fn(W[pick], r)
    for h in slow:
        h["code"] = int(codes[pick][h.pop("g")])
    fast, _ = fasttest.test_codes(codes[pick], 3, 2, r, kind, reach=False, not_test=nt)
    assert sorted(map(_key, fast)) == sorted(map(_key, slow))
    if kind == fasttest.GATE:
        assert len(fast) > 0  # the comparison saw real hits (ORs)


def _one_tick(M, N):
    T = M[:, : N + 1].sum(1) if M.shape[1] > N + 1 else M.sum(1)
    st, Q = np.zeros(N, np.int64), np.zeros(N, np.int64)
    FL, BF, RT = np.zeros((2, N, N), np.int64), np.zeros((2, N, N), np.int64), np.zeros((2, N), np.int64)
    r = rules(True, True)
    from orbgraph.sim import keep_code, push_code
    return fasttest._tick(M, N, T.astype(np.int64), st, Q, FL, BF, RT, 0, np.ones(N, np.int64),
                          push_code(r), keep_code(r), 0)


def test_fasttest_refuses_a_graph_with_several_exits():
    """Kayra, 2026-11-30: fasttest reads one exit, so a graph with more must be refused with a clear
    error, never run with its exits counted as one (or exit 1 misread as a rear)."""
    import json
    import os
    parts = json.load(open(os.path.join(os.path.dirname(__file__), "..", "parts", "fanout.json")))["hits"]
    one = next(h for h in parts if "outputs" not in h)
    two = next(h for h in parts if len(h.get("outputs", [])) == 2)
    M = fasttest.graph_of(one)  # one exit: accepted, and the compiled tick runs it
    _one_tick(M, M.shape[0])
    with pytest.raises(ValueError, match="one exit only; this one has 2 exits"):
        fasttest.graph_of(two)
    # handed straight to the compiled tick, a several-exit array is refused too
    N = 3
    for cols in (N + 2, 2 * N + 2, 2 * N + 4):  # 2 exits: weights only, with rears, with rears and wells
        with pytest.raises(ValueError, match="one exit only"):
            _one_tick(np.zeros((N, cols), np.int64), N)
