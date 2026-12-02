"""Record one run of a part as a run file, for the viewer (roadmap step 4, planned with Kayra 2026-12-01).

    python tools/orb_run.py parts/text/or.orb                       # the default script (below)
    python tools/orb_run.py parts/text/and.orb --inputs "A@0 B@0 A+B@24"
    python tools/orb_run.py parts/text/and.orb --inputs "A@0" --pulse 6 --ticks 30
    python tools/orb_run.py "memory cell, output port"              # a part by its name
    python tools/orb_run.py results/grow-standard-small/hits.json --hit 15
    python tools/orb_run.py parts/text/or.orb --html                # also a page that plays it (double-click it)

It runs the part on the plain tick (orbgraph/reference.py) with the recorder (orbgraph/record.py)
listening, and writes results/runs/<name>.run.json (or --out). It adds no rule: the run is the
reference tick's, and the recorder checks the orb count on every tick.

- **The boot**: every run starts with the fixed 64 quiet ticks (PROTOCOL["boot"]; wells pump, nothing
  is fed), and they are in the file, so you can watch the part start up.
- **--inputs**: events as NAME@TICK, where tick 0 is the first tick after the boot. NAME is an input
  name (the part's own, like A, B, S, R, Rd); A+B@24 feeds both in the same tick. Each event feeds one
  pulse into each named input.
- **No --inputs**: the first official test script for the part's function, with its events on the
  clock as the checker plays them (one event every P ticks, a wait of w adding w // P empty periods).
  The clock is the part's own (`clock`) or 12; the first event is on the first clock tick after the
  boot (tick 8 at P = 12, since the wells count from tick 0 of the boot, and 72 is the first multiple
  of 12 after 64).
- **The pulse** is the part's own (`pulse`) unless --pulse is given. The file records which.
- **--ticks**: how many ticks to run after the boot (default: the last event + 3 clock periods).
- **--html**: also write the viewer page (viewer/viewer.html) with this run built in, next to the run
  file: one file that plays the run, works offline and can be sent to anyone.

The run file saves the part, its rules and rule set, the protocol (boot, clock, pulse and where it
came from, the script), the tick that made it, the label, and one record per tick (see record.py).
"""

import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from orbgraph import controllers as C  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402
from orbgraph import evolve as E  # noqa: E402
from orbgraph import experiments as X  # noqa: E402
from orbgraph import reference  # noqa: E402
from orbgraph import standard as S  # noqa: E402
from orbgraph import text as T  # noqa: E402
from orbgraph.record import Recorder  # noqa: E402

FORMAT = "orb graph run file 1"
MADE_BY = "orbgraph/reference.py step, with the recorder orbgraph/record.py listening"
DEFAULT_CLOCK = 12


def load_part(arg, hit=None):
    """A part from an .orb file, a JSON file (with --hit), or a part's name."""
    if arg.endswith(".orb"):
        return T.read(open(arg).read())[0]
    if arg.endswith(".json"):
        if hit is None:
            raise SystemExit("a JSON file needs --hit N")
        return F.load(arg)["hits"][hit]
    import orb_text
    f, i, key = orb_text.find_part(arg)
    return orb_text.resolve(f, i, key)


def input_nodes(h):
    """{input name: node}: the part's own names, else the test's slot names (slot s is node s)."""
    ins = h.get("inputs")
    if isinstance(ins, dict) and ins:
        return {k: int(v) for k, v in ins.items()}
    names = E._scripts_for(h["target"], True, not_test=E.hit_not_test(h) or "quiet")[7]
    if E.hit_not_test(h) == "power":
        names = names[1:]
    return {n: s for s, n in enumerate(names)}


def parse_inputs(text, names):
    """'A@0 B@0 A+B@24' -> [(tick, [names])], checked against the part's input names."""
    out = []
    for word in text.split():
        m = re.fullmatch(r"([A-Za-z0-9_.+]+)@(\d+)", word)
        if not m:
            raise SystemExit(f"--inputs: can't read {word!r}; write NAME@TICK, like A@0 or A+B@12")
        ns = m.group(1).split("+")
        for n in ns:
            if n not in names:
                raise SystemExit(f"--inputs: {n!r} is not an input of this part (inputs: {', '.join(names)})")
        out.append((int(m.group(2)), ns))
    return out


def default_script(h, boot, P):
    """The first official script, on the clock: [(tick after the boot, [names])], and its source."""
    scripts, bits, *_, names = E._scripts_for(h["target"], True, not_test=E.hit_not_test(h) or "quiet")
    if E.hit_not_test(h) == "power":
        raise SystemExit("NOT hits made with the old power test can't be played with the default script")
    t = S.clock_boot(boot, P) - boot
    out = []
    for ev, wait in S.clocked(scripts[0], P):
        ns = [names[s] for s in range(len(names)) if bits[ev] & (1 << s)]
        out.append((t, ns, ev))
        t += P + wait
    return out


def commit():
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True,
                              cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip() or None
    except OSError:
        return None


def record_run(h, inputs=None, ticks=None, pulse=None, controllers=(), boot=None):
    """Run part h and return the run file (a dict). inputs: None (the default script), or a list of
    (tick after the boot, [input names]). controllers: blind controllers (their ticks count from tick 0
    of the boot); the weights are saved on every tick one changes them."""
    boot = X.PROTOCOL["boot"] if boot is None else boot
    W, R, wells, D = T.graph(h)
    if h.get("delays") is None:
        D = None
    N, E_ = len(W), T.exits_of(h)
    P = int(h.get("clock") or DEFAULT_CLOCK)
    m = int(pulse) if pulse is not None else int(h["pulse"])
    nodes = input_nodes(h)
    if inputs is None:
        script = default_script(h, boot, P)
        source = f"the first official {h['target']} script, events on clock {P}"
    else:
        script = [(t, ns, "+".join(ns)) for t, ns in inputs]
        source = "--inputs"
    if ticks is None:
        ticks = (max(t for t, *_ in script) if script else 0) + 3 * P
    feed = {}
    for t, ns, _ in script:
        x = feed.setdefault(boot + t, [0] * N)
        for n in ns:
            x[nodes[n]] += m
    C.check_controllers(list(controllers), N, E_)
    rules = h["rules"]
    state = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 0}
    rec = Recorder()
    outputs, edited = [], False
    for t in range(boot + ticks):
        for c in controllers:
            change = c.act(t)
            if change is not None:
                node, col, delta = change
                W[node][col] += delta
                if W[node][col] < 0:
                    raise ValueError(f"tick {t}: a controller took weight {node} -> {col} below 0")
                rec.weights = [row[:] for row in W]
                edited = True
        outputs.append(reference.step(W, rules, state, feed.get(t, [0] * N), R, wells, D, rec=rec))
        if not rec.matches(state):
            raise AssertionError(f"tick {t}: the recorder's orbs in flight don't match the tick's")
    names = T.default_names(h)
    W0, R0, wl0, D0 = T.graph(h)
    return {
        "format": FORMAT,
        "made_by": {"tick": MADE_BY, "tool": "tools/orb_run.py", "commit": commit()},
        "name": h.get("name"), "target": h.get("target"), "origin": h.get("origin"),
        "rules": rules, "rule_set": h.get("rule_set"),
        "protocol": {"boot": boot, "clock": P, "pulse": m, "pulse_from": "--pulse" if pulse is not None else "part",
                     "script_from": source, "ticks_after_boot": ticks,
                     "script": [{"tick": t, "inputs": ns, "nodes": [nodes[n] for n in ns], "event": ev}
                                for t, ns, ev in script]},
        "label": C.record(orbs_fed=bool(script), settings_edited=edited),
        "N": N, "E": E_, "names": names, "inputs": nodes,
        "waste_sinks": T.sinks_of(h),  # found from the graph (orbgraph/sinks.py); the viewer notes them
        "graph": {"weights": W0, "rears": R0, "wells": wl0, "delays": D0},
        "text": T.write(h),
        "outputs": outputs,
        "ticks": rec.ticks,
    }


VIEWER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "viewer", "viewer.html")
SLOT = '<script id="run-data" type="application/json"></script>'


def viewer_page(run):
    """The viewer page with this run built in."""
    page = open(VIEWER, encoding="utf-8").read()
    if page.count(SLOT) != 1:
        raise ValueError("viewer/viewer.html has lost its run-data slot")
    data = json.dumps(run, separators=(",", ":")).replace("</", "<\\/")
    return page.replace(SLOT, SLOT.replace("></script>", ">" + data + "</script>"))


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "part").lower()).strip("-")[:60]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("part", help="an .orb file, a JSON file (with --hit) or a part's name")
    ap.add_argument("--hit", type=int, help="which hit of a JSON file")
    ap.add_argument("--inputs", help='events as NAME@TICK, tick 0 = first tick after the boot: "A@0 B@0 A+B@24"')
    ap.add_argument("--pulse", type=int, help="orbs per input event (default: the part's own pulse)")
    ap.add_argument("--ticks", type=int, help="ticks to run after the boot (default: last event + 3 clock periods)")
    ap.add_argument("--out", help="the run file (default results/runs/<name>.run.json)")
    ap.add_argument("--html", action="store_true", help="also write the viewer page with this run built in")
    a = ap.parse_args(argv)
    h = load_part(a.part, a.hit)
    inputs = parse_inputs(a.inputs, input_nodes(h)) if a.inputs is not None else None
    run = record_run(h, inputs, a.ticks, a.pulse)
    out = a.out or os.path.join("results", "runs", slug(os.path.splitext(os.path.basename(a.part))[0]
                                                         if a.part.endswith(".orb") else h.get("name")) + ".run.json")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w") as f:
        json.dump(run, f, separators=(",", ":"))
    outs = sum(sum(o) for o in run["outputs"][run["protocol"]["boot"]:])
    print(f"{out}: {len(run['ticks'])} ticks ({run['protocol']['boot']} boot), {len(run['protocol']['script'])} events, "
          f"{outs} orbs out after the boot, {os.path.getsize(out) // 1024} KB")
    if a.html:
        page = re.sub(r"(\.run)?\.json$", "", out) + ".html"
        with open(page, "w", encoding="utf-8") as f:
            f.write(viewer_page(run))
        print(f"{page}: the viewer with this run built in")


if __name__ == "__main__":
    main()
