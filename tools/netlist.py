"""The composer: a gate netlist becomes one orb graph (docs/compiler.md, "The composer spec").

    python tools/netlist.py examples/full-adder.net                 # compile and check, print the costs
    python tools/netlist.py examples/full-adder.net --out part.json  # also save the compiled part
    python tools/netlist.py --random 20 --seed 1                     # compile and check 20 random circuits

Every gate becomes its library 1.0 part, every signal used k times gets k - 1 gain-2 splitters in a
balanced tree, and every wire gets the delay the align rule asks for: all paths into a merge point land
on the same tick, as early as possible (a NOT's input on a clock tick). Wiring is `compose.compose`, the
standard's wiring rule, so nothing here is a rule of its own. `check_compiled` plays the compiled graph
on the clock and judges it against the netlist's own truth table.
"""

import argparse
import copy
import os
import sys

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from orbgraph import standard as S  # noqa: E402
from orbgraph import experiments as E  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402
from orbgraph import netlist as NL  # noqa: E402
import compose as C  # noqa: E402

# library 1.0 (parts/library.json): the part each gate compiles to, and where it is stored
LIBRARY = {
    "AND": ("parts/hand-built.json", "AND by refusal (hand)"),
    "OR": ("parts/hand-built.json", "OR by refusal (Kayra's design)"),
    "XOR": ("parts/derived.json", "XOR grow-wells-boot/xor-on #6, scaled x3"),
    "ANDNOT": ("parts/composed.json", "composed A AND NOT B: (A XOR B) AND A, refill buffer, AND by refusal"),
    "SPLIT": ("parts/hand-built.json", "gain-2 buffer, circulating refill (hand)"),
}
NOT_FAMILY = ("parts/not-family.json", "NOT grow-not-quiet #4, output port, node 0 and port sized to m = 3 (hand), "
              "well matched to P = {P}")
# each part's fixed delay d (its card, results/part-check/library.txt): it fires d ticks after its inputs land
DELAY = {"AND": 2, "OR": 2, "XOR": 1, "ANDNOT": 3, "NOT": 1, "SPLIT": 0, "RELAY": 0}


def library(P):
    """{kind: part} for clock P, read from the part files (NOT: the family member matched to P)."""
    out = {}
    for kind, (path, name) in LIBRARY.items():
        out[kind] = next(h for h in F.load(os.path.join(ROOT, path))["hits"] if h["name"] == name)
    path, name = NOT_FAMILY
    out["NOT"] = next(h for h in F.load(os.path.join(ROOT, path))["hits"] if h["name"] == name.format(P=P))
    rules = out["AND"]["rules"]
    assert all(h["rules"] == rules for h in out.values()), "library parts on different rules"
    out["RELAY"] = C.relay(S.LIBRARY_M, rules)
    return out


def nodes_of(lib):
    return {k: int(h["N"]) for k, h in lib.items()}


class _Plan:
    """The parts, wires and tick bookkeeping of one compilation."""

    def __init__(self, w0):
        self.w0 = w0
        self.parts, self.kinds, self.wires = {}, {}, []
        self.inputs = {}  # netlist input -> (part, input name)

    def add(self, name, kind):
        self.parts[name] = None
        self.kinds[name] = kind
        return name


def _tree(plan, sig, k, base, root_feed):
    """A balanced tree of k - 1 splitters for signal `sig`. `root_feed` is the (part, exit, fire tick)
    the root's input wire comes from, or None when the root is a composed input (it lands at `base`).
    Returns the k leaves as (part, exit, fire tick), shallowest first."""
    count = [0]

    def build(size, lands, feed):
        name = plan.add(f"split_{sig}_{count[0]}", "SPLIT")
        count[0] += 1
        if feed is None:
            plan.inputs[sig] = (name, "A")
        else:
            plan.wires.append((feed[0], feed[1], name, "A", lands - feed[2]))
        fire = lands + DELAY["SPLIT"]
        leaves = []
        for e, part_size in enumerate((size - size // 2, size // 2)):
            if part_size == 1:
                leaves.append((name, e, fire))
            else:
                leaves += build(part_size, fire + plan.w0, (name, e, fire))
        return leaves

    lands = base if root_feed is None else root_feed[2] + plan.w0
    return sorted(build(k, lands, root_feed), key=lambda x: x[2])


def compile_netlist(net, w0=1):
    """The netlist as one composed part. Returns (part, info): info has the predicted delay "D", every
    gate's landing tick, the node count "N", and the counts the cost formula uses."""
    P = net["clock"]
    lib = library(P)
    plan = _Plan(w0)
    by_out = {g[0]: g for g in net["gates"]}
    uses = {s: [] for s in list(net["inputs"]) + [g[0] for g in net["gates"]]}
    for out, g, ins, _ in net["gates"]:
        for j, s in enumerate(ins):
            uses[s].append(("gate", out, "AB"[j]))
    for j, o in enumerate(net["outputs"]):
        uses[o].append(("out", j, None))
    for out, g, _, _ in net["gates"]:
        plan.add(f"g_{out}", g)
    feeds = {}  # use -> (part, exit, fire tick) or "input" (lands straight on the consumer at tick 0)
    fire = {}  # gate output -> tick its part fires
    land = {}  # gate output -> tick its inputs land

    def give_feeds(sig, src):
        k = len(uses[sig])
        if k == 1:
            feeds[uses[sig][0]] = "input" if src is None else src
        else:
            leaves = _tree(plan, sig, k, 0, src)
            for u, leaf in zip(uses[sig], leaves):
                feeds[u] = leaf

    for i in net["inputs"]:
        give_feeds(i, None)

    def earliest(use):
        f = feeds[use]
        return 0 if f == "input" else f[2] + w0

    for s in net["order"]:
        out, g, ins, _ = by_out[s]
        my = [u for u in [("gate", out, "AB"[j]) for j in range(len(ins))]]
        L = max(earliest(u) for u in my)
        if g == "NOT":
            L = -(-L // P) * P
        land[out], fire[out] = L, L + DELAY[g]
        for u in my:
            _wire_in(plan, net, feeds[u], f"g_{out}", u[2], L, w0, sig=ins["AB".index(u[2])])
        give_feeds(out, (f"g_{out}", 0, fire[out]))
    # outputs: one fixed delay D for all of them
    outs = [("out", j, None) for j in range(len(net["outputs"]))]
    direct = {}
    for u in outs:
        f = feeds[u]
        direct[u] = f != "input" and plan.kinds[f[0]] != "SPLIT"  # a gate's own exit, used once
    tick = {u: (feeds[u][2] if direct[u] else earliest(u)) for u in outs}
    D = max(tick.values())
    exits = []
    for u in outs:
        o = net["outputs"][u[1]]
        if direct[u] and tick[u] == D:
            exits.append((feeds[u][0], feeds[u][1]))
            continue
        r = plan.add(f"out_{o}", "RELAY")
        _wire_in(plan, net, feeds[u], r, "A", D, w0, sig=o)
        exits.append((r, 0))
    parts = {}
    for name, kind in plan.kinds.items():
        parts[name] = copy.deepcopy(lib[kind])
    rules = lib["AND"]["rules"]
    h = C.compose(parts, plan.wires, {i: plan.inputs[i] for i in net["inputs"]}, list(net["outputs"]),
                  "netlist", S.LIBRARY_M, rules, f"compiled: {net['name']}", exits=exits)
    h["compiled_from"] = NL.write(net)
    h["clock"] = P
    kinds = {}
    for k in plan.kinds.values():
        kinds[k] = kinds.get(k, 0) + 1
    info = {"D": D, "N": h["N"], "land": land, "fire": fire, "kinds": kinds, "w0": w0, "clock": P,
            "splitters": kinds.get("SPLIT", 0), "relays": kinds.get("RELAY", 0),
            "uses": {s: len(u) for s, u in uses.items()}}
    return h, info


def _wire_in(plan, net, feed, part, inp, lands, w0, sig):
    """Bring a signal to (part, inp) landing at tick `lands`. A composed input that must land later than
    tick 0 lands on a relay first, and the relay's wire carries the delay."""
    if feed == "input":
        if lands == 0:
            plan.inputs[sig] = (part, inp)
            return
        r = plan.add(f"in_{sig}", "RELAY")
        plan.inputs[sig] = (r, "A")
        feed = (r, 0, 0)
    d = lands - feed[2]
    assert d >= w0, (sig, part, d)
    plan.wires.append((feed[0], feed[1], part, inp, d))


def predicted_nodes(net, info, lib_nodes):
    """The node-count formula (docs/compiler.md, "Costs"): the gates' parts, two nodes per splitter
    (a signal used k times needs k - 1), one per relay."""
    gates = sum(lib_nodes[g] for _, g, _, _ in net["gates"])
    splitters = sum(k - 1 for k in info["uses"].values() if k > 1)
    return gates + lib_nodes["SPLIT"] * splitters + lib_nodes["RELAY"] * info["relays"]


def predicted_relays(net, info):
    """Relays by the rules alone: an input used once whose landing tick isn't 0, and an output that
    isn't a gate's own exit (used once) firing at D."""
    n = 0
    by_out = {g[0]: g for g in net["gates"]}
    for i in net["inputs"]:
        if info["uses"][i] == 1:
            use_gate = [g for g in net["gates"] if i in g[2]]
            if use_gate:
                n += info["land"][use_gate[0][0]] != 0
            else:  # the input goes straight to an output
                n += info["D"] != 0
    for o in net["outputs"]:
        if o in by_out and info["uses"][o] == 1 and info["fire"][o] == info["D"]:
            continue
        n += 1
    return n


def check_compiled(h, net, info, events=None, n_events=60, seed=0, boot=None):
    """Play the compiled part on the clock and judge it by the netlist's truth table. Every clock period
    is an event: a set of inputs (maybe none) gets m orbs each. Checks: every output right at exactly D
    after its event with exactly m orbs (0 when off), nothing out at any other tick, every part inside
    settles within P (the pipelined reading's clean), no sink leaves its state, outputs drain.
    Returns a dict of counts and "meets"."""
    P, D, m = info["clock"], info["D"], int(h["pulse"])
    rng = np.random.default_rng(seed)
    n_in = len(net["inputs"])
    if events is None:  # every combination once, then random ones
        combos = list(range(2 ** n_in))
        events = [combos[i] for i in rng.permutation(len(combos))]
        events += [int(rng.integers(2 ** n_in)) for _ in range(n_events)]
    M = S.graph_of(h)
    N, Ex = M.shape[0], S.exits_of(h)
    warm = S.clock_boot(E.PROTOCOL["boot"] if boot is None else boot, P)
    booted = S.boot_part(M, h["rules"], warm, Ex, S.waste_sinks_of(h), S.busy_sinks_of(h))
    real = booted.take(np.array([0]))
    twin = booted.take(np.array([0]))
    groups = S.part_groups(h) or {"whole": list(range(N))}
    run_now = {g: 0 for g in groups}
    longest = {g: 0 for g in groups}
    never = 0
    ins = [h["inputs"][i] for i in net["inputs"]]
    want = {}
    # the quiet boot periods are events too (no inputs): their answers come out at D - P, D - 2P, ... when
    # D >= P (a NOT inside answers an empty period like any other)
    zero = NL.outputs_of(net, {i: 0 for i in net["inputs"]})
    for t0 in range(D % P, D, P):
        for e, bit in enumerate(zero):
            want[(t0, e)] = m * bit
    for k, ev in enumerate(events):
        vals = {i: (ev >> j) & 1 for j, i in enumerate(net["inputs"])}
        for e, bit in enumerate(NL.outputs_of(net, vals)):
            want[(k * P + D, e)] = m * bit
    T = len(events) * P + D + 2 * P
    for t0 in range(len(events) * P + D, T, P):  # and so are the quiet periods after the last event
        for e, bit in enumerate(zero):
            want[(t0, e)] = m * bit
    wrong = stray = 0
    stray_ticks = []
    for t in range(T):
        x = None
        if t % P == 0 and t // P < len(events):
            ev = events[t // P]
            x = np.zeros((1, N), np.int64)
            for j, node in enumerate(ins):
                if (ev >> j) & 1:
                    x[0, node] += m
        out = real.step(x)[0]
        twin.step()
        for e in range(Ex):
            v = int(out[e])
            if (t, e) in want:
                wrong += v != want[(t, e)]
            elif v:
                stray += 1
                stray_ticks.append((t, e, v))
        for g, nodes in groups.items():
            if (S._part_state(real, nodes) == S._part_state(twin, nodes)).all():
                run_now[g] = 0
            else:
                run_now[g] += 1
                longest[g] = max(longest[g], run_now[g])
    for g in groups:
        never += run_now[g] > 0
    real.check_books()
    twin.check_books()
    settle = max(longest.values()) + 1 if any(longest.values()) else 0
    filled = int(booted.filled[0] + real.filled[0] + twin.filled[0])
    res = {"events": len(events), "answers": len(want), "wrong": wrong, "stray": stray, "settle": settle,
           "never_settled": never, "sink_filled": filled, "bounce_outputs": len(S.bounce_outputs(h)),
           "clock": P, "D": D, "stray_ticks": stray_ticks[:10]}
    res["meets"] = (wrong == 0 and stray == 0 and never == 0 and settle <= P and filled == 0
                    and res["bounce_outputs"] == 0)
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("netlist", nargs="?")
    ap.add_argument("--out")
    ap.add_argument("--random", type=int, default=0)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--w0", type=int, default=1)
    a = ap.parse_args()
    if a.netlist:
        net = NL.parse(open(a.netlist).read())
        nets = [net]
    else:
        rng = np.random.default_rng(a.seed)
        nets = []
        for _ in range(a.random):
            n_in = int(rng.integers(1, 5))
            nets.append(NL.random_netlist(rng, n_in, int(rng.integers(n_in, 9)), int(rng.integers(1, 4))))
    lib_nodes = None
    for net in nets:
        h, info = compile_netlist(net, w0=a.w0)
        lib_nodes = lib_nodes or nodes_of(library(net["clock"]))
        res = check_compiled(h, net, info, seed=a.seed)
        print(f"{net['name']}: {len(net['inputs'])} inputs, {len(net['gates'])} gates -> {h['N']} nodes "
              f"(formula {predicted_nodes(net, info, lib_nodes)}), delay {info['D']}, settle {res['settle']}, "
              f"{'meets' if res['meets'] else 'FAILS'} ({res['wrong']} wrong, {res['stray']} stray)")
        if a.out:
            with open(a.out, "w") as fh:
                import json
                json.dump({"meta": {"format": F.FORMAT, "about": "compiled by tools/netlist.py"}, "hits": [h]}, fh, indent=1)


if __name__ == "__main__":
    main()
