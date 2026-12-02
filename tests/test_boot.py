"""The boot (2026-11-26, Kayra): every gate and memory test starts after PROTOCOL["boot"] quiet ticks.

- the compiled score and the plain numpy check see exactly the same answers after the boot, on random
  graphs with wells and rears (every group's count is compared, not only 1.0 against a pass);
- the boot changes nothing for graphs without wells, so every old result without wells repeats;
- hit 1 of results/grow-wells-small fails the held-out scripts without a boot and passes with it;
- hits record the boot and the orbs sent out during it; the checker's boot scan finds the boot lengths
  found by hand in the chat after PR #10.
"""

import json
import os
import sys

import numpy as np
import pytest

from orbgraph import evolve as E
from orbgraph import experiments as X
from orbgraph import grow as G
from orbgraph.sim import Batch, rule_set, rules, split_graph

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import check_hits  # noqa: E402

OFFICIAL = rule_set("pushback+fit+inlet")
MAX_N, K = 6, 2
HITS = os.path.join(os.path.dirname(__file__), "..", "results", "grow-wells-small", "on", "hits.json")


def test_the_boot_is_in_the_protocol_and_in_every_packed_score():
    assert X.PROTOCOL["boot"] == 64 == X.SCRIPT["power_warm"]
    for t in ["AND", "A AND NOT B", "memory"]:
        assert E.packed(t)["warm"] == E.packed(t)["boot"] == 64
        assert E.packed(t, boot=0)["warm"] == 0
    # NOT (2026-11-30): the same quiet boot, no power; the old test (power warm-up) stays as a switch
    assert X.PROTOCOL["not_test"] == "quiet"
    pk = E.packed("NOT")
    assert pk["warm"] == 64 and not pk["power"] and pk["names"] == ("A",) and pk["not_test"] == "quiet"
    assert E.packed("NOT", boot=0)["warm"] == 0
    old = E.packed("NOT", not_test="power")
    assert old["warm"] == 64 and old["power"] and old["names"] == ("P", "A")


def numpy_groups(M, pulse, rules_, target, boot, not_test=None):
    """Right answers per group, worked out with the plain numpy simulator and experiments.run_script."""
    pk = E.packed(target, boot=boot, not_test=not_test)
    scripts, bits, want_fn, power, warm, quiet, window, names = E._scripts_for(target, True, boot, not_test)
    W, R, wells = split_graph(M)
    N = W.shape[0]
    first = 1 if power else 0
    slot_nodes = np.array([[first + s for s in range(len(names) - first)]])
    slot_of = {e: tuple(s for s in range(3) if b & (1 << s)) for e, b in bits.items()}
    pw = None
    if power:
        pw = np.zeros((1, N), np.int64)
        pw[0, 0] = 1
    b0 = Batch(W[None], rules_, R=None if R is None else R[None], wells=None if wells is None else wells[None])
    for _ in range(warm):
        b0.step(pw)
    out = {}
    for script in scripts:
        b = b0.take(np.array([0]))
        ans, q = X.run_script(b, slot_nodes, np.array([pulse]), script, slot_of, window, pw)
        bit = 0
        for k, (e, wait) in enumerate(script):
            bit = 1 if e == "S" else 0 if e == "R" else bit
            want = bool(want_fn(e, bit))
            name = e + (" (should answer)" if want else " (should be silent)")
            g = out.setdefault(name, [0, 0])
            g[0] += int((ans[0, k] > 0) == want)
            g[1] += 1
            if quiet and wait > 0:
                g = out.setdefault("waits (should be silent)", [0, 0])
                g[0] += int(q[0, k] == 0)
                g[1] += 1
    assert set(out) <= set(pk["gnames"])
    return out


@pytest.mark.parametrize("target", ["A AND NOT B", "XOR", "NOT", "memory"])
@pytest.mark.parametrize("boot", [None, 0, 17])
def test_compiled_score_and_numpy_check_agree_after_the_boot(target, boot):
    rng = np.random.default_rng(3)
    pk = E.packed(target, boot=boot)
    s = len(pk["names"]) + 1
    Wc = G.compact(G.random_graphs(rng, 40, s, MAX_N, K, rears=True, wells=4), s)
    pulses = rng.integers(1, 5, len(Wc))
    differ = 0
    for M, p in zip(Wc, pulses):
        assert E.groups(M, int(p), OFFICIAL, pk) == numpy_groups(M, int(p), OFFICIAL, target, boot)
        if boot is None:
            differ += E.groups(M, int(p), OFFICIAL, pk) != E.groups(M, int(p), OFFICIAL, E.packed(target, boot=0))
    if boot is None and target != "NOT":
        assert differ, "the boot should change some answers of graphs with wells"


def test_compiled_score_and_numpy_check_agree_on_the_old_not_test():
    rng = np.random.default_rng(8)
    pk = E.packed("NOT", not_test="power")
    s = len(pk["names"]) + 1
    Wc = G.compact(G.random_graphs(rng, 40, s, MAX_N, K, rears=True, wells=4), s)
    for M, p in zip(Wc, rng.integers(1, 5, len(Wc))):
        assert E.groups(M, int(p), OFFICIAL, pk) == numpy_groups(M, int(p), OFFICIAL, "NOT", None, "power")


def test_hits_without_a_not_test_used_the_power_test():
    assert E.hit_not_test({"target": "NOT"}) == "power"
    assert E.hit_not_test({"target": "NOT", "not_test": "quiet"}) == "quiet"
    assert E.hit_not_test({"target": "XOR"}) is None


@pytest.mark.parametrize("name", ["pushback", "no-pushback-keep", "no-pushback-spill", "pushback+fit",
                                  "pushback+fit+inlet", "no-pushback-spill+leak4-all", "no-pushback-spill+leak4-one"])
def test_the_boot_changes_nothing_without_wells(name):
    """A graph with no wells starts empty and stays empty while nothing is fed, so every old result
    made without wells repeats exactly under the new protocol."""
    r = rule_set(name)
    rng = np.random.default_rng(4)
    for target in ["AND", "A AND NOT B", "memory"]:
        n = len(E.packed(target)["names"]) + 2
        M = E.random_graphs(rng, 400, n, K)
        pulses = rng.integers(1, 5, len(M))
        assert (E.score(M, pulses, r, E.packed(target)) == E.score(M, pulses, r, E.packed(target, boot=0))).all()


def test_experiments_and_fasttest_use_the_boot():
    from orbgraph import fasttest
    assert fasttest.protocol(fasttest.GATE, 3)[2] == 64
    assert fasttest.protocol(fasttest.MEMORY, 3, boot=0)[2] == 0
    # a plain OR passes the experiments.py gates test with and without the boot
    W = np.array([[[0, 0, 1], [0, 0, 1]]])
    names = {h["name"] for h in X.gates(W, rules(True, True)) if h["inputs"] == {"A": 0, "B": 1}}
    assert "OR" in names and names == {h["name"] for h in X.gates(W, rules(True, True), boot=0)
                                       if h["inputs"] == {"A": 0, "B": 1}}


def _hit(n):
    h = json.load(open(HITS))["hits"][n]
    return h, check_hits.graph_of(h)


def test_hit_1_needs_the_boot():
    """Hit 1 of the wells run answered wrong on held-out scripts only because their first event came
    while it was still booting."""
    h, M = _hit(1)
    assert E.exact_pass(M, h["pulse"], h["rules"], h["target"], official=False, boot=0) is False
    assert E.exact_pass(M, h["pulse"], h["rules"], h["target"], official=False) is True
    held = E.packed(h["target"], official=False)
    assert E.score_single(M, h["pulse"], h["rules"], held) == 1.0
    assert E.score_single(M, h["pulse"], h["rules"], E.packed(h["target"], official=False, boot=0)) < 1.0


def test_hits_record_the_boot_and_its_output():
    h, M = _hit(3)
    c = E.checked(M, h["pulse"], h["rules"], h["target"])
    assert c["boot"] == 64 and c["boot_out"] == 2 and c["exact_official"] and c["exact_held_out"]
    assert E.checked(M, h["pulse"], h["rules"], h["target"], boot=0)["boot"] == 0


def test_boot_scan_finds_the_boots_found_by_hand():
    want = {0: [2, 3], 1: [2] + list(range(4, 12)), 2: [1, 2], 3: list(range(4, 11)), 4: [3, 4, 5, 7, 8, 9, 10]}
    for n, bad in want.items():
        h, _ = _hit(n)
        scan = check_hits.boot_scan(h, set(range(0, 61)))
        assert sorted(b for b, ev in scan.items() if ev) == bad, n
    assert check_hits.ranges([2, 4, 5, 6, 9]) == "2, 4-6, 9"


def test_a_grow_run_saves_its_boot():
    out = G.grow("OR", OFFICIAL, K, seed=0, pop=40, gens=40, max_n=5, patience=1, p_grow=0.3, max_species=8,
                 wells=0.5, well_k=3)
    assert out["settings"]["boot"] == 64 and out["hits"]
    assert all(h["boot"] == 64 and isinstance(h["boot_out"], int) for h in out["hits"])
