"""check_hits on parts with several exits (Kayra, 2026-12-02): each exit judged by its own truth table."""
import json
import sys

from orbgraph import evolve as E

sys.path.insert(0, "tools")
import check_hits as CH  # noqa: E402


def _hand(name):
    return next(h for h in json.load(open("parts/hand-built.json"))["hits"] if h["name"] == name)


HA = "half adder by refusal (Kayra's design)"


def test_the_half_adder_passes_with_each_exit_by_its_own_target():
    h = _hand(HA)
    assert CH.exits_of(h) == 2 and CH.outputs_of(h) == ["XOR", "AND"]
    for official in (True, False):
        assert E.exact_details(CH.graph_of(h), h["pulse"], h["rules"], "XOR", official=official,
                               outputs=CH.outputs_of(h))["pass"]
    scan = CH.boot_scan(h, set(range(60, 70)))
    assert not any(scan.values())


def test_swapped_exits_fail():
    h = dict(_hand(HA), outputs=["AND", "XOR"])  # sum and carry labelled the wrong way round
    assert not E.exact_details(CH.graph_of(h), h["pulse"], h["rules"], "XOR", outputs=h["outputs"])["pass"]
    scan = CH.boot_scan(h, {64})
    assert set(scan[64]) == {"A", "B", "AB"}


def test_one_exit_hits_are_checked_as_before():
    h = _hand("OR by refusal (Kayra's design)")
    assert CH.outputs_of(h) is None
    assert E.exact_details(CH.graph_of(h), h["pulse"], h["rules"], "OR")["pass"]


def _full_adder(**kw):
    import compose
    return compose.composed_full_adder(**kw) if kw else compose.composed_full_adder()


def test_the_full_adder_wires_each_exit_to_its_place():
    """The first composition with a two-exit part (Kayra, 2026-12-02): sum on exit 0, carry on exit 1,
    both at delay 8; each half adder's exits go where they should."""
    from orbgraph import standard as S
    h = _full_adder()
    assert h["outputs"] == ["SUM3", "CARRY3"] and h["composed_of"]["exits"] == [["pad", 0], ["or", 0]]
    r = S.check_part(h, E._scripts_for("SUM3", True)[0], P=12)
    assert r["meets"] and r["delay"] == 8
    sp = S.orbs_spent(h)
    assert {k: v["spent"] for k, v in sp["per_event"].items()} == \
        {"A": 0, "B": 0, "C": 0, "AB": 3, "AC": 3, "BC": 3, "ABC": 3}
    assert E.exact_details(CH.graph_of(h), h["pulse"], h["rules"], "SUM3", outputs=h["outputs"])["pass"]


def test_the_composer_refuses_a_bad_exit_map():
    import pytest
    import compose
    ha = _hand(HA)
    parts = {"a": ha, "b": compose.relay(3, ha["rules"])}
    with pytest.raises(ValueError):  # an exit named twice, another left out
        compose.compose(parts, [], {"A": ("a", "A")}, ["XOR", "AND", "copy"], "XOR", 3, ha["rules"], "x",
                        exits=[("a", 0), ("a", 0), ("b", 0)])
    with pytest.raises(ValueError):  # outputs must name every unwired exit
        compose.compose(parts, [], {"A": ("a", "A")}, ["XOR"], "XOR", 3, ha["rules"], "x")
    with pytest.raises(ValueError):  # a wire from an exit the part doesn't have
        compose.compose(parts, [("a", 2, "b", "A")], {"A": ("a", "A")}, ["XOR", "AND"], "XOR", 3, ha["rules"], "x")
