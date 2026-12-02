"""A part file may name its own clock (the NOT family, Kayra 2026-11-30): tools/check_parts.py checks
such a part on that clock, and a part without one on the default (`--clock`)."""

import json
import os
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))

import check_parts as CP  # noqa: E402


def test_a_part_with_its_own_clock_is_checked_on_it_others_on_the_default(tmp_path, monkeypatch):
    xor = json.load(open(os.path.join(ROOT, "parts", "derived.json")))["hits"][8]  # XOR #6, works on 2-24
    assert xor["target"] == "XOR" and "clock" not in xor
    own = dict(xor, clock=6, name="XOR on its own clock")
    plain = dict(xor, name="XOR on the default clock")
    f = tmp_path / "parts.json"
    f.write_text(json.dumps({"meta": {}, "hits": [own, plain]}))
    # the slow measurements beside the checks don't depend on the clock: skip them here
    monkeypatch.setattr(CP.S, "cycle_time", lambda h: (2, []))
    monkeypatch.setattr(CP.S, "clocks_that_work", lambda h, sc, periods, gain=1: [])
    monkeypatch.setattr(CP.S, "accepts_at_rest", lambda h: {})
    monkeypatch.setattr(CP.S, "accepts_all", lambda acc: True)
    out = tmp_path / "out.txt"
    CP.main([str(f), "--fresh", "0", "--workers", "1", "--clock", "12", "--out", str(out)])
    cards = {c["name"]: c for c in json.load(open(tmp_path / "out-cards.json"))}
    assert cards["XOR on its own clock"]["clock"] == 6
    assert cards["XOR on the default clock"]["clock"] == 12
    assert all(c["meets"] for c in cards.values())
    assert json.load(open(tmp_path / "out.json"))["protocol"]["own_clocks"] == [6]
