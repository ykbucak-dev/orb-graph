"""Waste sinks (Kayra, 2026-12-01; orbgraph/sinks.py): a ground node made a waste sink changes nothing
else in a part, tick for tick; the sink stays empty and the dumped orbs drain back to the reservoir;
a sink that takes orbs is caught by the checkers; sinks are recognised from the graph only."""

import json
import os

import numpy as np

from orbgraph import evolve as E
from orbgraph import sinks as SK
from orbgraph import standard as S
from orbgraph import text as T
from orbgraph.sim import DRAIN, Batch, rule_set

ROOT = os.path.join(os.path.dirname(__file__), "..")
OFFICIAL = rule_set("pushback+fit+inlet")


def hits(path):
    return json.load(open(os.path.join(ROOT, path)))["hits"]


def find(path, name):
    return next(h for h in hits(path) if h["name"] == name)


def library_and():
    hit = hits("results/grow-standard-small/hits.json")[15]
    return dict(hit["standard"]["library_part"], target="AND", inputs=hit["inputs"], rules=hit["rules"],
                rule_set=hit["rule_set"])


BUFFER = "gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3"
OR_OLD = "composed OR with delays: XOR wire delay 1, wire out of AND's port delay 0, no relay"
PAIRS = [  # (original with grounds, the same part with waste sinks as the repo has it)
    (library_and(), find("parts/waste-sinks.json", "AND grow-standard-small #15, output port, scaled x3, waste sink")),
    (find("parts/fanout.json", BUFFER), find("parts/waste-sinks.json", BUFFER + ", waste sink")),
    (find("parts/composed.json", OR_OLD), find("parts/composed.json", OR_OLD + ", waste sinks")),
]


def batch(h):
    a = (lambda k: np.array(h[k], np.int64) if k in h else None)
    return Batch(a("weights"), h["rules"], R=a("rears"), wells=a("wells"), D=a("delays"))


def test_repo_parts_are_the_transform():
    for old, new in PAIRS[:2]:
        made = S.with_waste_sinks(old)
        for k in ("weights", "rears", "wells", "delays"):
            assert made.get(k) == new.get(k), (new["name"], k)


def test_sinks_change_nothing_else_tick_for_tick():
    for old, new in PAIRS:
        grounds = [k for k, row in enumerate(old["weights"]) if sum(row) == 0]
        sinks = S.waste_sinks_of(new)
        assert sinks == grounds and sinks, new["name"]
        b1, b2 = batch(old), SK.watch(batch(new), sinks)
        N = len(old["weights"])
        ins = S.input_nodes(old)
        rng = np.random.default_rng(5)
        drained = 0
        for t in range(3000):
            x = None
            if 64 <= t < 2900 and rng.random() < 0.2:
                x = np.zeros((1, N), np.int64)
                for i in ins:
                    if rng.random() < 0.6:
                        x[0, i] = int(old["pulse"])
            assert (b1.step(x) == b2.step(x)).all(), (new["name"], t)
            keep = [k for k in range(N) if k not in sinks]
            assert (b1.stored[:, keep] == b2.stored[:, keep]).all(), (new["name"], t)
            assert SK.sink_orbs(b2, sinks)[0] == 0
            drained += int(b2.drained[0])
        assert b2.filled[0] == 0
        b1.check_books()
        b2.check_books()
        piled = int(b1.stored[0, grounds].sum())
        assert piled > 1000  # the grounds kept every dumped orb ...
        assert int(b2.stored[0, sinks].sum()) == 0  # ... the sinks keep none
        if "composed_of" not in new:  # no wires between parts: every drained orb is a dumped one
            assert drained == piled, new["name"]
        else:  # the wires drain refusals too
            assert drained >= piled


def test_cards_report_sinks_and_drains():
    old, new = PAIRS[0]
    scripts = E._scripts_for("AND", True)[0]
    r0 = S.check_part(old, scripts, P=12)
    r1 = S.check_part(new, scripts, P=12)
    assert r1["meets"] and r0["delay"] == r1["delay"] == 2
    # the original keeps orbs in its ground: it misses only the no-ground check (Kayra, 2026-12-02)
    assert not r0["meets"] and [k for k, v in r0["checks"].items() if not v] == ["clean"] and r0["ground_nodes"] == [2]
    assert r1["waste_sinks"] == [2] and r1["sink_filled"] == 0 and r0["waste_sinks"] == []
    # A and AB dump 9 each (and.0's 3 into the ground plus its bounce of 6), B 3 (and.1's dump)
    assert set(r1["drained"]) == {"A", "B", "AB"}
    assert list(r1["drained"]["A"]) == [9] and list(r1["drained"]["B"]) == [3] and list(r1["drained"]["AB"]) == [9]
    assert list(r1["drained_idle"]) == [0]


def test_a_sink_that_takes_orbs_fails_the_checks():
    # the AND as found (m = 1): its dump packets are 1 orb, which fits a sink's room of 1
    hit = hits("results/grow-standard-small/hits.json")[15]
    h = S.with_waste_sinks(dict(hit))
    assert int(h["pulse"]) == 1 and S.waste_sinks_of(h) == [2]
    scripts = E._scripts_for("AND", True)[0]
    r = S.check_part(h, scripts, P=12)
    assert r["sink_filled"] > 0 and not r["meets"]
    r = S.check_part(h, scripts, P=12, window=True)
    assert r["sink_filled"] > 0 and not r["meets"]
    assert not E.exact_details(S.graph_of(h), h["pulse"], h["rules"], "AND")["pass"]
    assert E.exact_details(S.graph_of(hit), hit["pulse"], hit["rules"], "AND")["pass"]  # the original passes


def test_what_counts_as_a_sink():
    # node 2: self-loop 1, fed by node 0 with a drain rear -> a sink
    W = np.array([[0, 1, 3, 0], [0, 0, 0, 1], [0, 0, 1, 0]])
    R = np.zeros((3, 3), np.int64)
    R[0, 2] = DRAIN
    assert SK.waste_sinks(W, R, None, [0]) == [2]
    assert SK.waste_sinks(W, R, None, [0, 2]) == []  # an input is never a sink
    assert SK.waste_sinks(W, np.zeros((3, 3), np.int64), None, [0]) == []  # its feed must drain
    R2 = R.copy()
    R2[0, 1] = 3  # a rear pointing at node 2: a refused bounce would go back to node 0
    assert SK.waste_sinks(W, R2, None, [0]) == []
    assert SK.waste_sinks(W, R, np.array([[0, 0], [0, 0], [1, 2]]), [0]) == []  # a well: not a sink
    W2 = W.copy()
    W2[2, 3] = 1  # an edge out of it (to the exit): not a sink
    assert SK.waste_sinks(W2, R, None, [0]) == []


def test_text_marks_sinks_in_comments_only():
    _, new = PAIRS[1]
    text = T.write(new)
    assert "(waste sink)" in text and "# waste sinks: n3" in text
    back, _ = T.read(text)
    for k in ("weights", "rears", "wells"):
        assert back[k] == new[k]
    assert T.fingerprint(back) == T.fingerprint(new)


def test_drained_is_a_record_only():
    # the counter changes nothing: the same part with and without reading it, and with delays
    for _, new in PAIRS:
        b1, b2 = batch(new), batch(new)
        N = len(new["weights"])
        for t in range(400):
            x = np.zeros((1, N), np.int64)
            if t % 12 == 8:
                x[0, S.input_nodes(new)[0]] = 3
            o1 = b1.step(x)
            _ = b1.drained
            assert (o1 == b2.step(x)).all() and (b1.stored == b2.stored).all()
