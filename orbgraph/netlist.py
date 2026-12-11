"""Gate netlists: the compiler's input (docs/compiler.md, "The netlist format"). A netlist is plain
text in the style of the .orb format; this module reads it into a dict and evaluates it. It knows
nothing about orbs: `tools/netlist.py` turns a netlist into an orb graph.

    netlist "full adder"
    inputs A B C
    outputs S CO
    clock 12
    S1 = XOR A B
    ...
"""

import re

GATES = {"AND": 2, "OR": 2, "XOR": 2, "ANDNOT": 2, "NOT": 1}
CLOCKS = (12, 15, 18, 21, 24)  # P = 3k from 12 to 24: every library part works (library 1.0)
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*$")
KEYWORDS = {"netlist", "inputs", "outputs", "clock"}


class NetlistError(ValueError):
    pass


def _name(tok, ln):
    if not NAME.match(tok) or tok in KEYWORDS or tok.upper() in GATES:
        raise NetlistError(f"line {ln}: {tok!r} is not a signal name")
    return tok


def parse(text):
    """The netlist as {"name", "inputs", "outputs", "clock", "gates": [(out, gate, [ins], line)],
    "order": gate outputs in an order where every gate comes after its sources}."""
    name, inputs, outputs, clock, gates = None, None, None, 12, []
    seen = {}
    for ln, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        toks = line.split()
        key = toks[0]
        if key == "netlist":
            m = re.match(r'netlist\s+"([^"]*)"\s*$', line)
            if not m:
                raise NetlistError(f'line {ln}: write the name in double quotes: netlist "name"')
            name = m.group(1)
        elif key in ("inputs", "outputs"):
            if len(toks) < 2:
                raise NetlistError(f"line {ln}: {key} needs at least one name")
            names = [_name(t, ln) for t in toks[1:]]
            if len(set(names)) != len(names):
                raise NetlistError(f"line {ln}: a name is written twice in {key}")
            if (inputs if key == "inputs" else outputs) is not None:
                raise NetlistError(f"line {ln}: {key} is written twice")
            if key == "inputs":
                inputs = names
            else:
                outputs = names
        elif key == "clock":
            if len(toks) != 2 or not toks[1].isdigit() or int(toks[1]) not in CLOCKS:
                raise NetlistError(f"line {ln}: the clock must be one of {', '.join(map(str, CLOCKS))}")
            clock = int(toks[1])
        elif len(toks) >= 3 and toks[1] == "=":
            out = _name(toks[0], ln)
            g = toks[2].upper()
            if g not in GATES:
                raise NetlistError(f"line {ln}: unknown gate {toks[2]!r} (gates: {', '.join(GATES)})")
            ins = [_name(t, ln) for t in toks[3:]]
            if len(ins) != GATES[g]:
                raise NetlistError(f"line {ln}: {g} takes {GATES[g]} input(s), got {len(ins)}")
            if out in seen:
                raise NetlistError(f"line {ln}: {out} is already driven on line {seen[out]}")
            seen[out] = ln
            gates.append((out, g, ins, ln))
        else:
            raise NetlistError(f"line {ln}: can't read {line!r}")
    if inputs is None or outputs is None:
        raise NetlistError("a netlist needs an inputs line and an outputs line")
    for i in inputs:
        if i in seen:
            raise NetlistError(f"line {seen[i]}: {i} is an input and can't be driven by a gate")
    driven = set(inputs) | set(seen)
    for out, g, ins, ln in gates:
        for s in ins:
            if s not in driven:
                raise NetlistError(f"line {ln}: {s} is never driven")
    for o in outputs:
        if o not in driven:
            raise NetlistError(f"output {o} is never driven")
    order = _topo(gates, set(inputs))
    # gates no output depends on are dropped (and listed): they would only add exits nobody reads
    by_out = {g[0]: g for g in gates}
    live, todo = set(), list(outputs)
    while todo:
        s = todo.pop()
        if s in live or s in inputs:
            continue
        live.add(s)
        todo += by_out[s][2]
    dropped = [g[0] for g in gates if g[0] not in live]
    gates = [g for g in gates if g[0] in live]
    used = {s for _, _, ins, _ in gates for s in ins} | set(outputs)
    for i in inputs:
        if i not in used:
            raise NetlistError(f"input {i} is never used (unused inputs are refused for now)")
    return {"name": name or "netlist", "inputs": inputs, "outputs": outputs, "clock": clock,
            "gates": gates, "order": [s for s in order if s in live], "dropped": dropped}


def _topo(gates, inputs):
    by_out = {g[0]: g for g in gates}
    order, state = [], {}

    def visit(s, stack):
        if s in inputs or state.get(s) == 2:
            return
        if state.get(s) == 1:
            raise NetlistError(f"line {by_out[s][3]}: a loop: {' -> '.join(stack + [s])}")
        state[s] = 1
        for x in by_out[s][2]:
            visit(x, stack + [s])
        state[s] = 2
        order.append(s)

    for g in gates:
        visit(g[0], [])
    return order


def evaluate(net, values):
    """Every signal's bit, given {input: 0 or 1}."""
    v = {i: int(bool(values[i])) for i in net["inputs"]}
    by_out = {g[0]: g for g in net["gates"]}
    for s in net["order"]:
        _, g, ins, _ = by_out[s]
        a = v[ins[0]]
        b = v[ins[1]] if len(ins) > 1 else 0
        v[s] = {"AND": a & b, "OR": a | b, "XOR": a ^ b, "ANDNOT": a & (1 - b), "NOT": 1 - a}[g]
    return v


def outputs_of(net, values):
    v = evaluate(net, values)
    return [v[o] for o in net["outputs"]]


def write(net):
    """The netlist as text (parse(write(net)) gives the same netlist)."""
    lines = [f'netlist "{net["name"]}"', "inputs " + " ".join(net["inputs"]),
             "outputs " + " ".join(net["outputs"]), f"clock {net['clock']}", ""]
    lines += [f"{out} = {g} {' '.join(ins)}" for out, g, ins, _ in net["gates"]]
    return "\n".join(lines) + "\n"


def random_netlist(rng, n_inputs=3, n_gates=6, n_outputs=2, gates=("AND", "OR", "XOR", "NOT", "ANDNOT"), clock=12):
    """A random loop-free netlist (for the checks on random circuits): gates take any earlier signal
    (inputs not used yet first), outputs are picked from the gates (the last gate always). Draws again
    until every input is used; raises after 1000 tries (too few gates for the inputs)."""
    for _ in range(1000):
        ins = [f"I{k}" for k in range(n_inputs)]
        sigs, lines, unused = list(ins), [], list(ins)
        for k in range(n_gates):
            g = gates[int(rng.integers(len(gates)))]
            args = []
            for _ in range(GATES[g]):
                if unused and rng.random() < 0.6:
                    args.append(unused.pop(int(rng.integers(len(unused)))))
                else:
                    args.append(sigs[int(rng.integers(len(sigs)))])
            out = f"G{k}"
            lines.append(f"{out} = {g} {' '.join(args)}")
            sigs.append(out)
        gate_outs = sigs[n_inputs:]
        pick = [gate_outs[-1]] + [gate_outs[int(i)] for i in rng.permutation(len(gate_outs) - 1)[:n_outputs - 1]]
        text = (f'netlist "random"\ninputs {" ".join(ins)}\noutputs {" ".join(dict.fromkeys(pick))}\n'
                f"clock {clock}\n" + "\n".join(lines) + "\n")
        try:
            return parse(text)
        except NetlistError:  # an input that ended up unused: draw again
            continue
    raise NetlistError(f"no random netlist with {n_inputs} inputs and {n_gates} gates used every input")
