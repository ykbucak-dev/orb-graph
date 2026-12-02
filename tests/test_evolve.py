"""The evolutionary search's score must agree with the exact tests: 1.0 exactly when a graph passes."""

import numpy as np
import pytest

from orbgraph import evolve as E
from orbgraph import fastenum, fasttest, graphs
from orbgraph.sim import rules

ALL_RULES = [rules(True, True), rules(False, True), rules(False, False)]
# the leak (2026-11-26): both versions, on spill and on pushback
ALL_RULES += [rules(False, False, 3, "all"), rules(False, False, 3, "one"), rules(True, True, 2, "one")]
SIZES = [1, 2, 3, 4]


def _sample(n=3000):
    codes = fastenum.scan(3, 2, connected=False, output_edge=False, one_ground=False)
    rng = np.random.default_rng(5)
    pick = np.unique(np.concatenate([np.arange(1500), rng.choice(len(codes), n, replace=False)]))
    return codes[pick]


@pytest.mark.parametrize("r", ALL_RULES)
@pytest.mark.parametrize("kind,targets,roles,nt", [
    (fasttest.GATE, ["AND", "OR", "XOR", "A AND NOT B", "B AND NOT A"], {"A": 0, "B": 1}, None),
    (fasttest.NOT, ["NOT"], {"A": 0}, "quiet"),
    (fasttest.NOT, ["NOT"], {"P": 0, "A": 1}, "power"),
    (fasttest.MEMORY, ["memory"], {"S": 0, "R": 1, "Rd": 2}, None),
])
def test_score_is_one_exactly_on_the_exact_testers_hits(r, kind, targets, roles, nt):
    codes = _sample()
    fast, _ = fasttest.test_codes(codes, 3, 2, r, kind, reach=False, not_test=nt)
    W = graphs.decode(codes, 3, 2)
    for t in targets:
        want = {(h["code"], h["pulse"]) for h in fast
                if h["inputs"] == roles and h.get("name", "NOT" if kind == fasttest.NOT else "memory") == t}
        pk = E.packed(t, not_test=nt)
        got = set()
        for m in SIZES:
            s = E.score(W, np.full(len(W), m), r, pk)
            got |= {(int(c), m) for c in codes[s == 1.0]}
        assert got == want, t
        if t == "OR":
            assert want  # the comparison saw real hits


def test_exact_pass_agrees_with_the_score_on_a_few_graphs():
    codes = _sample(500)
    W = graphs.decode(codes, 3, 2)
    r = rules(True, True)
    pk = E.packed("OR")
    s = E.score(W, np.full(len(W), 2), r, pk)
    for M, v in list(zip(W, s))[:300]:
        assert E.exact_pass(M, 2, r, "OR") == (v == 1.0)


def test_a_small_run_finds_an_or():
    out = E.evolve("OR", rules(True, True), N=4, K=2, pop=128, gens=40, seed=1)
    assert out["hits"]
    assert all(h["exact_official"] for h in out["hits"])
