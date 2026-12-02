"""The evolutionary search, from the command line.

    python tools/run_evolve.py OR --N 4 --runs 3                 # quick check: it should find ORs
    python tools/run_evolve.py AND,NOT,memory --N 5,6 --runs 4   # the real targets
    python tools/run_evolve.py AND --N 6 --K 3 --pop 1024 --gens 1000 --runs 20 --rules pushback
    python tools/run_evolve.py AND --N 6 --pop 16384 --gpu      # score on the graphics card

Each run starts from fresh random graphs (seed = --seed + run number) and stops at the first
generation that holds a perfect graph, or after --gens generations. Writes
results/evolve-<tag>/hits.json (every hit with its rules, protocol and settings) and summary.txt.
"""

import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import evolve as E  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402
from orbgraph import experiments as X  # noqa: E402
from orbgraph.sim import BASE_RULE_SETS, can_ever_pass, rule_set  # noqa: E402
from orbgraph.sim import rules as make_rules  # noqa: E402

RULE_SETS = {name: make_rules(*v) for name, v in BASE_RULE_SETS.items()}  # any name works with rule_set(),
# for example no-pushback-spill+leak4-one (a leak, see orbgraph/sim.py)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", help="comma list from: " + ", ".join(E.TARGETS))
    ap.add_argument("--N", default="5", help="node counts, comma list")
    ap.add_argument("--K", type=int, default=2, help="largest weight")
    ap.add_argument("--rules", default=",".join(RULE_SETS))
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--pop", type=int, default=512)
    ap.add_argument("--gens", type=int, default=300)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--gpu", action="store_true", help="score on the graphics card (same scores, orbgraph/gpu.py)")
    ap.add_argument("--boot", type=int, default=None,
                    help="quiet ticks before every script (default: the protocol's boot, 64; 0 repeats results from before 2026-11-26)")
    ap.add_argument("--not-test", choices=["quiet", "power"], default="quiet",
                    help="NOT's test: quiet (64 quiet ticks, no power; the default since 2026-11-30) or power (the old test)")
    a = ap.parse_args()
    X.PROTOCOL["not_test"] = a.not_test
    a.boot = E.boot_of(a.boot)

    targets = a.targets.split(",")
    Ns = [int(n) for n in a.N.split(",")]
    log = None if a.quiet else print
    hits, report = [], []
    t_all = time.time()
    for target in targets:
        for N in Ns:
            for rname in a.rules.split(","):
                r = rule_set(rname)
                if not can_ever_pass(target, r):
                    print(f"skipping {target} on {rname}: impossible on these rules (see results/block-hand/REPORT.md)")
                    continue
                found_runs, scored, best, top = 0, 0, [], None
                t0 = time.time()
                for run in range(a.runs):
                    if log:
                        log(f"{target}, N={N}, K={a.K}, {rname}, run {run}")
                    out = E.evolve(target, r, N, a.K, pop=a.pop, gens=a.gens, seed=a.seed + run, log=log, gpu=a.gpu, boot=a.boot)
                    scored += out["scored"]
                    best.append(round(max(out["best_curve"]), 3))
                    if top is None or out["best"]["score"] > top["score"]:
                        top = dict(out["best"], run=run)
                    if out["hits"]:
                        found_runs += 1
                    for h in out["hits"]:
                        h.update(rules=r, rule_set=rname, run=run, seed=a.seed + run)
                    hits += out["hits"]
                el = time.time() - t0
                line = {"target": target, "N": N, "K": a.K, "rules": rname, "runs": a.runs,
                        "runs_with_a_hit": found_runs, "best_per_run": best, "graphs_scored": scored,
                        "seconds": round(el, 1), "us_per_graph": round(el / max(scored, 1) * 1e6, 1), "closest": top}
                report.append(line)
                print(f"== {target} N={N} {rname}: hit in {found_runs}/{a.runs} runs, best {best}, "
                      f"{scored:,} graphs in {el:.0f} s", flush=True)

    tag = a.out or os.path.join("results", f"evolve-{'-'.join(t.replace(' ', '') for t in targets)}-n{a.N.replace(',', '')}k{a.K}")
    os.makedirs(tag, exist_ok=True)
    meta = {"settings": vars(a), "protocol": dict(X.PROTOCOL, boot=a.boot), "held_out": E.HELD_OUT, "report": report,
            "seconds": round(time.time() - t_all, 1)}
    with open(os.path.join(tag, "hits.json"), "w") as f:
        json.dump({"meta": F.stamp(meta), "hits": hits}, f, indent=1)
    with open(os.path.join(tag, "summary.txt"), "w") as f:
        f.write(f"Evolutionary search, {time.strftime('%Y-%m-%d')}: {vars(a)}\n\n")
        for line in report:
            f.write(f"{line['target']:12s} N={line['N']} {line['rules']:18s} hit in {line['runs_with_a_hit']}/"
                    f"{line['runs']} runs, best scores {line['best_per_run']}, {line['graphs_scored']:,} graphs, "
                    f"{line['seconds']} s ({line['us_per_graph']} us/graph)\n")
        f.write("\nClosest graph per search where nothing passed (right answers per kind of moment):\n")
        for line in report:
            if line["runs_with_a_hit"]:
                continue
            c = line["closest"]
            f.write(f"\n{line['target']} N={line['N']} {line['rules']}: score {c['score']:.3f}, pulse {c['pulse']}\n")
            for name, (ok, n) in c["groups"].items():
                f.write(f"  {name}: {ok}/{n}\n")
            for i, row in enumerate(c["weights"]):
                f.write(f"  node {i}: to nodes {row[:-1]}, to exit {row[-1]}\n")
        f.write("\nHits (pruned to the smallest weights that still pass):\n")
        for h in hits:
            f.write(f"\n{h['target']} N={h['N']} {h['rule_set']} pulse {h['pulse']} inputs {h['inputs']} "
                    f"official={h['exact_official']} held_out={h['exact_held_out']}\n")
            for i, row in enumerate(h["weights"]):
                f.write(f"  node {i}: to nodes {row[:-1]}, to exit {row[-1]}\n")
    print(f"wrote {tag}/")


if __name__ == "__main__":
    main()
