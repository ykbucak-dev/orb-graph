"""Wire parts into one graph, and build the composed OR (Kayra, 2026-11-30, roadmap step 3: the first
composition test).

    python tools/compose.py                 # writes parts/composed.json
    python tools/check_parts.py parts/composed.json --clock 12 --out results/composed/or.txt
    python tools/compose.py --delays        # the OR with edge delays, four variants: results/composed/or-delays.txt

**Wiring** (the standard's wiring rule): every part keeps its nodes, edges, rears and wells, side by
side in one graph. A wire takes one exit of a part to an input node of another: every edge into that
exit becomes an edge into the input node, with the same weight and a **drain** rear, so anything the
next part refuses drains instead of bouncing back. Exits that aren't wired become the composed part's
exits, in order. Nothing else changes: no rule of its own, the same file format as every part.
A wire costs one tick (an exit counts the tick the orbs leave; the next part gets them the tick
after), so a composed part's delay is the sum of its parts' delays plus one per wire on the path.

**The composed OR**: XOR and AND never answer in the same clock period (XOR answers A alone or B
alone, AND answers A and B together), so both answers into one output port of room m give exactly m
for A, B or both, which a plain OR of two wires can't (it gives 2m for both).
- A and B each go into a gain-2 buffer cut into 3 + 3 (parts/fanout.json): one copy to XOR, one to AND;
- XOR is the library's (delay 1), AND the first ready AND from the search hook (delay 2,
  results/grow-standard-small hit 15), so XOR's answer goes through one relay node (room m) to pad it
  to AND's delay;
- the relay and AND go into one port node of room m, which gives m to the exit.
"""

import copy
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import standard as S  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402

DRAIN = -2


def _rear_code(r, off):
    """A part's rear code moved by `off` nodes: 0 (sender), -1 (exit), -2 (drain) stay; node k (k + 1) moves."""
    return r + off if r > 0 else r


def compose(parts, wires, inputs, outputs, target, pulse, rules, name, exits=None):
    """One graph from `parts` (a dict name -> part, in order) and `wires`, a list of
    (part, exit, part, input name[, delay]): a wire's delay is 1 (one tick) unless given. `inputs` maps the composed part's input names to (part, input name).
    `outputs` names the target of each exit that isn't wired, in order. `exits` (2026-12-02, for parts
    with several exits) says which (part, exit) becomes each exit of the composed part, in order: it must
    name every unwired exit once. Without it the unwired exits come in part order, then exit order, which
    is easy to get wrong once a part has two exits. Returns the composed part, with "nodes" naming every
    node "part.node" and "composed_of" recording the parts, wires and exits."""
    names = list(parts)
    off, N = {}, 0
    for p in names:
        off[p] = N
        N += parts[p]["N"]
    free = [(p, e) for p in names for e in range(S.exits_of(parts[p]))
            if not any(w[0] == p and w[1] == e for w in wires)]
    if exits is not None:
        exits = [tuple(x) for x in exits]
        if sorted(exits) != sorted(free) or len(set(exits)) != len(exits):
            raise ValueError(f"exits must name every unwired exit once: unwired {free}, named {exits}")
        free = exits
    E = len(free)
    if len(outputs) != E:  # every exit left unwired becomes an exit of the composed part, in part order
        raise ValueError(f"{E} exits are left unwired ({free}), but outputs names {len(outputs)}: {outputs}")
    for w in wires:
        p, e, q, inp = w[:4]
        if not 0 <= e < S.exits_of(parts[p]):
            raise ValueError(f"wire {w}: {p} has no exit {e}")
        if inp not in parts[q]["inputs"]:
            raise ValueError(f"wire {w}: {q} has no input {inp!r}")
    W = np.zeros((N, N + E), np.int64)
    D = np.ones((N, N + E), np.int64)  # edge delays: 1 (the old edge) unless a part or a wire says otherwise
    R = np.zeros((N, N), np.int64)
    wells = np.zeros((N, 2), np.int64)
    exit_to = {}  # (part, exit) -> ("node", composed node) or ("exit", composed exit)
    wire_delay = {}  # (part, exit) -> the wire's delay (1 = a plain wire, one tick)
    for w in wires:
        p, e, q, inp = w[:4]
        exit_to[(p, e)] = ("node", off[q] + parts[q]["inputs"][inp])
        wire_delay[(p, e)] = w[4] if len(w) > 4 else 1
    for k, (p, e) in enumerate(free):
        exit_to[(p, e)] = ("exit", k)
    for p in names:
        h, o = parts[p], off[p]
        n = h["N"]
        Wp = np.array(h["weights"], np.int64)
        Rp = np.array(h.get("rears", np.zeros((n, n), np.int64)), np.int64)
        W[o:o + n, o:o + n] = Wp[:, :n]
        Dp = np.array(h["delays"], np.int64) if "delays" in h else np.ones_like(Wp)
        D[o:o + n, o:o + n] = Dp[:, :n]
        R[o:o + n, o:o + n] = np.vectorize(lambda r: _rear_code(int(r), o))(Rp) if n else Rp
        for e in range(Wp.shape[1] - n):
            kind, to = exit_to[(p, e)]
            for i in range(n):
                if Wp[i, n + e]:
                    if kind == "exit":
                        W[o + i, N + to] += Wp[i, n + e]
                        D[o + i, N + to] = Dp[i, n + e]
                    else:
                        if W[o + i, to]:
                            raise ValueError(f"{p} node {i} already has an edge to node {to}")
                        W[o + i, to] = Wp[i, n + e]
                        R[o + i, to] = DRAIN
                        D[o + i, to] = wire_delay[(p, e)]
        if "wells" in h:
            wells[o:o + n] = np.array(h["wells"], np.int64)
    out = {"target": target, "N": int(N), "pulse": int(pulse), "weights": W.tolist(), "rears": R.tolist(),
           "wells": wells.tolist(), "inputs": {k: off[p] + parts[p]["inputs"][i] for k, (p, i) in inputs.items()},
           "rules": rules, "rule_set": parts[names[0]].get("rule_set"), "not_test": None,
           "nodes": [f"{p}.{i}" for p in names for i in range(parts[p]["N"])],
           "composed_of": {"parts": {p: parts[p].get("name", p) for p in names},
                           "wires": [list(w) for w in wires], "exits": [list(x) for x in free]},
           "origin": "composed", "name": name}
    if E > 1:
        out["outputs"] = list(outputs)
    if (D != 1).any():  # only graphs that use edge delays carry them, so older composed parts stay as they were
        out["delays"] = D.tolist()
    out.pop("not_test")
    return first_inputs(out)


def first_inputs(h):
    """The same part with its nodes reordered so input k is node k (the tests feed input k into node k)."""
    N = h["N"]
    ins = list(h["inputs"].values())
    order = ins + [i for i in range(N) if i not in ins]
    new = {old: k for k, old in enumerate(order)}
    W = np.array(h["weights"], np.int64)
    R = np.array(h["rears"], np.int64)
    W2 = np.concatenate([W[order][:, order], W[order][:, N:]], axis=1)
    R2 = R[order][:, order]
    R2 = np.where(R2 > 0, np.vectorize(lambda r: new[r - 1] + 1)(np.maximum(R2, 1)), R2)
    out = dict(h, weights=W2.tolist(), rears=R2.tolist(), wells=np.array(h["wells"])[order].tolist(),
               inputs={k: new[v] for k, v in h["inputs"].items()}, nodes=[h["nodes"][i] for i in order])
    if "delays" in h:
        Dd = np.array(h["delays"], np.int64)
        out["delays"] = np.concatenate([Dd[order][:, order], Dd[order][:, N:]], axis=1).tolist()
    return out


def relay(m, rules):
    """One node of room m that passes m to its exit: one tick of delay (the input is node 0)."""
    return {"target": "copy", "N": 1, "pulse": m, "weights": [[0, m]], "rears": [[0]], "wells": [[0, 0]],
            "inputs": {"A": 0}, "rules": rules, "name": "relay (room m)"}


def port(m, rules):
    """An output port: one node of room m with two input edges' worth of wiring (A and B both land on it)."""
    return {"target": "copy", "N": 1, "pulse": m, "weights": [[0, m]], "rears": [[0]], "wells": [[0, 0]],
            "inputs": {"A": 0, "B": 0}, "rules": rules, "name": "output port (room m)"}


def chain_parts():
    """Single-input library parts for chains, each as {"part", "delay", "inverts"}: XOR and the library
    A AND NOT B with B never wired (both copy A), a relay, and the library NOT made for P = 12."""
    lib = {h["name"]: h for h in F.load("parts/derived.json")["hits"]}
    fam = {h["name"]: h for h in F.load("parts/not-family.json")["hits"]}
    xor = dict(lib["XOR grow-wells-boot/xor-on #6, scaled x3"], target="copy", inputs={"A": 0})
    anb = dict(lib["A AND NOT B grow-wells-small/on #2, output port, scaled x3"], target="copy", inputs={"A": 0})
    not12 = next(h for n, h in fam.items() if n.endswith("well matched to P = 12"))
    rules = xor["rules"]
    return {"xor": {"part": xor, "delay": 1, "inverts": False},
            "anb": {"part": anb, "delay": 2, "inverts": False},
            "relay": {"part": relay(S.LIBRARY_M, rules), "delay": 0, "inverts": False},
            "not": {"part": dict(not12, inputs={"A": 0}), "delay": 1, "inverts": True}}


def chain(kinds, lib=None):
    """The parts named in `kinds` (keys of chain_parts) wired one after another, A to A. The target is
    copy, or NOT when the chain holds an odd number of NOTs. Returns (part, expected delay: the parts'
    delays added up plus one tick per wire)."""
    lib = lib or chain_parts()
    parts = {f"{k}{i}": copy.deepcopy(lib[k]["part"]) for i, k in enumerate(kinds)}
    names = list(parts)
    wires = [(names[i], 0, names[i + 1], "A") for i in range(len(names) - 1)]
    inverts = sum(lib[k]["inverts"] for k in kinds) % 2 == 1
    target = "NOT" if inverts else "copy"
    rules = lib["xor"]["part"]["rules"]
    c = compose(parts, wires, {"A": (names[0], "A")}, [target], target, S.LIBRARY_M, rules,
                "chain: " + " -> ".join(kinds))
    if target == "NOT":
        c["not_test"] = "quiet"
    return c, sum(lib[k]["delay"] for k in kinds) + len(kinds) - 1


def find(path, name=None, key="hits", n=None):
    hits = F.load(path)[key]
    if n is not None:
        return hits[n]
    return next(h for h in hits if h.get("name") == name)


def composed_or():
    m = S.LIBRARY_M
    buf = find("parts/fanout.json", "gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3")
    xor = find("parts/derived.json", "XOR grow-wells-boot/xor-on #6, scaled x3")
    hit = find("results/grow-standard-small/hits.json", n=15)
    assert hit["target"] == "AND" and hit["standard"]["ready_to_chain"]
    and_ = dict(hit["standard"]["library_part"], target="AND", inputs=hit["inputs"], rules=hit["rules"],
                rule_set=hit["rule_set"])
    rules = xor["rules"]
    assert buf["rules"] == rules == and_["rules"]
    parts = {"bufA": copy.deepcopy(buf), "bufB": copy.deepcopy(buf), "xor": xor, "and": and_,
             "pad": relay(m, rules), "port": port(m, rules)}
    wires = [("bufA", 0, "xor", "A"), ("bufA", 1, "and", "A"),
             ("bufB", 0, "xor", "B"), ("bufB", 1, "and", "B"),
             ("xor", 0, "pad", "A"), ("pad", 0, "port", "A"), ("and", 0, "port", "B")]
    c = compose(parts, wires, {"A": ("bufA", "A"), "B": ("bufB", "A")}, ["OR"], "OR", m, rules,
                "composed OR: XOR + AND into one port (buffers on A and B, XOR padded by one relay)")
    c["composed_of"]["sources"] = {"bufA": "parts/fanout.json", "bufB": "parts/fanout.json",
                                   "xor": "parts/derived.json", "and": "results/grow-standard-small/hits.json hit 15",
                                   "pad": "tools/compose.py relay", "port": "tools/compose.py port"}
    return c


def composed_or_delays(xor_wire=2, port_wire=0, name=None, buf_wire=1):
    """The composed OR rebuilt with edge delays (Kayra, 2026-11-30): no relay node; XOR's answer reaches
    the port over a wire of delay `xor_wire` (2 = the old wire plus the relay's tick), and every wire
    out of an output port (AND's port into the final port) has delay `port_wire` (0 = same tick)."""
    m = S.LIBRARY_M
    c = composed_or()
    buf = find("parts/fanout.json", "gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3")
    xor = find("parts/derived.json", "XOR grow-wells-boot/xor-on #6, scaled x3")
    hit = find("results/grow-standard-small/hits.json", n=15)
    and_ = dict(hit["standard"]["library_part"], target="AND", inputs=hit["inputs"], rules=hit["rules"],
                rule_set=hit["rule_set"])
    rules = xor["rules"]
    parts = {"bufA": copy.deepcopy(buf), "bufB": copy.deepcopy(buf), "xor": xor, "and": and_,
             "port": port(m, rules)}
    wires = [("bufA", 0, "xor", "A", buf_wire), ("bufA", 1, "and", "A", buf_wire),
             ("bufB", 0, "xor", "B", buf_wire), ("bufB", 1, "and", "B", buf_wire),
             ("xor", 0, "port", "A", xor_wire), ("and", 0, "port", "B", port_wire)]
    name = name or (f"composed OR with delays: XOR wire delay {xor_wire}, wire out of AND's port delay "
                    f"{port_wire}, no relay" + (f", buffer-to-gate wires delay {buf_wire}" if buf_wire != 1 else ""))
    c = compose(parts, wires, {"A": ("bufA", "A"), "B": ("bufB", "A")}, ["OR"], "OR", m, rules, name)
    c["composed_of"]["sources"] = {"bufA": "parts/fanout.json", "bufB": "parts/fanout.json",
                                   "xor": "parts/derived.json", "and": "results/grow-standard-small/hits.json hit 15",
                                   "port": "tools/compose.py port"}
    return c


def composed_or_sinks():
    """The library OR rebuilt from parts with waste sinks (Kayra, 2026-12-01; tools/derive_sinks.py): the
    same wiring as the delay-5 OR (XOR wire delay 1, wire out of AND's port delay 0), with the gain-2
    buffers and the AND whose grounds are waste sinks, so spent orbs drain back to the reservoir."""
    m = S.LIBRARY_M
    buf = find("parts/waste-sinks.json", "gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3, waste sink")
    xor = find("parts/derived.json", "XOR grow-wells-boot/xor-on #6, scaled x3")
    and_ = find("parts/waste-sinks.json", "AND grow-standard-small #15, output port, scaled x3, waste sink")
    rules = xor["rules"]
    assert buf["rules"] == rules == and_["rules"]
    parts = {"bufA": copy.deepcopy(buf), "bufB": copy.deepcopy(buf), "xor": xor, "and": and_,
             "port": port(m, rules)}
    wires = [("bufA", 0, "xor", "A", 1), ("bufA", 1, "and", "A", 1),
             ("bufB", 0, "xor", "B", 1), ("bufB", 1, "and", "B", 1),
             ("xor", 0, "port", "A", 1), ("and", 0, "port", "B", 0)]
    name = "composed OR with delays: XOR wire delay 1, wire out of AND's port delay 0, no relay, waste sinks"
    c = compose(parts, wires, {"A": ("bufA", "A"), "B": ("bufB", "A")}, ["OR"], "OR", m, rules, name)
    c["composed_of"]["sources"] = {"bufA": "parts/waste-sinks.json", "bufB": "parts/waste-sinks.json",
                                   "xor": "parts/derived.json", "and": "parts/waste-sinks.json",
                                   "port": "tools/compose.py port"}
    return c


def composed_or_refill(buf_wire=1):
    """The library OR rebuilt with the 1-orb gain-2 buffer (Kayra, 2026-12-01; parts/text/refill-buffer.orb):
    the same wiring as the waste-sink OR (XOR wire delay 1, wire out of AND's port delay 0), the waste-sink
    AND, and the refill buffer on A and on B. The buffer is shared by both paths, so the paths stay
    aligned (the align rule) and the OR's delay drops by the buffer's 2 ticks."""
    m = S.LIBRARY_M
    buf = find("parts/hand-built.json", "gain-2 buffer, circulating refill (hand)")
    xor = find("parts/derived.json", "XOR grow-wells-boot/xor-on #6, scaled x3")
    and_ = find("parts/waste-sinks.json", "AND grow-standard-small #15, output port, scaled x3, waste sink")
    rules = xor["rules"]
    assert buf["rules"] == rules == and_["rules"]
    parts = {"bufA": copy.deepcopy(buf), "bufB": copy.deepcopy(buf), "xor": xor, "and": and_,
             "port": port(m, rules)}
    wires = [("bufA", 0, "xor", "A", buf_wire), ("bufA", 1, "and", "A", buf_wire),
             ("bufB", 0, "xor", "B", buf_wire), ("bufB", 1, "and", "B", buf_wire),
             ("xor", 0, "port", "A", 1), ("and", 0, "port", "B", 0)]
    name = ("composed OR with delays: XOR wire delay 1, wire out of AND's port delay 0, refill buffers"
            + (f", buffer-to-gate wires delay {buf_wire}" if buf_wire != 1 else ""))
    c = compose(parts, wires, {"A": ("bufA", "A"), "B": ("bufB", "A")}, ["OR"], "OR", m, rules, name)
    c["composed_of"]["sources"] = {"bufA": "parts/hand-built.json", "bufB": "parts/hand-built.json",
                                   "xor": "parts/derived.json", "and": "parts/waste-sinks.json",
                                   "port": "tools/compose.py port"}
    return c


def composed_aanb():
    """A AND NOT B from cheap parts (2026-12-01): A AND NOT B = (A XOR B) AND A. A goes into a refill buffer;
    one copy meets B at the library XOR, the other meets the XOR's answer at the AND by refusal. Aligned:
    the buffer answers the tick A lands (delay 0), so its wire into the XOR has delay 0 to meet B there;
    the XOR answers 1 tick later and its wire into the AND has delay 0, so the copy's wire has delay 1."""
    buf = find("parts/hand-built.json", "gain-2 buffer, circulating refill (hand)")
    xor = find("parts/derived.json", "XOR grow-wells-boot/xor-on #6, scaled x3")
    and_ = find("parts/hand-built.json", "AND by refusal (hand)")
    rules = xor["rules"]
    assert buf["rules"] == rules == and_["rules"]
    parts = {"buf": copy.deepcopy(buf), "xor": copy.deepcopy(xor), "and": copy.deepcopy(and_)}
    wires = [("buf", 0, "xor", "A", 0), ("buf", 1, "and", "B", 1), ("xor", 0, "and", "A", 0)]
    c = compose(parts, wires, {"A": ("buf", "A"), "B": ("xor", "B")}, ["A AND NOT B"], "A AND NOT B",
                S.LIBRARY_M, rules, "composed A AND NOT B: (A XOR B) AND A, refill buffer, AND by refusal")
    c["composed_of"]["sources"] = {"buf": "parts/hand-built.json", "xor": "parts/derived.json",
                                   "and": "parts/hand-built.json"}
    c["notes"] = ["stopgap: the library A AND NOT B until there is a direct design (Kayra, 2026-12-02)"]
    return c


def composed_full_adder():
    """The full adder (Kayra, 2026-12-02): two half adders by refusal and the OR by refusal, the first
    composition with a two-exit part. Exits: sum (SUM3) on exit 0, carry (CARRY3) on exit 1.
      ha1 (A, B): sum1 on its exit 0 -> ha2's A;  carry1 on its exit 1 -> the OR's A
      ha2 (sum1, C): sum on its exit 0 -> the part's exit 0 (through the relay "pad");  carry2 on its exit 1 -> the OR's B
      the OR (carry1, carry2): its exit 0 -> the part's exit 1
    Aligned (every path into a merge point lands on the same tick, as early as possible), counting from an
    event landing on the input ports at tick t: ha1's sum port fires at t + 2 and its wire (delay 1) lands
    on ha2's A at t + 3, so C goes through a relay whose wire into ha2's B has delay 3 (lands t + 3).
    ha2's carry port fires at t + 5 and its wire (delay 1) lands on the OR's B at t + 6, so ha1's carry
    (fired at t + 2) takes a wire of delay 4. The OR answers at t + 8; the sum (ha2's, t + 5) goes through a
    second relay over a wire of delay 3, so both exits answer at t + 8 (one fixed delay for every output)."""
    m = S.LIBRARY_M
    ha = find("parts/hand-built.json", "half adder by refusal (Kayra's design)")
    or_ = find("parts/hand-built.json", "OR by refusal (Kayra's design)")
    rules = ha["rules"]
    assert or_["rules"] == rules and S.outputs_of(ha) == ["XOR", "AND"]
    parts = {"ha1": copy.deepcopy(ha), "ha2": copy.deepcopy(ha), "or": copy.deepcopy(or_),
             "cin": relay(m, rules), "pad": relay(m, rules)}
    wires = [("ha1", 0, "ha2", "A", 1), ("cin", 0, "ha2", "B", 3),     # sum1 and C meet at ha2 at t + 3
             ("ha1", 1, "or", "A", 4), ("ha2", 1, "or", "B", 1),       # carry1 and carry2 meet at the OR at t + 6
             ("ha2", 0, "pad", "A", 3)]                                 # the sum waits for the carry: t + 8
    c = compose(parts, wires, {"A": ("ha1", "A"), "B": ("ha1", "B"), "C": ("cin", "A")}, ["SUM3", "CARRY3"],
                "SUM3", m, rules, "full adder: two half adders by refusal and the OR by refusal",
                exits=[("pad", 0), ("or", 0)])  # sum on exit 0, carry on exit 1 (in part order they'd be swapped)
    c["composed_of"]["sources"] = {"ha1": "parts/hand-built.json", "ha2": "parts/hand-built.json",
                                   "or": "parts/hand-built.json", "cin": "tools/compose.py relay",
                                   "pad": "tools/compose.py relay"}
    return c


def delay_variants():
    """The composed OR as it was, and three rebuilds with edge delays (Kayra, 2026-11-30): (XOR wire,
    wire out of AND's port) = (2, 0) as asked, (2, 1) the relay swapped for a delay-2 wire only, and
    (1, 0) the delay-0 port wire with the XOR wire shortened to match it; then the same with delay-0
    buffer-to-gate wires on both paths (Kayra, 2026-12-01), aligned (1, 0) and not."""
    return ([composed_or()] + [composed_or_delays(x, p) for x, p in [(2, 0), (2, 1), (1, 0)]]
            + [composed_or_delays(x, p, buf_wire=0) for x, p in [(2, 1), (1, 0), (0, 1), (0, 0)]])


def main():
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    if "--delays" in sys.argv:
        import subprocess
        out = os.path.join("results", "composed")
        path = os.path.join(out, "or-delays-parts.json")
        json.dump({"meta": {"format": F.FORMAT, "about": "The composed OR and three rebuilds with edge delays (tools/compose.py "
                                     "--delays, Kayra 2026-11-30)", "library_m": S.LIBRARY_M},
                   "hits": delay_variants()}, open(path, "w"), indent=1)
        subprocess.run([sys.executable, os.path.join("tools", "check_parts.py"), path, "--clock", "12",
                        "--out", os.path.join(out, "or-delays.txt")], check=True)
        return
    c = composed_or()
    cd = composed_or_delays(xor_wire=1, port_wire=0)  # the library OR (Kayra, 2026-12-01): 16 nodes, delay 5
    c4 = composed_or_delays(xor_wire=1, port_wire=0, buf_wire=0)  # every wire 0 but XOR's (aligned): delay 4
    cs = composed_or_sinks()  # the delay-5 OR with waste sinks (library OR until the refill buffer)
    cr = composed_or_refill()  # the library OR since 2026-12-01 (Kayra): refill buffers, waste-sink AND
    ca = composed_aanb()  # A AND NOT B from the cheap parts (catalogue, 2026-12-01)
    fa = composed_full_adder()  # the full adder (Kayra, 2026-12-02): two half adders and the OR
    path = os.path.join("parts", "composed.json")
    with open(path, "w") as fh:
        json.dump({"meta": {"format": F.FORMAT, "about": "Parts wired together from other parts (tools/compose.py): the composed OR, "
                                     "roadmap step 3's first composition test (Kayra, 2026-11-30).",
                            "library_m": S.LIBRARY_M}, "hits": [c, cd, c4, cs, cr, ca, fa]}, fh, indent=1)
    for h in (c, cd, c4, cs, cr, ca, fa):
        print(f"{h['name']}: {h['N']} nodes, inputs {h['inputs']}, wires {len(h['composed_of']['wires'])}")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
