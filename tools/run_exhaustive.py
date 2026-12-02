"""Run every graph with N nodes and weights 0..K through every protocol.

    python tools/run_exhaustive.py 3 2                 # N=3, K=2, all three rule sets, all cores
    python tools/run_exhaustive.py 3 2 --limit 2000    # only the first 2000 graphs (a speed check)

Writes results/n{N}k{K}/catalogue.json (machines grouped by behaviour, with examples) and summary.txt.
"""

import argparse
import json
import os
import sys
import time
from collections import Counter
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import experiments as X  # noqa: E402
from orbgraph import graphs  # noqa: E402
from orbgraph.sim import BASE_RULE_SETS, rule_set  # noqa: E402
from orbgraph.sim import rules as make_rules  # noqa: E402

RULE_SETS = {name: make_rules(*v) for name, v in BASE_RULE_SETS.items()}  # any name works with rule_set(),
# for example no-pushback-spill+leak4-one (a leak, see orbgraph/sim.py)


def work(args):
    W, codes, rules, not_test = args
    X.PROTOCOL["not_test"] = not_test  # a worker may start fresh (Windows), so it gets the setting here
    t = {}
    hits = []
    sig = Counter()
    rep = {}

    t0 = time.time()
    gi, node, res = X.single_input(W, rules)
    for r in range(len(gi)):
        parts = []
        for name in X.PROTOCOL["schedules"]:
            period, outs = res[name]
            s, d = X.describe_single(int(period[r]), outs[r])
            parts.append(s)
            if name == "steady" and s[0] == "cycle" and d["period"] >= 2 and d["orbs_per_period"] > 0:
                hits.append({"kind": "clock", "g": int(gi[r]), "inputs": {"In": int(node[r])}, **d})
        key = tuple(parts)
        sig[key] += 1
        rep.setdefault(key, (int(codes[gi[r]]), int(node[r])))
    t["single_input"] = time.time() - t0

    for name, fn in [("gates", X.gates), ("not", X.not_gate), ("power_signal", X.power_signal),
                     ("memory", X.memory), ("counter", X.counter)]:
        t0 = time.time()
        hits += fn(W, rules)
        t[name] = time.time() - t0
    for h in hits:
        g = h.pop("g")
        h["code"] = int(codes[g])
        h["graph"] = W[g].tolist()
    return hits, sig, rep, t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("N", type=int)
    ap.add_argument("K", type=int)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--rules", default=",".join(RULE_SETS))
    ap.add_argument("--out", default=None)
    ap.add_argument("--full", action="store_true", help="also write every single hit (large)")
    ap.add_argument("--not-test", choices=["quiet", "power"], default="quiet",
                    help="NOT's test: quiet (64 quiet ticks, no power; the default since 2026-11-30) or power (the old test)")
    a = ap.parse_args()
    X.PROTOCOL["not_test"] = a.not_test

    t0 = time.time()
    codes, W = graphs.all_canonical(a.N, a.K)
    t_enum = time.time() - t0
    if a.limit:
        codes, W = codes[: a.limit], W[: a.limit]
    print(f"N={a.N} K={a.K}: {graphs.count_all(a.N, a.K):,} matrices, {len(codes):,} after skipping "
          f"relabelled copies ({t_enum:.1f} s)", flush=True)

    out_dir = a.out or os.path.join("results", f"n{a.N}k{a.K}" + (f"-limit{a.limit}" if a.limit else ""))
    os.makedirs(out_dir, exist_ok=True)
    per = max(64, len(codes) // (a.workers * 8))
    machines, report = [], {}
    with Pool(a.workers) as pool:
        for rname in a.rules.split(","):
            rules = rule_set(rname)
            t1 = time.time()
            tasks = [(W[s : s + per], codes[s : s + per], rules, a.not_test) for s in range(0, len(codes), per)]
            sig, rep, times, found = Counter(), {}, Counter(), []
            for hits, s, r, t in pool.imap_unordered(work, tasks):
                for h in hits:
                    h["rules"] = rules
                found += hits
                sig.update(s)
                for k, v in r.items():
                    rep.setdefault(k, v)
                times.update(t)
            wall = time.time() - t1
            kinds = Counter(h["kind"] if h["kind"] != "gate" else "gate " + h["name"] for h in found)
            report[rname] = {"rules": rules, "wall_seconds": round(wall, 1),
                             "cpu_seconds": {k: round(v, 1) for k, v in times.items()},
                             "behaviour_classes": len(sig), "found": dict(sorted(kinds.items())),
                             "biggest_classes": [[_sig_text(k), n, rep[k]] for k, n in sig.most_common(8)]}
            machines += found
            print(f"  {rname}: {wall:.1f} s wall, {len(sig):,} behaviour classes, found {dict(kinds)}", flush=True)

    meta = {"N": a.N, "K": a.K, "exits": 1, "graphs": int(len(codes)), "enumerate_seconds": round(t_enum, 1),
            "protocol": X.PROTOCOL, "report": report}
    groups = group_machines(machines)
    meta["note"] = ("machines are grouped by what they do; each group keeps its count and its "
                    f"{EXAMPLES} smallest examples (fewest total weight). --full also writes every hit.")
    with open(os.path.join(out_dir, "catalogue.json"), "w") as f:
        f.write(json.dumps({"meta": meta}, indent=1)[:-2] + ',\n "groups": [\n' + ",\n".join(json.dumps(g, separators=(",", ":")) for g in groups) + "\n ]\n}\n")
    if a.full:
        with open(os.path.join(out_dir, "catalogue-full.json"), "w") as f:
            json.dump({"meta": meta, "machines": machines}, f, separators=(",", ":"))
    with open(os.path.join(out_dir, "summary.txt"), "w") as f:
        f.write(summary_text(meta, machines, groups))
    print("wrote", out_dir)


EXAMPLES = 3


def behaviour_key(m):
    """What a machine does, without which graph does it."""
    k = m["kind"]
    if k == "clock":
        return (k, tuple(X.min_rotation(m["pattern"])))
    if k == "counter":
        return (k, m["every"], m["pulse"], m["out_per_count"])
    if k == "gate":
        return (k, m["name"], m["pulse"])
    if k == "amplifier":
        return (k, m["gain"], m["pulse"], m["power_period"])
    if k in ("not", "memory"):
        return (k, m["pulse"])
    return (k,)


def group_machines(machines):
    groups = {}
    for m in machines:
        key = (json.dumps(m["rules"], sort_keys=True),) + behaviour_key(m)
        g = groups.setdefault(key, {"rules": m["rules"], "kind": m["kind"], "count": 0, "examples": []})
        g["count"] += 1
        ex = {k: v for k, v in m.items() if k != "rules"}
        g["examples"].append((sum(map(sum, m["graph"])), m["code"], ex))
        g["examples"].sort(key=lambda e: (e[0], e[1]))
        del g["examples"][EXAMPLES:]
    out = []
    for g in groups.values():
        ex = g["examples"]
        g["behaviour"] = {k: v for k, v in ex[0][2].items() if k not in ("graph", "code", "inputs")}
        g["examples"] = [{"graph": e[2]["graph"], "code": e[1], "inputs": e[2]["inputs"]} for e in ex]
        out.append(g)
    out.sort(key=lambda g: (json.dumps(g["rules"]), g["kind"], -g["count"]))
    return out


def _sig_text(key):
    names = list(X.PROTOCOL["schedules"])
    parts = []
    for n, s in zip(names, key):
        parts.append(f"{n}: " + (s[0] if s[0] != "cycle" else "cycle " + " ".join(map(str, s[1]))))
    return "; ".join(parts)


def summary_text(meta, machines, groups):
    L = [f"orb graph, exhaustive run: N={meta['N']} nodes, weights 0..{meta['K']}, one exit (the output)",
         f"{meta['graphs']:,} graphs after skipping relabelled copies. Protocol: {meta['protocol'].get('status', 'provisional')} (see catalogue meta).", ""]
    for rname, r in meta["report"].items():
        L.append(f"== rules {rname} {r['rules']}")
        L.append(f"   time: {r['wall_seconds']} s wall; cpu by protocol {r['cpu_seconds']}")
        L.append(f"   behaviour classes (single input, 5 schedules): {r['behaviour_classes']:,}")
        L.append("   hits (one graph with one choice of input nodes and pulse size) and distinct behaviours:")
        for k, n in r["found"].items():
            kind = k.split()[0]
            nb = sum(1 for g in groups if g["rules"] == r["rules"] and g["kind"] == kind
                     and (kind != "gate" or g["behaviour"]["name"] == k[5:]))
            L.append(f"   {k}: {n:,} hits, {nb:,} distinct behaviours")
        L.append("   biggest classes:")
        for text, n, (code, node) in r["biggest_classes"]:
            L.append(f"     {n:>7,}  {text}   (e.g. graph {code}, input node {node})")
        best = _examples(machines, r["rules"])
        if best:
            L.append("   smallest example of each kind (fewest total weight):")
            L += ["     " + line for line in best]
        L.append("")
    return "\n".join(L) + "\n"


def _examples(machines, rules):
    by = {}
    for m in machines:
        if m["rules"] != rules:
            continue
        key = m["kind"] if m["kind"] not in ("gate", "clock", "counter") else (
            f"gate {m['name']}" if m["kind"] == "gate" else
            f"clock period {m['period']}" if m["kind"] == "clock" else f"counter every {m['every']}")
        w = sum(map(sum, m["graph"]))
        if key not in by or w < by[key][0]:
            by[key] = (w, m)
    out = []
    for key in sorted(by):
        m = by[key][1]
        extra = {k: v for k, v in m.items() if k not in ("kind", "rules", "graph", "code", "name")}
        out.append(f"{key}: graph {m['graph']} {extra}")
    return out


if __name__ == "__main__":
    main()
