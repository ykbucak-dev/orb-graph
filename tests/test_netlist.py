"""The composer (docs/compiler.md, "The composer spec"): netlists in, composed parts out."""
import os
import sys

import numpy as np
import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)

from orbgraph import evolve as EV  # noqa: E402
from orbgraph import experiments as X  # noqa: E402
from orbgraph import netlist as NL  # noqa: E402
from orbgraph import standard as S  # noqa: E402
import netlist as T  # noqa: E402  (tools/netlist.py)

FULL_ADDER = open(os.path.join(ROOT, "examples", "full-adder.net")).read()


def one_gate(g):
    ins = "A" if g == "NOT" else "A B"
    return NL.parse(f'netlist "{g}"\ninputs {ins}\noutputs Y\nY = {g} {ins}\n')


# ---- the parser ----------------------------------------------------------------------------------
@pytest.mark.parametrize("text, says", [
    ("inputs A\noutputs Y\nY = NAND A A\n", "line 3: unknown gate"),
    ("inputs A B\noutputs Y\nY = AND A\n", "line 3: AND takes 2"),
    ("inputs A\noutputs Y\nY = NOT A\nY = NOT A\n", "line 4: Y is already driven on line 3"),
    ("inputs A\noutputs Y\nY = AND A Z\n", "line 3: Z is never driven"),
    ("inputs A\noutputs Y\nY = AND A Z\nZ = OR Y A\n", "a loop"),
    ("inputs A B\noutputs Y\nY = NOT A\n", "input B is never used"),
    ("inputs A\noutputs Q\nY = NOT A\n", "output Q is never driven"),
    ("inputs A\noutputs Y\nclock 13\nY = NOT A\n", "line 3: the clock must be one of"),
    ("inputs A\noutputs Y\nA = NOT A\nY = NOT A\n", "A is an input"),
    ("inputs A\nY = NOT A\n", "needs an inputs line and an outputs line"),
    ("inputs A\noutputs Y\nY := NOT A\n", "line 3: can't read"),
])
def test_the_parser_refuses_mistakes_with_the_line(text, says):
    with pytest.raises(NL.NetlistError, match=says):
        NL.parse(text)


def test_parse_write_round_trip_and_truth_table():
    net = NL.parse(FULL_ADDER)
    assert [g[:3] for g in NL.parse(NL.write(net))["gates"]] == [g[:3] for g in net["gates"]]
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                assert NL.outputs_of(net, {"A": a, "B": b, "C": c}) == [(a + b + c) % 2, int(a + b + c >= 2)]


def test_gates_no_output_needs_are_dropped():
    net = NL.parse("inputs A B\noutputs Y\nY = AND A B\nZ = NOT A\n")
    assert net["dropped"] == ["Z"] and [g[0] for g in net["gates"]] == ["Y"]


# ---- compiled parts against the official checker ---------------------------------------------------
@pytest.mark.parametrize("g, target", [("AND", "AND"), ("OR", "OR"), ("XOR", "XOR"), ("NOT", "NOT"),
                                       ("ANDNOT", "A AND NOT B")])
def test_one_gate_netlists_meet_the_standard(g, target):
    h, info = T.compile_netlist(one_gate(g))
    h = dict(h, target=target)
    if g == "NOT":
        h["not_test"] = "quiet"
    sc = X.PROTOCOL["not_scripts"] if g == "NOT" else X.PROTOCOL["gate_scripts"]
    r = S.check_part(h, sc, P=12)
    assert r["meets"], r["checks"]
    assert r["delay"] == info["D"]


def test_the_full_adder_netlist_meets_the_standard():
    net = NL.parse(FULL_ADDER)
    h, info = T.compile_netlist(net)
    h = dict(h, target="SUM3")
    assert S.outputs_of(h) == ["S", "CO"]
    h["outputs"] = ["SUM3", "CARRY3"]
    sc = EV._scripts_for("SUM3", True)[0]
    r = S.check_part(h, sc, P=12)
    assert r["meets"], r["checks"]
    assert r["delay"] == info["D"]
    assert T.check_compiled(h, net, info)["meets"]


# ---- random circuits ----------------------------------------------------------------------------
def test_random_circuits_compile_right_with_exact_costs():
    rng = np.random.default_rng(2026_12_11)
    lib_nodes = T.nodes_of(T.library(12))
    for _ in range(12):
        n_in = int(rng.integers(1, 5))
        net = NL.random_netlist(rng, n_in, int(rng.integers(n_in, 8)), int(rng.integers(1, 4)))
        h, info = T.compile_netlist(net)
        r = T.check_compiled(h, net, info, n_events=24)
        assert r["meets"], (NL.write(net), r)
        assert h["N"] == T.predicted_nodes(net, info, lib_nodes), NL.write(net)
        assert info["relays"] == T.predicted_relays(net, info), NL.write(net)


@pytest.mark.parametrize("P", [15, 24])
def test_other_clocks_use_their_not(P):
    # a NOT behind an XOR: its input is held back to the next clock tick, P
    net = NL.parse(f"inputs A B\noutputs Y\nclock {P}\nX = XOR A B\nY = NOT X\n")
    h, info = T.compile_netlist(net)
    assert info["land"]["Y"] == P and info["D"] == P + 1
    assert T.check_compiled(h, net, info, n_events=20)["meets"]


def test_an_input_straight_to_an_output():
    # A is used twice (the AND and the output), so it goes through a splitter: the AND lands at 1
    net = NL.parse("inputs A B\noutputs A Y\nY = AND A B\n")
    h, info = T.compile_netlist(net)
    assert info["D"] == 3 and info["relays"] == 2 and T.check_compiled(h, net, info)["meets"]


def test_the_checker_catches_a_wrong_part():
    # the same compiled part judged against another netlist must fail: the checker reads the truth table
    h, info = T.compile_netlist(one_gate("AND"))
    assert not T.check_compiled(h, one_gate("OR"), info)["meets"]
    h, info = T.compile_netlist(one_gate("XOR"))
    assert not T.check_compiled(h, one_gate("XOR"), dict(info, D=info["D"] + 1))["meets"]
