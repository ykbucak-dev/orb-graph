"""The recorder (orbgraph/record.py) and the run files (tools/orb_run.py). Run with:  python -m pytest -q

- the recorder only listens: a run with it and one without give the same exits and the same state
  on every tick (random graphs with and without delays, every rule set, two exits, wells, inlets);
- its list of orbs in flight is exactly the tick's own sums on every tick (nothing missing), and the
  orb count holds on every tick (orbs out of the reservoir = stored + in flight);
- hand-made cases: a delay-0 packet lands in wave 1 of the tick it was fired, an echo to a rear node
  keeps its source edge, a refused bounce goes back to the sender;
- run files: the boot is in the file, --inputs ticks count from the end of the boot, the pulse is
  the part's own unless given, a controller's weights are saved on the ticks it changes them, and
  every library part's run file passes its own orb count.
"""

import copy
import json
import subprocess
import sys

import numpy as np
import pytest

from orbgraph import reference
from orbgraph.record import Recorder
from orbgraph.sim import DRAIN, rule_set, rules

RULES = [rules(overflow="share"), rule_set("pushback+fit+inlet"), rule_set("pushback+inlet"),
         rules(True, True, 2, "one", overflow="fit", inputs="inlet"), rules(False, True), rules(False, False, 3)]


def _random(seed, B, N=4, K=3, E=1, dmax=4):
    rng = np.random.default_rng(seed)
    W = rng.integers(0, K + 1, (B, N, N + E))
    W[rng.random(W.shape) < 0.45] = 0
    R = rng.integers(DRAIN, N + 1, (B, N, N))
    R[rng.random(R.shape) < 0.4] = 0
    D = rng.integers(0, dmax + 1, (B, N, N + E))
    D[rng.random(D.shape) < 0.3] = 1
    Wl = np.zeros((B, N, 2), np.int64)
    has = rng.random((B, N)) < 0.3
    Wl[..., 0] = np.where(has, rng.integers(1, 3, (B, N)), 0)
    Wl[..., 1] = np.where(has, rng.integers(1, 5, (B, N)), 0)
    return rng, W, R, Wl, D


def _fresh(N):
    return {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 0}


@pytest.mark.parametrize("delays", [False, True])
@pytest.mark.parametrize("E", [1, 2])
@pytest.mark.parametrize("r", RULES)
def test_recorder_changes_nothing_and_misses_nothing(r, E, delays):
    rng, W, R, Wl, D = _random(10 + E + 3 * delays, B=15, E=E)
    N = W.shape[1]
    for k in range(len(W)):
        Dk = D[k].tolist() if delays else None
        plain, heard, rec = _fresh(N), _fresh(N), Recorder()
        for t in range(120):
            x = (rng.integers(0, 4, N) * (rng.random(N) < 0.3)).tolist()
            o1 = reference.step(W[k].tolist(), r, plain, x, R[k].tolist(), Wl[k].tolist(), Dk)
            o2 = reference.step(W[k].tolist(), r, heard, x, R[k].tolist(), Wl[k].tolist(), Dk, rec=rec)
            assert o1 == o2, (k, t)
            assert plain == heard, (k, t)  # the whole state, every key
            assert rec.matches(heard), (k, t)
            last = rec.ticks[-1]
            assert -last["reservoir"] == sum(last["stored"]) + sum(f["n"] for f in last["flying"]), (k, t)
            assert reference.books(heard) == 0, (k, t)
        assert len(rec.ticks) == 120


OFFICIAL = rule_set("pushback+fit+inlet")


def _run(W, R, D, inputs, ticks, wells=None):
    N = len(W)
    st, rec = _fresh(N), Recorder()
    for t in range(ticks):
        x = inputs.get(t, [0] * N)
        reference.step(W, OFFICIAL, st, x, R, wells, D, rec=rec)
        assert rec.matches(st)
    return rec.ticks


def test_delay_0_packet_lands_in_wave_1():
    # A (threshold 3) -> B with delay 0, B -> exit: A fires in wave 0, B gets it in wave 1 and fires in wave 2
    W = [[0, 3, 0], [0, 0, 3]]
    D = [[1, 0, 1], [1, 1, 1]]
    ticks = _run(W, None, D, {0: [3, 0]}, 2)
    ev = ticks[0]["events"]
    waves = [(e["k"], e.get("node"), e["wave"]) for e in ev if e["k"] in ("fire", "land")]
    assert waves == [("land", 0, -1), ("fire", 0, 0), ("land", 1, 1), ("fire", 1, 2)]
    assert ticks[0]["out"] == [3]
    assert [s["wave"] for s in ticks[0]["subs"]] == [-1, 0, 1, 2]
    assert ticks[0]["flying"] == []


def test_echo_to_rear_node_keeps_its_edge_and_a_refused_bounce_goes_home():
    # S fires 2 into M (room 1) with rear K; K has room 1 too, so the bounce goes back into S
    W = [[0, 2, 0, 0], [0, 0, 0, 3], [0, 0, 0, 2]]  # S, M, K; M -> exit 3, K -> exit 2
    R = [[0, 3, 0], [0, 0, 0], [0, 0, 0]]  # S -> M: refused orbs go to K (code 2 + 1)
    ticks = _run(W, R, None, {0: [2, 2, 1]}, 4)
    assert ticks[0]["flying"] == [{"kind": "packet", "n": 2, "from": 0, "to": 1, "edge": [0, 1], "left": 1, "total": 1}]
    land = [e for e in ticks[1]["events"] if e["k"] == "land"]
    assert land == [{"k": "land", "wave": -1, "node": 1, "what": "packet", "from": 0, "edge": [0, 1], "n": 2,
                     "took": 0, "back": 2, "to": 2, "ticks": 1}]
    assert ticks[1]["flying"] == [{"kind": "echo", "n": 2, "from": 1, "to": 2, "edge": [0, 1], "left": 1, "total": 1}]
    assert ticks[2]["flying"] == [{"kind": "return", "n": 2, "from": 2, "to": 0, "edge": [0, 1], "left": 1, "total": 1}]
    home = [e for e in ticks[3]["events"] if e["k"] == "land"]
    assert home[0]["what"] == "returned" and home[0]["edge"] == [0, 1] and home[0]["took"] == 2


def test_run_tool_boot_inputs_pulse_and_controller(tmp_path):
    out = tmp_path / "and.run.json"
    subprocess.run([sys.executable, "tools/orb_run.py", "parts/text/and.orb", "--inputs", "A@0 B@0 A@12",
                    "--ticks", "30", "--out", str(out)], check=True, capture_output=True)
    run = json.load(open(out))
    assert run["protocol"]["boot"] == 64
    assert run["protocol"]["pulse"] == 3 and run["protocol"]["pulse_from"] == "part"
    assert run["made_by"]["tick"].startswith("orbgraph/reference.py")
    assert run["rules"] == OFFICIAL and run["rule_set"] == "pushback+fit+inlet"
    assert len(run["ticks"]) == 64 + 30 and run["ticks"][64]["tick"] == 64
    fed = [e for e in run["ticks"][64]["events"] if e.get("what") == "input"]
    assert sorted(e["node"] for e in fed) == [0, 1] and all(e["n"] == 3 for e in fed)
    assert run["outputs"][64 + 2] == [3] or sum(sum(o) for o in run["outputs"][64:76]) == 3
    # --pulse
    subprocess.run([sys.executable, "tools/orb_run.py", "parts/text/and.orb", "--inputs", "A@0", "--pulse", "6",
                    "--ticks", "4", "--out", str(out)], check=True, capture_output=True)
    run = json.load(open(out))
    assert run["protocol"]["pulse"] == 6 and run["protocol"]["pulse_from"] == "--pulse"
    assert [e["n"] for e in run["ticks"][64]["events"] if e.get("what") == "input"] == [6]


def test_controller_weights_are_saved_when_they_change():
    sys.path.insert(0, "tools")
    import orb_run
    from orbgraph import controllers as C
    from orbgraph import text as T
    h, _ = T.read(open("parts/text/and.orb").read())
    ctl = C.BlindController([0], [(70, 0, 1, 1), (75, 0, 1, -1)])
    run = orb_run.record_run(h, {}, ticks=20, controllers=[ctl])
    changed = [t["tick"] for t in run["ticks"] if "weights" in t]
    assert changed == [70, 75]
    W0 = np.array(h["weights"])
    assert run["ticks"][70]["weights"][0][1] == W0[0][1] + 1
    assert run["ticks"][75]["weights"] == W0.tolist()
    assert run["label"]["outside"]["settings_edited"]


def test_every_library_part_records_a_default_run():
    sys.path.insert(0, "tools")
    import glob
    import orb_run
    from orbgraph import text as T
    for f in sorted(glob.glob("parts/text/*.orb")):
        h, _ = T.read(open(f).read())
        run = orb_run.record_run(h, None)
        for t in run["ticks"]:
            assert -t["reservoir"] == sum(t["stored"]) + sum(x["n"] for x in t["flying"]), (f, t["tick"])
        json.dumps(run)


def test_default_runs_answer_as_the_cards_say():
    """Every .orb with a card: the default run's output, at each event's tick + the card's delay, is
    exactly the right answer (gain x pulse, or nothing), on every exit by its own target, and gates and memories are
    silent at every other tick after the boot (a NOT answers on every empty clock tick, so only its
    event ticks are checked)."""
    sys.path.insert(0, "tools")
    import glob
    import orb_run
    from orbgraph import evolve as E
    from orbgraph import text as T
    for f in sorted(glob.glob("parts/text/*.orb")):
        h, info = T.read(open(f).read())
        d = int(info["card"]["delay"])
        run = orb_run.record_run(h, None)
        nt = E.hit_not_test(h) or "quiet"
        wants = [E._scripts_for(t, True, not_test=nt)[2] for t in (h.get("outputs") or [h["target"]] * run["E"])]
        size = int(h.get("gain", 1)) * run["protocol"]["pulse"]
        boot, bit, at = run["protocol"]["boot"], 0, set()
        for s in run["protocol"]["script"]:
            ev = s["event"]
            bit = 1 if ev == "S" else 0 if ev == "R" else bit
            t = boot + s["tick"] + d
            at.add(t)
            assert run["outputs"][t] == [size if want(ev, bit) else 0 for want in wants], (f, s)  # each exit its own target
        if h["target"] != "NOT":
            assert not any(sum(o) for t, o in enumerate(run["outputs"]) if t >= boot and t not in at), f


def test_viewer_page_carries_the_run():
    """--html: the viewer page with the run built in, read back exactly (a "</" in a name can't end
    the script tag early), and the page has its controls (sub-step, save picture)."""
    sys.path.insert(0, "tools")
    import orb_run
    import re
    from orbgraph import text as T
    h, _ = T.read(open("parts/text/xor.orb").read())
    h["name"] = "a </script> in a name"
    run = orb_run.record_run(h, [(0, ["A"])], ticks=6)
    page = orb_run.viewer_page(run)
    m = re.search(r'<script id="run-data" type="application/json">(.*?)</script>', page, re.S)
    assert json.loads(m.group(1)) == json.loads(json.dumps(run))
    for want in ('id="sub"', 'id="save"', 'id="scrub"', 'id="play"'):
        assert want in page
