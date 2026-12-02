"""How many current results change under the pipelined reading of the standard (Kayra, 2026-11-30)?

    python tools/pipeline_compare.py --out results/pipelined/compare.txt

Every part we have (hand-built, derived, fan-out, the NOT family, the composed OR, and every hit of
results/grow-standard-small as found and as its library candidate or NOT recipe) is checked twice on
its clock (its own "clock", else --clock), on the official and held-out scripts: the window reading
(answer = whatever comes out in the event's clock period, check_part) and the pipelined one (answer =
what comes out exactly at the fixed delay d, check_pipelined). A result "changes" when any of the six
checks, the verdict or the delay differs.
"""

import argparse
import json
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from orbgraph import evolve as E  # noqa: E402
from orbgraph import standard as S  # noqa: E402

FILES = ["parts/hand-built.json", "parts/derived.json", "parts/fanout.json", "parts/not-family.json",
         "parts/composed.json"]
SEARCH = "results/grow-standard-small/hits.json"
CLOCKS = True  # also compare the clocks that work (1-24) for every part that meets the checks


def parts(clock):
    out = []
    for f in FILES:
        for n, h in enumerate(json.load(open(f))["hits"]):
            out.append((f"{f} #{n}: {h.get('name', '')}", h))
    for n, h in enumerate(json.load(open(SEARCH))["hits"]):
        out.append((f"{SEARCH} #{n} as found", h))
        st = h.get("standard", {})
        for key in ("library_part", "not_recipe_part"):
            if st.get(key):
                d = dict(h, **st[key])
                d.pop("standard", None)
                out.append((f"{SEARCH} #{n} {key.replace('_part', '').replace('_', ' ')}", d))
    return [(name, h, int(h.get("clock", clock))) for name, h in out if E.hit_not_test(h) != "power"]


def one(job):
    name, h, P = job
    nt = E.hit_not_test(h)
    sc = E._scripts_for(h["target"], True, not_test=nt)[0] + E._scripts_for(h["target"], False, not_test=nt)[0]
    g = int(h.get("gain", 1))
    a = S.check_part(h, sc, P=P, gain=g, window=True)
    b = S.check_pipelined(h, sc, P, gain=g)
    keys = ("meets", "delay")
    diff = [k for k in S.CHECKS if a["checks"][k] != b["checks"][k]] + [k for k in keys if a[k] != b[k]]
    if CLOCKS and (a["meets"] or b["meets"]) and "clock" not in h:  # parts made for one clock keep it
        a["clocks"] = S.clocks_that_work(h, sc, range(1, 25), gain=g, window=True)
        b["clocks"] = S.clocks_that_work(h, sc, range(1, 25), gain=g)
        if a["clocks"] != b["clocks"]:
            diff.append("clocks that work")
    return name, P, a, b, diff


def _r(xs):
    from check_parts import _ranges
    return _ranges(list(xs)) or "none"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--clock", type=int, default=12)
    ap.add_argument("--out", default=None)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args(argv)
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    with Pool(a.workers) as pool:
        got = pool.map(one, parts(a.clock))
    lines = [f"Window reading vs pipelined reading, each part on its clock (default {a.clock}), official + held-out scripts", ""]
    changed = [g for g in got if g[4]]
    for name, P, x, y, diff in got:
        tag = "CHANGED (" + ", ".join(diff) + ")" if diff else "same"
        lines.append(f"{name} | clock {P} | window: {'meets' if x['meets'] else 'misses'}, delay {x['delay']}, "
                     f"settle {x['settle_time']} | pipelined: {'meets' if y['meets'] else 'misses'}, delay {y['delay']}, "
                     f"settle {y['settle_time']} ({y['clean_judged']}) | {tag}")
        if "clocks" in x:
            lines.append(f"    clocks that work: window {_r(x['clocks'])} | pipelined {_r(y['clocks'])}")
    lines += ["", f"{len(changed)} of {len(got)} results change; {sum(g[2]['meets'] for g in got)} meet the window "
              f"reading, {sum(g[3]['meets'] for g in got)} the pipelined one"]
    text = "\n".join(lines)
    print(text)
    if a.out:
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        with open(a.out, "w") as fh:
            fh.write(text + "\n")
        with open(os.path.splitext(a.out)[0] + ".json", "w") as fh:
            json.dump([{"part": n, "clock": P, "window": {k: x.get(k) for k in ("checks", "meets", "delay", "settle_time", "clocks")},
                        "pipelined": {k: y.get(k) for k in ("checks", "meets", "delay", "settle_time", "clean_judged", "clocks")},
                        "changed": d} for n, P, x, y, d in got], fh, indent=1, default=str)


if __name__ == "__main__":
    main()
