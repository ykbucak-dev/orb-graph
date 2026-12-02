"""Orbs spent per operation (standard.orbs_spent, Kayra 2026-12-01): information only."""
import json

from orbgraph import standard as S


def _part(path, name):
    return next(h for h in json.load(open(path))["hits"] if h["name"] == name)


def _books_hold(sp):
    for v in sp["per_event"].values():
        if isinstance(v["spent"], list):
            continue
        assert v["spent"] == v["inputs"] + v["wells"] - v["answer"]
        assert v["spent"] == v["grounds"] + v["drained"] + v["elsewhere"]


def test_buffer_and_xor():
    buf = _part("parts/fanout.json", "gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3")
    sp = S.orbs_spent(buf)
    assert sp["per_event"]["A"]["spent"] == 9 and sp["per_event"]["A"]["answer"] == 6
    assert sp["idle_per_period"] == 0
    _books_hold(sp)
    xor = _part("parts/derived.json", "XOR grow-wells-boot/xor-on #6, scaled x3")
    sp = S.orbs_spent(xor)
    assert sp["per_event"]["A"]["spent"] == 0 and sp["per_event"]["AB"]["spent"] == 6
    _books_hold(sp)


def test_memory_kinds_and_books():
    mem = _part("parts/derived.json", "memory cell, output port")
    sp = S.orbs_spent(mem)
    assert set(sp["per_event"]) == {"S on 0", "S on 1", "R on 0", "R on 1", "Rd on 0", "Rd on 1"}
    assert sp["per_event"]["Rd on 1"]["spent"] == 0
    _books_hold(sp)


def test_waste_sink_or_spends_the_same():
    """Kayra, 2026-12-01: orbs that go to a drain count as spent, never as returned. The composed OR
    rebuilt with waste sinks spends exactly what the old one did, 18 / 12 / 33, now all into drains
    (none left in a ground node), with idle cost 0."""
    hits = json.load(open("parts/composed.json"))["hits"]
    old = next(h for h in hits if h["name"].endswith("no relay"))
    new = next(h for h in hits if h["name"].endswith("no relay, waste sinks"))
    a, b = S.orbs_spent(old), S.orbs_spent(new)
    for sp in (a, b):
        assert {k: v["spent"] for k, v in sp["per_event"].items()} == {"A": 18, "B": 12, "AB": 33}
        assert sp["idle_per_period"] == 0
        _books_hold(sp)
    for v in b["per_event"].values():
        assert v["grounds"] == 0 and v["drained"] == v["spent"]


def test_drained_matches_the_simulators_record():
    """The drained count (worked out from the books) equals sim.Batch.drained, the simulator's own
    record of fired orbs refused into a drain rear, on the waste-sink OR fed A and B together."""
    import numpy as np
    h = next(h for h in json.load(open("parts/composed.json"))["hits"] if h["name"].endswith("waste sinks"))
    bits, _, warm, _, _, names = S._protocol(h)
    M = S.graph_of(h)
    b = S.boot_part(M, h["rules"], S.clock_boot(warm, 12), S.exits_of(h))
    x = np.zeros((1, M.shape[0]), np.int64)
    x[0, 0] = x[0, 1] = 3
    got = S._spend_run(b.take(np.array([0])), {0: x}, 64, [])
    rec, c = 0, b.take(np.array([0]))
    for t in range(64):
        c.step(x if t == 0 else None)
        rec += int(c.drained[0])
    assert got["drained"] == rec


def test_refill_buffer_is_cheaper():
    """The hand-built gain-2 buffer with a circulating refill (2026-12-01): all six checks on the
    official scripts at P = 12, delay 0, and 1 orb spent per input instead of the old buffer's 9."""
    from orbgraph import evolve as E
    h = _part("parts/hand-built.json", "gain-2 buffer, circulating refill (hand)")
    r = S.check_part(h, E._scripts_for("copy", True)[0], P=12)
    assert r["meets"] and r["delay"] == 0
    sp = S.orbs_spent(h)
    assert sp["per_event"]["A"]["spent"] == 1 and sp["per_event"]["A"]["answer"] == 6
    assert sp["idle_per_period"] == 0
    _books_hold(sp)
