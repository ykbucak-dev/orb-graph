# The compiler

Roadmap step 6 (the research goal's constructive proof): any digital circuit becomes an orb graph,
with exact costs, checked on random circuits. This file is the spec of its first half, the
**composer**: a gate netlist in, one composed part out, wired only by the existing wiring rule
(`tools/compose.py` `compose`). The composer adds no rule and no file field; its output is an
ordinary part that the simulator and the checkers read like any other.

## The composer spec (Kayra's decisions of 2026-12-10, written 2026-12-11)

### What Kayra decided

- **Input:** a small gate netlist in the style of the `.orb` text format, not Verilog.
- **Fan-out:** the library's gain-2 splitter (the refill buffer: 2 nodes, 2 exits, delay 0).
- **Timing:** paths that meet are lined up with edge delays, one whole number per wire. In the repo's
  words this is the composer's **align** rule (Kayra, 2026-12-01; `CLAUDE.md`): every path into a merge
  point arrives on the same tick, as early as possible. That is the same thing as "pad to equal delay"
  at each merge point, never padding a whole path more than its merge point needs.
- **Costs:** exact formulas for nodes per gate and ticks of delay, checked against compiled graphs.
- **Parts:** compile with the full library 1.0; completeness (that these gates are enough for any
  circuit) is proved separately as a short lemma from one minimal pair.
- The signal standard holds: m = 3, events on a system clock of P ticks (P = 3k from 12 to 24, where
  every library part works), clean = every part inside settles within P (the pipelined reading).

### The netlist format (`.net`)

One statement per line, `#` starts a comment, names as in the `.orb` format (letters, digits, `_`;
not starting with a digit):

```
netlist "full adder"
inputs A B C
outputs S CO
clock 12

S1 = XOR A B
S  = XOR S1 C
C1 = AND A B
C2 = AND S1 C
CO = OR C1 C2
```

- Gates: `AND`, `OR`, `XOR` (two inputs), `NOT` (one input), `ANDNOT` (A AND NOT B, two inputs, in
  that order). A gate's two inputs may be the same signal.
- A wire is a name: every signal is driven once (an input or one gate), used anywhere after or before
  its line (order is free, but the netlist must have no loops: memory is outside the composer for now).
- `clock P` is optional (default 12) and picks the NOT family member with its well matched to P.
- Refused loudly, with the line number: an unknown gate, a signal driven twice or never, a loop, an
  input never used, an output that is not a signal, a clock outside 3k from 12 to 24.

### Gates and their parts (library 1.0)

| gate | part | nodes | delay d |
|---|---|---|---|
| AND | AND by refusal (hand) | 5 | 2 |
| OR | OR by refusal (Kayra's design) | 4 | 2 |
| XOR | XOR grow-wells-boot/xor-on #6, scaled x3 | 3 | 1 |
| NOT | the NOT family, well matched to P | 3 | 1 |
| ANDNOT | composed A AND NOT B (the library's stopgap) | 10 | 3 |
| fan-out | gain-2 buffer, circulating refill (hand) | 2 | 0 |
| pad | relay: one node of room m (`compose.relay`) | 1 | 0 |

The half adder is in the library but the composer doesn't look for XOR/AND pairs yet (an open question).

### How it wires and lines up

Count ticks from an event landing on the input nodes at tick 0. A part whose inputs land at tick `a`
fires its answer at `a + d`; a wire of delay `w` lands it at `a + d + w` (the measured chain law:
delay = parts' delays + wires).

1. **Fan-out.** A signal used k times (gate inputs and outputs counted) gets k - 1 splitters in a
   balanced tree (depth ceil(log2 k)); every wire inside the tree has the minimum delay `w0`.
2. **Gates, in topological order.** Each input's earliest landing is its source's fire tick + `w0`
   (through the tree where there is one). The gate's landing tick `L` is the latest of those (align).
   For a **NOT**, `L` is rounded up to a multiple of P, because a NOT works only with its input on a
   clock tick (signal-standard.md, "Pipelined parts"). Each incoming wire gets delay `L - fire tick`.
3. **Inputs.** An input lands on the node it feeds at tick 0. When its one use needs it later (or it
   goes straight to an output), it lands on a relay instead, and the relay's wire carries the delay.
4. **Outputs.** Every output answers at one fixed delay `D`, the latest of their fire ticks (the
   standard's one fixed delay for every exit). An output whose part fires at `D` and that has no other
   use is the composed exit itself; any other output goes through a relay padded to `D`.
5. `compose(...)` builds the graph, with `exits=[...]` naming each output's exit in netlist order.

`w0` is 1 by default. Delay-0 wires have passed out of ports, the buffer and the XOR (the delay-4 OR,
the composed A AND NOT B), but not out of every part, so 0 is an option to measure, not the default.

### Costs (exact)

- **Nodes:** `N = sum over gates of nodes(gate) + 2 * sum over signals of (uses - 1) + relays`.
  Relays are counted by the rules in steps 3 and 4, so the formula is exact, not a bound.
- **Delay:** `D` from the recurrence in step 2. With no NOT, `D` = the longest path from an input to an
  output, where a gate costs `d + w0` and a fan-out tree of depth t costs `t * w0`
  (plus `w0` more on an output that needs a relay). Each NOT on a path can add up to P - 1 ticks of
  rounding.
- **Orbs spent:** not predicted yet; measured on the card as for every part.

### What the tests prove

- The parser refuses every mistake listed above, with its line number.
- One-gate netlists (AND, OR, XOR, NOT, ANDNOT) compile to parts that pass `check_pipelined` with their
  official targets on P = 12.
- The full adder netlist passes `check_pipelined` with `SUM3` / `CARRY3`.
- **Random circuits** (seeded): every compiled graph, on the clock, answers every input combination
  right at exactly `D` with exactly m orbs, says nothing at any other tick, every part inside settles
  within P, and no sink leaves its state. Each circuit is checked against its own truth table, so it
  needs no new check target.
- The node count equals the formula, and the measured delay equals the predicted `D`, on every
  compiled circuit.

### Built (2026-12-11)

- `orbgraph/netlist.py` reads, writes and evaluates netlists, and makes random ones; gates no output
  depends on are dropped and listed (`"dropped"`), since they would only add exits nobody reads.
- `tools/netlist.py` is the composer (`compile_netlist`) and its checker (`check_compiled`), which plays
  the compiled part on the clock as one unbroken run and judges every period against the netlist's
  truth table. The quiet periods before the first event and after the last are events with no inputs
  too: a NOT deep in a circuit answers them like any other period.
- `examples/full-adder.net`; `tests/test_netlist.py` (24 tests, about 15 s).

```
python tools/netlist.py examples/full-adder.net
python tools/netlist.py --random 40 --seed 2
python tools/netlist.py --random 20 --seed 2 --w0 0
```

**Measured** (clock 12):
- 40 random circuits (seed 2, 1 to 4 inputs, up to 8 gates, 1 to 3 outputs): all 40 meet every check,
  and the node count equals the formula on every one.
- The full adder netlist: 29 nodes, delay 9, settle 5, meets; it also passes `check_part` with the
  official `SUM3` / `CARRY3` targets. The hand-wired full adder (two half adders, `parts/composed.json`)
  is 16 nodes, delay 8: the gap is the XOR/AND pairs that a half adder does in one part (open question 3).
- With `--w0 0` the full adder drops to delay 5 and still meets, but only 16 of 20 random circuits do
  (the rest give wrong answers), so delay-0 wires are not safe everywhere (open question 1).
- A NOT right after a splitter or a gate waits for the next clock tick, so a NOT inside a circuit costs
  up to P - 1 ticks (a well phase would remove that: "Later: law switches and experiments").

### Open questions for Kayra

1. **`w0 = 0`?** Delay-0 wires save a tick per gate where they work (the full adder: delay 9 to 5), but
   4 of 20 random circuits fail with them. Next: find which part's exit can't take a delay-0 wire, and
   use 0 only there it is safe.
2. **Padding an output with its exit edge's delay** instead of a relay node would save a node per padded
   output. Exit edges already take delays, but nothing has been checked that way yet.
3. **The half adder:** compile an XOR and an AND on the same two signals as one half adder (5 nodes in
   place of 8 plus splitters)?
4. **Constants** (a 0 or 1 signal) and **unused inputs** are refused for now.
5. **The completeness lemma's pair:** {AND, NOT} with the splitter, or {OR, NOT}? Both need the splitter
   for fan-out and the NOT's well, which matches the necessity question (without wells, no NOT and no
   fan-out).
