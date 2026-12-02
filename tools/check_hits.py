"""Check search hits on many fresh scripts, several boot lengths and longer waits, so a hit that only
learned its test by heart, or that never settles, is caught.

    python tools/check_hits.py results/grow-wells-small/on/hits.json --scripts 300

For every hit (gates, NOT and memory). A part with several exits (Kayra, 2026-12-02) is checked the
same way, with each exit judged by its own truth table ("outputs", one target per exit) on the same
scripts and in the boot scan, and every exit silent in the waits.

1. The official and held-out scripts again, after the protocol's boot (experiments.PROTOCOL["boot"],
   64 quiet ticks; NOT hits made with the old power test: its power warm-up), with the orbs the hit
   sends out during the boot. NOT hits are checked with the NOT test they were made with
   (their "not_test"; hits without it used the old power test).
2. `--scripts` fresh scripts made from new seeds (never the official or the held-out ones) for every
   pair (longest wait in `--wait-max`, boot in `--boot`). The default boots 64, 80 and 120 and waits up
   to 24, 48 and 99 ticks make sure a machine that only works right after one boot length, or that
   drifts during long waits, is caught. A hit passes a script only if every answer is right and (gates
   and memory) it stays silent in every wait.
3. The boot scan: for every boot length in `--scan` (default 0 to 120), the hit runs quietly for that
   many ticks, then gets one event of each kind (gates A, B, AB; NOT A and no signal; copy A and no
   signal; memory S, R, Read,
   and Set followed at once by Read), each from the same booted state, and the answer is checked.
   The report lists the boot lengths after which the first answer is wrong. A short boot is allowed to
   go wrong (the official test never asks a machine to work while booting); a wrong answer after long
   boots means the machine never settles.

Output during a boot is never an answer. Uses the plain numpy simulator, not the compiled score the
search used. Writes the report to stdout and, with --out, to a file.
"""

import argparse
import json
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import numpy as np  # noqa: E402

from orbgraph import evolve as E  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402
from orbgraph import experiments as X  # noqa: E402
from orbgraph.sim import Batch, join_graph, split_graph  # noqa: E402


def exits_of(h):
    """How many exits the part has (weights N x (N + E))."""
    W = np.array(h["weights"], np.int64)
    return W.shape[1] - W.shape[0]


def outputs_of(h):
    """One target per exit for a part with several exits (Kayra, 2026-12-02: each exit is judged by its
    own truth table), None for a one-exit hit (judged by its target, as before)."""
    E_ = exits_of(h)
    if E_ == 1:
        return None
    outs = h.get("outputs")
    if not outs or len(outs) != E_:
        raise ValueError(f"a part with {E_} exits needs \"outputs\": one target per exit")
    return list(outs)


def graph_of(h):
    """The hit as one array, in the form the compiled code and evolve.exact_details read (with several
    exits, split it again with exits_of(h))."""
    W = np.array(h["weights"], np.int64)
    R = np.array(h["rears"], np.int64) if "rears" in h else None
    wells = np.array(h["wells"], np.int64) if "wells" in h else None
    D = np.array(h["delays"], np.int64) if "delays" in h else None
    return join_graph(W, R, wells, D)


def ranges(xs):
    """[2, 4, 5, 6, 9] -> '2, 4-6, 9'."""
    out, xs = [], sorted(xs)
    i = 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
            j += 1
        out.append(str(xs[i]) if i == j else f"{xs[i]}-{xs[j]}")
        i = j + 1
    return ", ".join(out)


def scan_events(target):
    """The first events the boot scan tries: (name, script) with the answer wanted for each event."""
    if target in X.GATE_NAMES:
        t = X.GATE_NAMES[target]
        return [(e, [[e, 0]], [t[e]]) for e in ("A", "B", "AB")]
    if target == "NOT":
        return [("A", [["A", 0]], [False]), ("no signal", [["-", 0]], [True])]
    if target in X.ADDER3_NAMES:  # a full adder's outputs: every event of the three inputs
        return [(e, [[e, 0]], [X.ADDER3_NAMES[target][e]]) for e in X.ADDER3_EVENTS]
    if target == "copy":  # a copy / splitter answers A on every exit, nothing without it
        return [("A", [["A", 0]], [True]), ("no signal", [["-", 0]], [False])]
    return [("S", [["S", 0]], [False]), ("R", [["R", 0]], [False]), ("Read", [["Rd", 0]], [False]),
            ("S then Read", [["S", 0], ["Rd", 0]], [False, True])]


def boot_scan(h, scan):
    """{boot length: [names of first events answered wrong]} for every boot in scan."""
    M = graph_of(h)
    _, bits, _, power, _, _, window, names = E._scripts_for(h["target"], not_test=E.hit_not_test(h))
    outs = outputs_of(h)
    W, R, wells, D = split_graph(M, exits_of(h), delays=True)
    N = W.shape[0]
    first = 1 if power else 0
    slot_nodes = np.array([[first + s for s in range(len(names) - first)]])
    slot_of = {e: tuple(s for s in range(3) if b & (1 << s)) for e, b in bits.items()}
    pw = None
    if power:
        pw = np.zeros((1, N), np.int64)
        pw[0, 0] = 1
    b = Batch(W[None], h["rules"], R=None if R is None else R[None], wells=None if wells is None else wells[None],
              D=None if D is None else D[None])
    wrong = {}
    events = scan_events(h["target"])
    # several exits: each exit wants its own target's answers to the same events
    per_exit = [scan_events(t) for t in outs] if outs else [events]
    for boot in range(max(scan) + 1):
        if boot in scan:
            bad = []
            for i, (name, script, _) in enumerate(events):
                want = np.array([ev[i][2] for ev in per_exit]).T  # (events, exits)
                c = b.take(np.array([0]))
                ans, _ = X.run_script(c, slot_nodes, np.array([h["pulse"]]), script, slot_of, window, pw,
                                      all_exits=True)
                if not ((ans[0] > 0) == want).all():
                    bad.append(name)
            wrong[boot] = bad
        b.step(pw)
    return wrong


def one_setting(job):
    n, h, wait_max, boot, count, seed = job
    scripts = E.fresh_scripts(h["target"], count, wait_max, seed + wait_max)
    d = E.exact_details(graph_of(h), h["pulse"], h["rules"], h["target"], scripts=scripts, warm=boot,
                        not_test=E.hit_not_test(h), outputs=outputs_of(h))
    return n, wait_max, boot, d["passed"]


def describe(n, h):
    nt = f", NOT test {E.hit_not_test(h)}" if h["target"] == "NOT" else ""
    outs = outputs_of(h)
    nt += f", {len(outs)} exits ({', '.join(outs)})" if outs else ""
    return (f"hit {n}: {h['target']}{nt}, {h['N']} nodes, pulse {h['pulse']}, runs on wells: {h.get('runs_on_wells', False)}, "
            f"rules {h.get('rule_set', '?')}, run {h.get('run', '?')}; saved with boot {h.get('boot', 0)}: "
            f"official {h.get('exact_official', 'not recorded')}, held out {h.get('exact_held_out', 'not recorded')}"
            + (f" ({h['name']}, {h.get('origin')})" if h.get("name") else ""))  # hand-built parts have no search record


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("hits")
    ap.add_argument("--scripts", type=int, default=300)
    ap.add_argument("--wait-max", default="24,48,99")
    ap.add_argument("--boot", default="64,80,120")
    ap.add_argument("--scan", default="0-120", help="boot lengths for the boot scan, a range a-b")
    ap.add_argument("--seed", type=int, default=7_000)
    ap.add_argument("--only", default="", help="comma list of hit numbers to check (default: all)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args(argv)
    data = F.load(a.hits)
    hits = list(enumerate(data["hits"]))
    if a.only:
        keep = {int(x) for x in a.only.split(",")}
        hits = [(n, h) for n, h in hits if n in keep]
    waits = [int(x) for x in a.wait_max.split(",")]
    boots = [int(x) for x in a.boot.split(",")]
    lo, hi = (int(x) for x in a.scan.split("-"))
    scan = set(range(lo, hi + 1))

    jobs = [(n, h, w, bt, a.scripts, a.seed) for n, h in hits for w in waits for bt in boots]
    with Pool(a.workers) as pool:
        got = {(n, w, bt): p for n, w, bt, p in pool.map(one_setting, jobs)}
        scans = dict(zip([n for n, _ in hits], pool.starmap(boot_scan, [(h, scan) for _, h in hits])))

    boot = X.PROTOCOL["boot"]
    lines = [f"check_hits {a.hits}: {a.scripts} fresh scripts per setting (seed {a.seed}), protocol boot {boot} "
             f"(NOT hits made with the old power test: power warm-up {X.SCRIPT['power_warm']}), boot scan {lo}-{hi}", ""]
    verdicts = []
    for n, h in hits:
        M = graph_of(h)
        nt = E.hit_not_test(h)
        outs = outputs_of(h)
        off = E.exact_details(M, h["pulse"], h["rules"], h["target"], official=True, not_test=nt, outputs=outs)
        held = E.exact_details(M, h["pulse"], h["rules"], h["target"], official=False, not_test=nt, outputs=outs)
        lines.append(describe(n, h))
        lines.append(f"  with the protocol boot: official {off['passed']}/{off['scripts']}, held out "
                     f"{held['passed']}/{held['scripts']}; orbs out during the boot: {off['boot_out']}")
        fresh_ok = True
        for w in waits:
            row = []
            for bt in boots:
                p = got[(n, w, bt)]
                fresh_ok &= p == a.scripts
                row.append(f"boot {bt}: {p}/{a.scripts}")
            lines.append(f"  fresh scripts, waits up to {w}: " + ", ".join(row))
        bad = sorted(b for b, ev in scans[n].items() if ev)
        if bad:
            lines.append(f"  boot scan: first event wrong after boots {ranges(bad)}")
            late = [b for b in bad if b >= min(boots)]
            for b in late[:5]:
                lines.append(f"    after boot {b}: wrong on {', '.join(scans[n][b])}")
        else:
            lines.append(f"  boot scan: first event right after every boot {lo}-{hi}")
        late = [b for b in bad if b >= boot]
        ok = off["pass"] and held["pass"] and fresh_ok and not late
        verdicts.append((n, ok))
        lines.append(f"  verdict: {'PASSES' if ok else 'FAILS'} the checker"
                     + ("" if ok else " (" + ", ".join(x for x, c in [
                         ("official", not off["pass"]), ("held out", not held["pass"]),
                         ("fresh scripts", not fresh_ok), (f"first event wrong after a boot of {boot} or more", bool(late))]
                         if c) + ")"))
        lines.append("")
    passed = [n for n, ok in verdicts if ok]
    lines.append(f"{len(passed)} of {len(verdicts)} hits pass the checker: {passed}")
    text = "\n".join(lines)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")
    return verdicts


if __name__ == "__main__":
    main()
