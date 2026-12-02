"""The signal standard (orbgraph/standard.py): the hand-built memory cell meets it, simple gates that
break one check at a time are caught, and the measurements (settle time, cycle time, input
acceptance at rest, scaling) do what they say."""

import json
import os

import numpy as np
import pytest

from orbgraph import experiments as X
from orbgraph import grow as G
from orbgraph import standard as S
from orbgraph.sim import Batch, rule_set, split_graph

ROOT = os.path.join(os.path.dirname(__file__), "..")
OFFICIAL = rule_set("pushback+fit+inlet")
MEMORY = json.load(open(os.path.join(ROOT, "parts", "hand-built.json")))["hits"][0]
ANOTB = json.load(open(os.path.join(ROOT, "results", "grow-wells-small", "on", "hits.json")))["hits"]


@pytest.fixture(autouse=True)
def grounds_left_out(monkeypatch):
    """These tests are about the six checks themselves, on parts built before the no-ground check
    (Kayra, 2026-12-02): the memory cell, the search hits and the fan-out and OR parts made from them keep
    orbs in ground nodes. So they run with grounds left out of the twin compare, as when they were
    written; tests/test_no_ground.py tests the check with grounds counted."""
    monkeypatch.setattr(S, "GROUNDS_IN_TWIN", False)


def part(weights, target="OR", pulse=1, rules=OFFICIAL, **extra):
    w = np.array(weights, np.int64)
    return {"target": target, "N": w.shape[0], "pulse": pulse, "weights": w.tolist(), "rules": rules, **extra}


def test_hand_memory_cell_needs_an_output_port():
    # its Read answers by a bounce out of the exit, which can't drain in a chain (check 6)
    r = S.check_part(MEMORY, X.PROTOCOL["memory_scripts"], P=12)
    assert S.bounce_outputs(MEMORY) == [(2, 3)]
    assert not r["checks"]["drain_out"] and not r["meets"]
    assert all(r["checks"][k] for k in ("right", "exact_m", "one_tick", "fixed_delay", "clean"))
    port = S.with_output_port(MEMORY)
    assert S.bounce_outputs(port) == [] and port["N"] == 7
    r = S.check_part(port, X.PROTOCOL["memory_scripts"], P=12)
    assert r["meets"], r
    assert r["delay"] == 2 and r["out_sizes"] == {3: r["on_answers"]} and r["settle_time"] <= 12


def test_memory_cell_cycle_time_and_inputs_at_rest():
    assert S.cycle_time(MEMORY, gmax=12) == (2, [1])
    assert not S.gap_right(MEMORY, 1) and S.gap_right(MEMORY, 2)
    acc = S.accepts_at_rest(MEMORY, phases=8)
    assert set(acc) == {"bit 0", "bit 1"} and S.accepts_all(acc)


def test_or_with_two_wires_gives_2m_for_both_inputs():
    # A -> exit, B -> exit: an OR, but A and B together put out 2 orbs
    h = part([[0, 0, 1], [0, 0, 1]])
    r = S.check_part(h, X.PROTOCOL["gate_scripts"])
    c = r["checks"]
    assert c["right"] and c["one_tick"] and c["fixed_delay"] and c["clean"]
    assert not c["exact_m"] and 2 in r["out_sizes"]


def test_different_paths_give_different_delays():
    # A -> exit at once, B through a relay Y: delay 0 for A, 1 for B; AB spreads over two ticks
    h = part([[0, 0, 0, 1], [0, 0, 1, 0], [0, 0, 0, 1]])
    r = S.check_part(h, X.PROTOCOL["gate_scripts"])
    assert r["checks"]["right"] and not r["checks"]["fixed_delay"] and not r["checks"]["one_tick"]
    assert set(r["delays"]["A"]) == {0} and set(r["delays"]["B"]) == {1}


def test_leftover_orbs_fail_the_clean_reset():
    # dropped inputs (old rules), A has threshold 2 to the exit and gets 3: one orb stays behind
    h = part([[0, 0, 2], [0, 0, 2]], pulse=3, rules=rule_set("pushback"))
    rec = S.play(h, [["A", 0]])
    assert rec[0]["outs"][0] == 2 and not rec[0]["clean"] and rec[0]["settle"] is None


def test_a_refused_input_at_rest_is_caught():
    # PR #10's A AND NOT B hit 0 answers right, but its B node refuses B's packet at rest
    acc = S.accepts_at_rest(ANOTB[0], phases=8)
    assert acc["rest"]["A"] == (8, 8) and acc["rest"]["B"] == (0, 8)
    assert S.check_part(ANOTB[0], X.PROTOCOL["gate_scripts"])["refused_inputs"] > 0


def test_gain_candidate_is_marked_and_passes_as_gain_2_at_m_3():
    # PR #10's A AND NOT B hit 4 puts out 2 orbs for a pulse of 1, cleanly, in one tick
    r = S.check_part(ANOTB[4], X.PROTOCOL["gate_scripts"], P=12)
    assert r["gain_seen"] == 2 and not r["meets"]
    r = S.check_part(S.scaled(ANOTB[4], 3), X.PROTOCOL["gate_scripts"], P=12, gain=2)
    assert r["meets"] and r["out_sizes"] == {6: r["on_answers"]}


def test_the_clock_moves_events_onto_multiples_of_p():
    assert S.clock_boot(64, 12) == 72 and S.clock_boot(64, 8) == 64 and S.clock_boot(64, None) == 64
    assert S.clocked([["A", 5], ["B", 30]], 12) == [["A", 0], ["B", 24]]


def test_not_gets_a_fixed_delay_on_a_matching_clock():
    nots = json.load(open(os.path.join(ROOT, "results", "grow-not-quiet", "hits.json")))["hits"]
    h = S.with_output_port(nots[4])
    sc = X.PROTOCOL["not_scripts"]
    on8 = S.check_part(h, sc, P=8)
    assert on8["meets"] and on8["delay"] == 1
    assert not S.check_part(h, sc, P=12)["checks"]["right"]


def test_clean_means_settled_within_the_clock_period():
    # PR #11's XOR hit 1 (wells on) settles after more than 6 ticks: clean on a clock of 12, not on a clock of 6
    xor = json.load(open(os.path.join(ROOT, "results", "grow-wells-boot", "xor-on", "hits.json")))["hits"][1]
    sc = X.PROTOCOL["gate_scripts"]
    r12, r6 = S.check_part(xor, sc, P=12), S.check_part(xor, sc, P=6)
    assert r12["checks"]["clean"] and r12["settle_time"] > 6
    assert not r6["checks"]["clean"]


def test_scaling_multiplies_every_tick_exactly():
    """Official rules: s times every weight, well pump and input gives s times every output, tick for tick."""
    rng = np.random.default_rng(12)
    Wc = G.compact(G.random_graphs(rng, 60, 5, 5, 2, rears=True, wells=3), 5)
    for M in Wc:
        W, R, wells = split_graph(M)
        feed = rng.integers(0, 3, (60, W.shape[0])) * (rng.random((60, W.shape[0])) < 0.2)
        outs = []
        for s in (1, 3):
            w2 = wells.copy()
            w2[:, 0] *= s
            b = Batch(W[None] * s, OFFICIAL, R=R[None], wells=w2[None])
            outs.append(np.array([b.step(feed[t][None] * s)[0, 0] for t in range(60)]))
        assert (outs[1] == 3 * outs[0]).all()


def test_scaled_memory_cell_still_meets_the_standard():
    r = S.check_part(S.scaled(S.with_output_port(MEMORY), 2), X.PROTOCOL["memory_scripts"], P=12)
    assert r["meets"] and r["out_sizes"] == {6: r["on_answers"]}


def test_old_power_not_is_refused_quiet_not_is_checked():
    h = part([[0, 1], ], target="NOT")
    with pytest.raises(ValueError):
        S.check_part(h, X.PROTOCOL["not_scripts"])  # no "not_test": made with the old power test
    r = S.check_part(dict(h, not_test="quiet"), X.PROTOCOL["not_scripts"])
    assert not r["checks"]["right"]  # a plain wire is no NOT


# ---- several outputs (Kayra, 2026-11-30) ---------------------------------------------------------
HIT4 = S.scaled(ANOTB[4], 3)  # gain 2: node 2 gives 6 to the exit


def _cut(h, sizes, outputs=None):
    """h with its one exit edge (from node 2) cut into one edge per exit, of the given sizes."""
    N = len(h["weights"])
    W = [row[:N] + ([*sizes] if row[N] else [0] * len(sizes)) for row in h["weights"]]
    return dict(h, weights=W, outputs=outputs or [h["target"]] * len(sizes))


def _relay_second_exit(h):
    """The splitter, but exit 1's packet of 3 goes through one more node first (one tick later)."""
    N = len(h["weights"])
    W = [row[:N] + [0] + ([3, 0] if row[N] else [0, 0]) for row in h["weights"]]
    for row, old in zip(W, h["weights"]):
        if old[N]:
            row[N] = 3  # node 2 -> the relay node
    W.append([0] * (N + 1) + [0, 3])
    return dict(h, N=N + 1, weights=W, outputs=[h["target"]] * 2,
                rears=[r + [0] for r in h["rears"]] + [[0] * (N + 1)], wells=h["wells"] + [[0, 0]])


def test_the_splitter_meets_the_standard_with_3_on_each_exit():
    r = S.check_part(_cut(HIT4, [3, 3]), X.PROTOCOL["gate_scripts"], P=12)
    assert r["meets"] and r["exits"] == 2 and r["delay"] == 2
    assert r["out_sizes"] == {3: r["on_answers"]}


def test_a_one_exit_part_is_checked_as_before():
    a = S.check_part(HIT4, X.PROTOCOL["gate_scripts"], P=12, gain=2)
    b = S.check_part(dict(HIT4, outputs=[HIT4["target"]]), X.PROTOCOL["gate_scripts"], P=12, gain=2)
    assert a == b and a["exits"] == 1 and S.outputs_of(HIT4) == ["A AND NOT B"]


def test_an_uneven_cut_fails_exactly_m():
    r = S.check_part(_cut(HIT4, [2, 4]), X.PROTOCOL["gate_scripts"], P=12)
    k = r["checks"]
    assert not k["exact_m"] and k["right"] and k["one_tick"] and k["fixed_delay"] and k["clean"]


def test_each_exit_is_judged_by_its_own_target():
    # exit 1 claims to be an AND: it answers A alone and stays silent for A and B, so it is wrong
    r = S.check_part(_cut(HIT4, [3, 3], ["A AND NOT B", "AND"]), X.PROTOCOL["gate_scripts"], P=12)
    assert not r["checks"]["right"] and r["checks"]["exact_m"]


def test_outputs_must_share_one_delay():
    r = S.check_part(_relay_second_exit(HIT4), X.PROTOCOL["gate_scripts"], P=12)
    k = r["checks"]
    assert not k["fixed_delay"] and k["right"] and k["exact_m"] and k["one_tick"]
    assert sorted(r["delays"]["A"]) == [2, 3]


def test_several_exits_need_a_target_each():
    with pytest.raises(ValueError):
        S.outputs_of(dict(_cut(HIT4, [3, 3]), outputs=None))
    with pytest.raises(ValueError):
        S.outputs_of(dict(_cut(HIT4, [3, 3]), outputs=["A AND NOT B"]))
    with pytest.raises(ValueError):  # a NOT output can't ride on a gate's script
        S.check_part(_cut(HIT4, [3, 3], ["A AND NOT B", "memory"]), X.PROTOCOL["gate_scripts"], P=12)


def test_the_gain_2_buffer_copies_a_with_b_never_wired():
    buf = dict(HIT4, target="copy", inputs={"A": 0})
    r = S.check_part(buf, X.PROTOCOL["not_scripts"], P=12, gain=2)
    assert r["meets"] and r["delay"] == 2 and r["out_sizes"] == {6: r["on_answers"]}


# ---- the growing search's standard check (tools/run_grow.py, Kayra 2026-11-30) --------------------
import sys  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_parts as CP  # noqa: E402
import run_grow  # noqa: E402


def test_search_hits_get_a_library_candidate_and_cards(monkeypatch):
    monkeypatch.setattr(CP, "PERIODS", [11, 12])  # the clock scan is the slow part
    hits = [ANOTB[2], ANOTB[4], ANOTB[5]]
    recs, protocol = CP.hits_against_standard(hits, "results/grow-wells-small/on/hits.json", fresh=0)
    assert protocol["clock"] == 12 and protocol["library_m"] == 3
    a, b, c = recs
    # hit 2 answers by a bounce: as found it fails only the drain check; with a port, scaled x3, it is ready
    assert not a["as_found"]["meets"] and not a["as_found"]["checks"]["drain_out"]
    assert a["library"]["steps"] == ["output port", "scaled x3"] and a["ready_to_chain"]
    assert a["library"]["m"] == 3 and a["library"]["delay"] == 2 and a["library"]["clocks_that_work"] == [11, 12]
    assert a["library_part"]["N"] == 4 and a["library_part"]["pulse"] == 3
    # hit 4 puts out 2 x m: its candidate is checked as gain 2 and is ready
    assert b["library"]["kind"] == "gain 2" and b["ready_to_chain"]
    # hit 5 has m = 2, which can't become 3 by a whole-number scale
    assert b["as_found"]["clocks_that_work"] is None  # not measured: it doesn't meet the checks as found
    assert c["library"] is None and "can't be scaled" in c["library_skipped"] and not c["ready_to_chain"]
    lines = CP.standard_lines(hits, recs)
    assert lines[-1].startswith("2 of 3 hits are ready to chain")
    assert "not measured" in CP.card_line(b["as_found"])


def test_run_grow_saves_the_standard_with_every_hit(tmp_path, monkeypatch):
    monkeypatch.setattr(CP, "PERIODS", [12])
    out = tmp_path / "g"
    run_grow.main(["OR", "--rules", "pushback+fit+inlet", "--runs", "1", "--restarts", "1", "--gens", "40",
                   "--pop", "256", "--quiet", "--workers", "1", "--standard-fresh", "0", "--out", str(out)])
    data = json.load(open(out / "hits.json"))
    assert data["hits"], "the quick OR search should find a hit"
    assert data["meta"]["standard_protocol"]["clock"] == 12
    for h in data["hits"]:
        assert "as_found" in h["standard"] and "ready_to_chain" in h["standard"]
    assert (out / "cards.txt").read_text().strip()
    assert "ready to chain" in (out / "summary.txt").read_text()
    # --no-standard leaves the hits as they were
    run_grow.main(["OR", "--rules", "pushback+fit+inlet", "--runs", "1", "--restarts", "1", "--gens", "40",
                   "--pop", "256", "--quiet", "--no-standard", "--out", str(out / "plain")])
    plain = json.load(open(out / "plain" / "hits.json"))
    assert all("standard" not in h for h in plain["hits"])
    assert [h["weights"] for h in plain["hits"]] == [h["weights"] for h in data["hits"]]


def test_a_gain_part_gets_a_port_as_big_as_its_pulse():
    # a gain-2 part answering by a bounce puts out 2 x m at once, so its port needs room 2 x m
    h = dict(MEMORY, gain=2)
    N = MEMORY["N"]
    assert S.with_output_port(h)["weights"][N][N + 1] == 2 * int(MEMORY["pulse"])
    assert S.with_output_port(MEMORY)["weights"][N][N + 1] == int(MEMORY["pulse"])


SMALL = os.path.join(ROOT, "results", "grow-standard-small", "hits.json")


def test_not_recipe_is_its_own_attempt_and_only_for_not(monkeypatch):
    monkeypatch.setattr(CP, "PERIODS", [12])
    hits = json.load(open(SMALL))["hits"]
    nots = [h for h in hits if h["target"] == "NOT"]
    h = next(x for x in nots if x["weights"] == [[2, 0, 0], [1, 0, 0]])
    d, why = CP.not_recipe("x.json", 0, h, 12)
    assert why is None and d["steps"] == ["NOT recipe"] and d["pulse"] == 3
    assert d["weights"] == [[3, 0, 0, 0], [1, 0, 0, 0], [0, 0, 0, 3]]  # input room 3, port room 3
    assert d["wells"][1] == [1, 4] and d["origin"] == "derived by the NOT recipe"
    assert CP.not_recipe("x.json", 0, h, 10)[0] is None  # P must be a multiple of 3
    for k in ("standard",):
        h = {key: v for key, v in h.items() if key != k}
    recs, _ = CP.hits_against_standard([h, ANOTB[2]], "results/x/hits.json", fresh=0)
    assert recs[0]["not_recipe_ready"] and not recs[0]["ready_to_chain"]
    assert recs[0]["not_recipe"]["delay"] == 1 and recs[0]["not_recipe"]["clocks_that_work"] == [12]
    assert "not_recipe" not in recs[1] and "not_recipe_skipped" not in recs[1]  # never for other targets


def test_duplicates_across_runs_are_merged_and_runs_counted():
    a = part([[0, 0, 1], [0, 0, 1]], rule_set="r", run=0)
    b = dict(a, run=2)
    c = dict(part([[0, 1, 1], [0, 0, 1]], rule_set="r"), run=1)
    hits = CP.merge_duplicates([a, b, c])
    assert len(hits) == 2 and hits[0]["found_in_runs"] == [0, 2] and hits[1]["found_in_runs"] == [1]
    per = CP.runs_with_ready(hits, [{"ready_to_chain": True}, {"ready_to_chain": False}], 3)
    assert per == {"OR r": {"runs": 3, "distinct_hits": 2, "runs_with_a_ready_part": 2}}


# ---- the stop rule and restarts (Kayra, 2026-11-30) ------------------------------------------------
def test_is_ready_gives_the_same_verdict_as_the_end_of_run_check(monkeypatch):
    monkeypatch.setattr(CP, "PERIODS", [12])
    hits = [ANOTB[2], ANOTB[4], ANOTB[5]]
    recs, _ = CP.hits_against_standard(hits, "results/grow-wells-small/on/hits.json", fresh=0)
    assert [CP.is_ready(h, fresh=0) for h in hits] == [r["ready_to_chain"] for r in recs] == [True, True, False]


def _or_run(**kw):
    return G.grow("OR", rule_set("pushback+fit+inlet"), 2, seed=3, pop=256, gens=40, rears=0.3, wells=0.3, **kw)


def test_stop_at_ready_changes_only_where_a_run_stops():
    old = _or_run()
    assert old["hits"] and not old["stopped_at_ready"] and old["ready_asked"] == 0
    stop = old["generations"]
    # a ready() that accepts everything stops exactly where the old rule stops, with the same hits
    yes = _or_run(ready=lambda h: True)
    assert yes["curves"] == old["curves"] and yes["stopped_at_ready"]
    assert [h["weights"] for h in yes["hits"]] == [h["weights"] for h in old["hits"]]
    # one that accepts nothing goes on with the same scores (the score is unchanged) and keeps the hits
    asked = []
    no = _or_run(ready=lambda h: asked.append(json.dumps([h["weights"], h.get("rears"), h.get("wells"), h["pulse"]]))
                 or False)
    assert no["generations"] == 40 and not no["stopped_at_ready"]
    assert no["curves"]["best"][:stop] == old["curves"]["best"]
    assert no["ready_asked"] == len(asked) == len(set(asked))  # each pruned graph asked once
    assert {json.dumps(h["weights"]) for h in old["hits"]} <= {json.dumps(h["weights"]) for h in no["hits"]}


def test_restarts_split_the_generations_and_count_runs(tmp_path):
    out = tmp_path / "r"
    run_grow.main(["OR", "--rules", "pushback+fit+inlet", "--runs", "2", "--restarts", "2", "--gens", "20",
                   "--pop", "256", "--seed", "5", "--quiet", "--no-standard", "--out", str(out)])
    data = json.load(open(out / "hits.json"))
    rep = data["meta"]["report"][0]
    assert rep["runs"] == 2 and rep["restarts"] == 2
    assert [(c["run"], c["restart"], c["seed"]) for c in rep["run_curves"]] == [(0, 0, 5), (0, 1, 6), (1, 2, 7), (1, 3, 8)]
    assert all(len(c["curves"]["best"]) <= 10 for c in rep["run_curves"])
    assert data["meta"]["settings"]["gens_per_run"] == 20 and data["meta"]["settings"]["gens_per_restart"] == 10
    assert all(h["run"] == h["restart"] // 2 for h in data["hits"])
    with pytest.raises(SystemExit):
        run_grow.main(["OR", "--runs", "1", "--restarts", "3", "--gens", "20", "--no-standard", "--out", str(out)])


def test_standard_credit_is_a_share_of_the_six_checks(monkeypatch):
    monkeypatch.setattr(CP, "PERIODS", [12])
    assert CP.standard_credit(ANOTB[2], fresh=0) == (1.0, True)  # ready: every check, and the full scripts agree
    assert CP.standard_credit(ANOTB[5], fresh=0) == (0.0, False)  # m = 2: no library candidate
    share, ok = CP.standard_credit(json.load(open(SMALL))["hits"][4], fresh=0)  # an XOR that isn't ready
    assert 0 < share < 1 and not ok and share * 6 == round(share * 6)


def test_partial_credit_only_reorders_exact_graphs():
    plain = _or_run(ready=lambda h: False)
    # no credit for anyone: the same run as the stop rule alone
    zero = _or_run(credit=lambda h: (0.0, False))
    assert zero["curves"]["best"] == plain["curves"]["best"] and zero["curves"]["best_with_credit"] == plain["curves"]["best"]
    # full credit and ready at once: stops where the old rule stops
    old = _or_run()
    full = _or_run(credit=lambda h: (1.0, True))
    assert full["generations"] == old["generations"] and full["stopped_at_ready"]
    # credit for some exact graphs changes which graphs breed, never the plain score of a graph
    some = _or_run(credit=lambda h: (float(h["N"] == 2), False))
    assert all(b <= 1.0 for b in some["curves"]["best"])
    assert all(c >= b for b, c in zip(some["curves"]["best"], some["curves"]["best_with_credit"]))
# ---- composition: the composed OR (tools/compose.py, Kayra 2026-11-30) ---------------------------
import compose as CO  # noqa: E402


def test_wiring_gives_drain_rears_and_inputs_come_first():
    m = 3
    a, b = CO.relay(m, OFFICIAL), CO.relay(m, OFFICIAL)
    c = CO.compose({"a": a, "b": b}, [("a", 0, "b", "A")], {"A": ("a", "A")}, ["copy"], "copy", m, OFFICIAL, "two relays")
    assert c["weights"] == [[0, 3, 0], [0, 0, 3]] and c["rears"][0][1] == CO.DRAIN
    r = S.check_part(c, X.PROTOCOL["not_scripts"], P=12)
    assert r["meets"] and r["delay"] == 1  # each relay fires the tick it fills; the wire costs one tick
    # nodes are reordered so input k is node k (the tests feed input k into node k)
    d = CO.compose({"b": b, "a": a}, [("a", 0, "b", "A")], {"A": ("a", "A")}, ["copy"], "copy", m, OFFICIAL, "x")
    assert d["inputs"] == {"A": 0} and d["nodes"] == ["a.0", "b.0"] and d["weights"] == c["weights"]


def test_the_composed_or_meets_the_standard(monkeypatch):
    monkeypatch.chdir(ROOT)
    h = CO.composed_or()
    assert h["N"] == 17 and h["inputs"] == {"A": 0, "B": 1}
    r = S.check_part(h, X.PROTOCOL["gate_scripts"], P=12)
    assert r["meets"], r["checks"]
    assert r["delay"] == 6 and set(r["out_sizes"]) == {3}  # exactly m for A, B and A with B
    assert set(r["delays"]) == {"A", "B", "AB"}


def test_wire_delays_and_the_composed_or_with_delays(monkeypatch):
    # a wire's delay (default 1) goes on the edges into the next part; a delay-0 wire saves its tick
    m = 3
    a, b = CO.relay(m, OFFICIAL), CO.relay(m, OFFICIAL)
    one = CO.compose({"a": a, "b": b}, [("a", 0, "b", "A", 1)], {"A": ("a", "A")}, ["copy"], "copy", m, OFFICIAL, "x")
    assert "delays" not in one  # all delays 1: the same part as before, no delay columns
    for d, want in [(0, 0), (2, 2), (3, 3)]:
        c = CO.compose({"a": a, "b": b}, [("a", 0, "b", "A", d)], {"A": ("a", "A")}, ["copy"], "copy", m, OFFICIAL, "x")
        assert c["delays"] == [[1, d, 1], [1, 1, 1]]
        assert S.check_part(c, X.PROTOCOL["not_scripts"], P=12)["delay"] == want
    # the OR: the relay becomes a delay-2 wire (same delay 6); a delay-0 wire out of AND's port
    # meets the standard only with the XOR wire shortened to 1 to match it (delay 5, one node fewer)
    monkeypatch.chdir(ROOT)
    # delay-0 buffer wires on both paths too (Kayra, 2026-12-01): aligned, delay 4 is the lowest
    for (xw, pw, bw), meets, delay in [((2, 1, 1), True, 6), ((1, 0, 1), True, 5), ((2, 0, 1), False, None),
                                       ((1, 0, 0), True, 4), ((0, 0, 0), False, None)]:
        h = CO.composed_or_delays(xw, pw, buf_wire=bw)
        assert h["N"] == 16
        r = S.check_part(h, X.PROTOCOL["gate_scripts"], P=12)
        assert r["meets"] == meets, (xw, pw, bw, r["checks"])
        if meets:
            assert r["delay"] == delay and set(r["out_sizes"]) == {3}


# ---- pipelined parts (Kayra, 2026-11-30) ---------------------------------------------------------
def test_random_chains_of_library_parts_add_up_their_delays():
    # chains of library parts with no clock of their own: each meets the standard on P = 12, with the
    # delay the parts' delays added up plus one tick per wire, even when that is longer than P
    lib = CO.chain_parts()
    rng = np.random.default_rng(2026_11_30)
    seen_long = False
    for _ in range(4):
        kinds = [str(k) for k in rng.choice(["xor", "anb", "relay"], int(rng.integers(2, 7)))]
        c, want = CO.chain(kinds, lib)
        r = S.check_part(c, X.PROTOCOL["not_scripts"], P=12)
        assert r["meets"] and r["delay"] == want, (kinds, r["checks"], r["delay"], want)
        seen_long |= want > 12
    c, want = CO.chain(["anb"] * 6, lib)  # 6 x 2 + 5 wires = 17 > 12: two events in flight at once
    r = S.check_part(c, X.PROTOCOL["not_scripts"], P=12)
    assert want == 17 and r["meets"] and r["delay"] == 17
    assert not S.check_part(c, X.PROTOCOL["not_scripts"], P=12, window=True)["meets"]  # the window reading fails it


def test_a_not_in_a_chain_needs_its_input_on_the_clock():
    # the NOT runs on its own well: it works only when its input arrives on a clock tick, so the path
    # before it is padded to a multiple of P; then the delays add up as for any other part
    lib = CO.chain_parts()
    rng = np.random.default_rng(7)
    prefix = [str(k) for k in rng.choice(["xor", "anb"], 2)]
    arrive = sum(lib[k]["delay"] for k in prefix) + len(prefix)
    pad = (-arrive) % 12
    c, want = CO.chain(prefix + ["relay"] * pad + ["not"], lib)
    r = S.check_part(c, X.PROTOCOL["not_scripts"], P=12)
    assert c["target"] == "NOT" and r["meets"] and r["delay"] == want
    c, _ = CO.chain(prefix + ["relay"] * (pad + 1) + ["not"], lib)  # one tick off the clock
    assert not S.check_part(c, X.PROTOCOL["not_scripts"], P=12)["meets"]


def test_pipelined_reading_keeps_the_library_verdicts():
    # every library part has d < P, so both readings agree on it
    for h in json.load(open(os.path.join(ROOT, "parts", "derived.json")))["hits"][:6]:
        sc = X.PROTOCOL["gate_scripts"] if h["target"] != "memory" else X.PROTOCOL["memory_scripts"]
        a = S.check_part(h, sc, P=12, gain=int(h.get("gain", 1)), window=True)
        b = S.check_part(h, sc, P=12, gain=int(h.get("gain", 1)))
        assert a["checks"] == b["checks"] and a["delay"] == b["delay"], h["name"]
