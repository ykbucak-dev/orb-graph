"""The compiled search: list graphs with the meaningful skips, then test gates, NOT and memory.

    python tools/run_fast.py 4 2 --sample 200000        # a random sample, to measure (seconds)
    python tools/run_fast.py 4 2 --rules pushback       # every 4-node graph, one rule set (hours)
    python tools/run_fast.py 4 2 --part 0/8             # one eighth of the graphs (to split a long run)

Writes results/fast-n{N}k{K}[-...]/hits.json (every hit, with its rules) and summary.txt.
ORs are not looked for unless --or is given: they pass every script, so confirming them is
the slowest part, and 3-node graphs already have plenty.
"""

import argparse
import json
import os
import sys
import time
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import experiments as X  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402
from orbgraph import fastenum, fasttest  # noqa: E402
from orbgraph.sim import BASE_RULE_SETS, rule_set  # noqa: E402
from orbgraph.sim import rules as make_rules  # noqa: E402

RULE_SETS = {name: make_rules(*v) for name, v in BASE_RULE_SETS.items()}  # any name works with rule_set(),
# for example no-pushback-spill+leak4-one (a leak, see orbgraph/sim.py)
KINDS = {"gate": fasttest.GATE, "not": fasttest.NOT, "memory": fasttest.MEMORY}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("N", type=int)
    ap.add_argument("K", type=int)
    ap.add_argument("--rules", default=",".join(RULE_SETS))
    ap.add_argument("--kinds", default=",".join(KINDS))
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--part", default=None, help="i/n: only the i-th of n equal parts")
    ap.add_argument("--or", dest="want_or", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--not-test", choices=["quiet", "power"], default="quiet",
                    help="NOT's test: quiet (64 quiet ticks, no power; the default since 2026-11-30) or power (the old test)")
    a = ap.parse_args()
    X.PROTOCOL["not_test"] = a.not_test

    t0 = time.time()
    codes = fastenum.scan(a.N, a.K)
    t_list = time.time() - t0
    total = len(codes)
    tag = f"fast-n{a.N}k{a.K}"
    if a.part:
        i, n = map(int, a.part.split("/"))
        codes = np.array_split(codes, n)[i]
        tag += f"-part{i}of{n}"
    if a.sample:
        codes = np.sort(np.random.default_rng(a.seed).choice(codes, min(a.sample, len(codes)), replace=False))
        tag += f"-sample{len(codes)}"
    print(f"N={a.N} K={a.K}: {total:,} graphs kept ({t_list:.0f} s to list); testing {len(codes):,}", flush=True)

    skip = () if a.want_or else ("OR",)
    hits, report = [], {}
    for rname in a.rules.split(","):
        r = rule_set(rname)
        for kname in a.kinds.split(","):
            t1 = time.time()
            found, _ = fasttest.test_codes(codes, a.N, a.K, r, KINDS[kname], skip=skip)
            for h in found:
                h["rules"] = r
            hits += found
            el = time.time() - t1
            counts = dict(Counter(h.get("name", h["kind"]) for h in found))
            report[f"{rname} {kname}"] = {"seconds": round(el, 1), "found": counts}
            print(f"  {rname} {kname}: {el:.0f} s, found {counts or 'nothing'}", flush=True)

    out = a.out or os.path.join("results", tag)
    os.makedirs(out, exist_ok=True)
    meta = {"N": a.N, "K": a.K, "graphs_kept": total, "tested": int(len(codes)), "sample": a.sample,
            "part": a.part, "skipped_labels": list(skip), "list_seconds": round(t_list, 1),
            "skips": "canonical, connected, some node gives to the exit, at most one threshold-0 node; "
                     "per test: every node reachable from the inputs, inputs into nodes with threshold > 0",
            "protocol": X.PROTOCOL, "report": report}
    with open(os.path.join(out, "hits.json"), "w") as f:
        json.dump({"meta": F.stamp(meta), "hits": hits}, f, indent=1)
    with open(os.path.join(out, "summary.txt"), "w") as f:
        f.write(f"orb graph, compiled search: N={a.N}, weights 0..{a.K}, {total:,} graphs kept, "
                f"{len(codes):,} tested{' (random sample)' if a.sample else ''}\n")
        f.write(f"Not looked for: {', '.join(skip) or 'nothing'}\n\n")
        for k, v in report.items():
            f.write(f"{k}: {v['seconds']} s, found {v['found'] or 'nothing'}\n")
        f.write("\nExamples (first 20):\n")
        for h in hits[:20]:
            W = fastenum_decode(h["code"], a.N, a.K)
            f.write(f"  {h.get('name', h['kind'])} {h['rules']} inputs {h['inputs']} pulse {h['pulse']} graph {W}\n")
    print("wrote", out)


def fastenum_decode(code, N, K):
    from orbgraph import graphs
    return graphs.decode([code], N, K)[0].tolist()


if __name__ == "__main__":
    main()
