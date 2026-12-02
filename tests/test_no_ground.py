"""The no-ground check (Kayra, 2026-12-02): orbs in ground nodes count in the clean-reset twin compare,
so a part whose ground fills on an event the ideal twin doesn't get misses "clean reset"."""
import json

import numpy as np
import pytest

from orbgraph import evolve as E
from orbgraph import standard as S

OLD = [("parts/derived.json", "memory cell, output port", "memory"),
       ("parts/derived.json", "A AND NOT B grow-wells-small/on #2, output port, scaled x3", "A AND NOT B"),
       ("parts/derived.json", "A AND NOT B grow-wells-small/on #4, scaled x3", "A AND NOT B")]
NEW = [("parts/hand-built.json", "memory cell, busy sink (hand)", "memory"),
       ("parts/waste-sinks.json", "A AND NOT B grow-wells-small/on #2, output port, scaled x3, waste sink", "A AND NOT B"),
       ("parts/waste-sinks.json", "A AND NOT B grow-wells-small/on #4, scaled x3, waste sink", "A AND NOT B")]


def _part(path, name):
    return next(h for h in json.load(open(path))["hits"] if h["name"] == name)


def _check(h, target):
    gain = int(h.get("gain", 1))
    return S.check_part(h, E._scripts_for(target, True)[0], P=12, gain=gain)


@pytest.mark.parametrize("path,name,target", OLD)
def test_old_ground_parts_miss_only_clean(path, name, target, monkeypatch):
    h = _part(path, name)
    assert S.ground_nodes(h)
    r = _check(h, target)
    assert not r["checks"]["clean"] and r["ground_nodes"] == S.ground_nodes(h)
    assert all(v for k, v in r["checks"].items() if k != "clean")
    monkeypatch.setattr(S, "GROUNDS_IN_TWIN", False)  # with grounds left out, as before 2026-12-02
    assert _check(h, target)["meets"]


@pytest.mark.parametrize("path,name,target", NEW)
def test_rebuilt_parts_have_no_ground_and_meet(path, name, target):
    h = _part(path, name)
    assert S.ground_nodes(h) == []
    assert _check(h, target)["meets"]


def test_rebuilt_parts_spend_the_same():
    for (po, no, _), (pn, nn, _) in zip(OLD, NEW):
        old, new = S.orbs_spent(_part(po, no)), S.orbs_spent(_part(pn, nn))
        assert {k: v["spent"] for k, v in old["per_event"].items()} == \
               {k: v["spent"] for k, v in new["per_event"].items()}
        assert new["idle_per_period"] == 0
        assert all(v["grounds"] == 0 for v in new["per_event"].values())


def test_busy_sink_takes_only_its_own_packet():
    """The memory cell's busy sink K always holds its own packet of 2 after the boot: every other packet
    into it (S's 1, M's 3, its own well's 1) is refused."""
    h = _part("parts/hand-built.json", "memory cell, busy sink (hand)")
    k = h["nodes"].index("K")
    b = S.boot_part(S.graph_of(h), h["rules"], S.clock_boot(64, 12), S.exits_of(h), S.waste_sinks_of(h))
    rng = np.random.default_rng(1)
    names = [h["nodes"][i] for i in S.input_nodes(h)]
    for t in range(600):
        x = None
        if t % 12 == 0:
            x = np.zeros((1, h["N"]), np.int64)
            x[0, rng.integers(len(names))] = 3
        b.step(x)
        assert int(b.stored[0, k]) in (0, 2)  # 0 while its packet is in flight, 2 once it lands
    b.check_books()


def test_every_library_part_has_no_ground():
    import sys
    sys.path.insert(0, "tools")
    import part_cost
    for fn, f, i, h in part_cost.library_parts():
        if "before" in fn or "older" in fn:
            continue  # the replaced parts kept beside the library
        assert S.ground_nodes(h) == [], (fn, h.get("name"))


def _mem():
    return _part("parts/hand-built.json", "memory cell, busy sink (hand)")


def test_the_busy_sink_is_recognised_and_keeps_its_rhythm():
    """Kayra, 2026-12-02: the checkers hold every busy sink to its rhythm on every tick."""
    h = _mem()
    k = h["nodes"].index("K")
    assert S.busy_sinks_of(h) == [(k, 2)] and S.waste_sinks_of(h) == []
    r = _check(h, "memory")
    assert r["meets"] and r["sink_filled"] == 0 and r["busy_sinks"] == [(k, 2)]
    assert E.exact_details(S.graph_of(h), h["pulse"], h["rules"], "memory")["pass"]


def test_a_busy_sink_out_of_rhythm_fails_the_part():
    # a well packet as big as the self-loop's: both packets of 2 meet in room 2, are refused together,
    # and K loses its rhythm (its own packet goes back into it as a returned packet, the well's drains)
    h = dict(_mem())
    k = h["nodes"].index("K")
    h["wells"] = [list(w) for w in h["wells"]]
    h["wells"][k] = [2, 1]
    assert S.busy_sinks_of(h) == [(k, 2)]
    r = _check(h, "memory")
    assert r["sink_filled"] > 0 and not r["meets"]
    assert not E.exact_details(S.graph_of(h), h["pulse"], h["rules"], "memory")["pass"]


def test_a_busy_sink_must_be_in_its_rhythm_by_the_end_of_the_boot():
    h = _mem()
    b = S.boot_part(S.graph_of(h), h["rules"], 1, S.exits_of(h), [], S.busy_sinks_of(h))
    assert b.filled[0] == 1  # one tick of boot: its well has given it only 1 orb
    b = S.boot_part(S.graph_of(h), h["rules"], 64, S.exits_of(h), [], S.busy_sinks_of(h))
    assert b.filled[0] == 0


def test_the_half_adder_answers_sum_and_carry_on_the_same_tick():
    """Kayra's half adder by refusal (2026-12-02): sum on exit 0, carry on exit 1, both at delay 2."""
    h = _part("parts/hand-built.json", "half adder by refusal (Kayra's design)")
    assert S.outputs_of(h) == ["XOR", "AND"] and S.ground_nodes(h) == []
    r = S.check_part(h, E._scripts_for("XOR", True)[0], P=12)
    assert r["meets"] and r["delay"] == 2 and r["exits"] == 2
    sp = S.orbs_spent(h)
    assert {k: v["spent"] for k, v in sp["per_event"].items()} == {"A": 0, "B": 0, "AB": 3}
    assert sp["idle_per_period"] == 0
