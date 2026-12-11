# Goals and roadmap

What orb graph is for, the research goal, the order of work, ideas for later and decided designs not built yet. Back to the [README](../README.md).

## What orb graph is for (Kayra, 2026-11-27)

Orb graph is an electronics simulation with things real electronics can't do. Bad Apple and Doom
were on the roadmap for a day (2026-11-26) and were dropped: they are not what orb graph is for.

### What it has that real electronics doesn't

- **Exact, countable signals.** Orbs are whole units, never made or destroyed, every one tracked. No
  noise, no part tolerance, no drift: the same input gives the same output forever.
- **Lockstep time.** Everything moves in ticks, all at once: no clock skew, no accidental races.
- **A signal is its own matter.** Copying a signal costs orbs, so fan-out needs a supply (a well).
- **Packets and collisions.** Packets arrive whole and are admitted whole (fit: biggest size first,
  equal packets share one fate, nothing split). Refusal is a logic operation, symmetric collisions
  give XOR for free, and packets in the same tick compete by size, never by who came first.
- **Aimed reflections.** Each edge chooses where its refused orbs go (back to the sender, onto a node,
  out the exit, into a drain), and a bounce never chains.
- **Perfect memory, read by refusal.** Orbs below a node's threshold stay forever. The memory cell
  reads its bit by bouncing the read packet out when it is full, leaving the bit untouched.
- **Forgetting is a setting** (the leak), not a flaw.
- **Wells:** an exact supply and a clock in one part, and a full well stops pumping by itself.
- **Complete bookkeeping:** where every orb is, every tick.
- **No geometry:** any node to any node, no wire length, no crosstalk, no area. (Node coordinates,
  once built, are for pictures only; the simulator never reads them.)
- **Live rewiring by owned controllers, and agents inside the circuit** (see Controllers).
- **The laws are parameters:** overflow, pushback, keep or spill, leak, inputs can be switched, and
  the same circuit compared under different physics. Everything is exact, so it can be proven,
  listed and searched.

Closest relatives outside electronics, worth reading about: chip-firing games and sandpile models
(a node firing its pile to its neighbours when full), billiard-ball computers (logic from conserved
colliding objects) and spiking neural networks (threshold and fire). None of them combine refusal,
aimed reflections, exact wells and owned live rewiring.

**An honest limit.** A simulation can never compute more than the machine running it: every tick of
every node is real work for the computer underneath. A thousand simulated cores on a CPU are the
CPU's own few cores updating a thousand records, and matrix maths through orb pulses would be far
slower than asking a GPU directly. Perfect conservation inside the simulation doesn't make the real
machine waste less energy either. What orb graph offers is exactness, a design lab (circuits found
here would run natively if orb-like physics were ever built in hardware), and new questions about
computation, not free compute.

### Who builds: humans and machines (Kayra, 2026-11-30)

At first orb graph was meant to be operated only by machines (themselves operated by humans). Kayra
widened that: the project goes public, engineers around the world will want to fiddle, and a human
improvement can be something a machine would not come across. The evidence agrees: the search never
found a memory, and the memory cell (in [signal-standard.md](signal-standard.md)) was designed by hand in minutes, because exact physics
lets you calculate what a contraption will do before running it. So both humans and machines build,
and machine automation (search, checker, compiler) stays a strong, nearly essential tool rather than
the only way in.

The rule that keeps this from repeating Persistent World's mistakes (orbs spawning, a sandbox locked
to fixed cells): **one file format, two authors.** A graph is a plain file (its nodes, weights,
rears, wells, delays). Humans write it, the search writes it, and the simulator only ever reads it.
An editor never gets rules of its own, and the physics never bends for an editor.

What gets built, cheapest and most useful first:
1. **A text format humans can write**, like a netlist (the text files electronics engineers use to
   describe circuits for simulators). The memory cell would read almost as it does in [signal-standard.md](signal-standard.md):
   `S -2-> M (rear: drain)`. Precise, diff-friendly, ready to paste into a paper. Before launch.
   Built 2026-11-30: see "The text format" under "How orb graph works".
2. **A viewer**: a read-only window that replays any run tick by tick (orb counts, packets flying,
   refusals bouncing to their rears, wells pumping, output arriving), with play, pause, step and
   scrub. The simulator exports a run as a small file and a single self-contained web page plays it;
   the core never depends on it. It also makes the paper's figures. Before launch.
3. **A visual editor** (drag nodes, set weights, run) once people ask for it. After launch: it is
   the most expensive piece and the one most likely to grow bloat.

Every part records its **origin** (hand-built or found by search), and both go through the same
checker: a clever hand design gets no free pass.

### Analog, built from pulses (a design claim, not built yet)

Large counts are cheap (a node holding millions of orbs is still one whole number), and real charge
is quantized too. A node fills and dumps, so analog values live in the flow: orbs per tick, the way
delta-sigma converters (the chips that turn audio into digital and back) code a value as pulse
density.

| electronics | orb graph equivalent |
|---|---|
| charge | orbs stored in a node |
| current | orbs per tick along an edge |
| voltage | how full a node is |
| capacitor | a node storing below its threshold |
| resistor divider | a node's weights split its flow exactly: input rate r leaves an edge at r x weight / threshold |
| adding signals | flows merging into one node |
| integrator | a node accumulating its input |
| low-pass filter | fill-and-fire turns a jittery rate into an even pulse train |
| inductor | orbs circulating in a ring of nodes keep flowing, like a flywheel |
| oscillator | two nodes passing orbs back and forth, or a well |
| ADC / DAC | pulse density |
| amplifier | small control pulses decide whether big well packets fit |
| delay line | a chain of nodes |

Rate arithmetic is exact over time: a remainder is never rounded away, it waits in the node.
What stays genuinely different: precision costs time (1 part in 1000 needs about 1000 ticks, the
same trade delta-sigma chips make), reading a big stored count takes many refusal tests, signals
can't pass through each other (packets collide), and smooth proportional decay must be built.

## The research goal (Kayra, 2026-11-27)

**What does it take for orb graph to be universal for digital circuits, and which of its rules are
actually necessary?** The answer has three parts:
1. **A constructive proof:** a compiler that turns any digital logic circuit into an orb graph on the
   official rules, with proven costs (nodes per gate, ticks of delay).
2. **Necessity results:** what breaks without each rule. For example, without wells, conservation
   means a circuit can never put out more orbs than come in, so NOT (which must answer when nothing
   arrives) and fan-out should be impossible, as in conservative logic (billiard-ball computers),
   which also needs constant supplies. The same question for rears, fit against share, and inlet
   against dropped inputs: each either still works (with a construction) or provably fails (with a
   reason).
3. **Checks by code:** compile random circuits, run them, confirm they match.

Scope, stated honestly: a fixed-size orb graph has bounded state (a node that can fire always holds
less than its threshold), so like any real computer it is a finite machine. "Universal for
circuits" is the claim, not "Turing-complete". The logic base (roadmap step 1) is the first
milestone. The paper states exactly which version of the rules it proves things about, so the rules
are frozen as a numbered version first.

Publishing: the repo goes public (with an open license) once the rules are frozen as v1 and the
README is clean, around the end of the logic base. The paper (arXiv; first-time authors usually need
an endorsement) waits until the construction, the proofs and the checks are done. A faculty reviewer
(theory of computation, complexity or neuromorphic computing) should see it before it goes out.
Credit (Kayra, 2026-11-27): an author is whoever takes responsibility for every claim, so Kayra works
through the proofs and writes the paper himself, and the paper plainly discloses that an AI assistant
helped with the implementation and analysis, as arXiv and most journals expect (an AI can't be an
author).

A later question, which this one gives ground truth for: can a learner discover machines in a
physics it was never told about?

## Roadmap (updated 2026-12-02)

0. **Merge the open work** (PRs #11 and #12). Done.
1. **A signal standard and a part checker.** Done: built in PRs #13 to #15 and decided by Kayra on
   2026-11-30 (see "The signal standard" and its "Decided" list). One part's output has to be a proper
   input for the next, so a part must give right answers, exactly m (= 3) orbs in one tick at one fixed
   delay, settle before the next clock tick, and drain its outputs, with events on a system clock of P
   ticks (P must be in every part's clocks that work; the library, one canonical part per function with
   the NOT's well matched to P, works on P = 3k from 12, checked to 24). The part checker (`tools/check_parts.py`) writes a part card
   for each part; `tools/derive_parts.py` makes the library candidates (output ports, scaled to m = 3).
   NOT's new boot (64 quiet ticks, no power) is built. Each growing-search hit now goes through the
   standard at the end of its run, with its card saved (nothing about the search changes; see
   "Aiming the search at the standard" under "Decided").
2. **Edge delays**: built 2026-11-30 in all three ticks (see "Edge delays" under "How orb graph
   works", and "Edge delays, built" for the measurements). The compiled score takes delays and the
   growing search can place them (`--delays 0,1,2`, off by default: a negative result on A AND NOT B,
   XOR and AND, see "The growing search with delays").
3. **A named parts library** that passes the checker: OR, AND, NOT, XOR, A AND NOT B, a delay, a
   splitter with gain (copying a signal needs a well to top it up; a splitter is a gain-2 part whose
   output divides into two m-packets, and A AND NOT B hit 4 is the first gain-2 part), and the memory
   cell (in [signal-standard.md](signal-standard.md)), put in the code as a hand-built part and as a seed piece, with a test of whether the search can find
   it again on its own. **Consistent results:** a target counts as reliably findable when, for
   example, at least 5 of 6 short growing-search runs find a part that passes the checker.
   **OR needs a cap** (Kayra, 2026-11-30): an OR putting out 2m for A and B together fails the
   standard, and the obvious cap, a node with room m, turns the OR into an XOR, because two equal
   m-packets share one fate and both are refused. **Solved 2026-12-02 by Kayra's OR by refusal**: the
   cap stays (a collision node C with room m), and the two input edges get **different rears**. A's
   edge into C has its rear on the output port, B's has a drain. A lone A or B fits C and goes on to the
   port; A with B are refused together, as before, but now only A's echo reaches the port (on the same
   tick), and B's drains. So the refusal that made the XOR also makes the AND half, and one m-packet
   comes out either way: 4 nodes, no wells, spends 0 / 0 / 3 (see "The OR by refusal").
   **NOT** at pulse 3 is in the library (sized by hand from the found NOT, see
   "The library candidates"). It is a family: with a well of 1 orb every k ticks it works on P = 3k
   only.
   **Delays differ across the library** (XOR 1, NOT 1, memory 2, A AND NOT B 2 or 3). Each part's
   delay is fixed, so this is legal, but the composer will have to pad paths so that signals meeting
   at a part have equal delay. With edge delays (step 2) that padding is one number per edge.
   **A composed OR is the first composition test** (Kayra, 2026-11-30): XOR and AND never fire in the
   same period, so both their outputs into one port of room m give exactly m for A, B or both. It
   needs gain-2 splitters on A and B (one copy to each gate) and both gates padded to one delay
   (XOR's is 1, AND's 2). **Built and passing** (see "The composed OR"): delay 6, clocks 6-24 (pipelined reading).
   **Closed (Kayra, 2026-11-30)**: every function has a canonical part with its card (see "The
   library and the catalogue"); the smaller OR came on 2026-12-02 (Kayra's 4-node OR by refusal);
   still open: a delay part.
4. **The text format and the viewer** (see "Who builds"). The text format is built (Kayra's syntax
   decisions of 2026-11-30, see "The text format" under "How orb graph works"). The viewer (approved by
   Kayra 2026-12-01, two PRs): the recorder and run files, then the page (both built, see "Run files:
   what the viewer plays" and "The viewer").
5. **Freeze the rules as v1 and make the repo public**, with an open license. Kayra's decisions
   (2026-12-02): v1 freezes **the rules and the file format only** (file format 1, see "The file format
   version"); the protocols are final; edge speed waits for v2; fit-momentum, a well phase and signed
   orbs stay outside v1 (see "Later: law switches and experiments"). **The library has its own version**
   (library 1.0, `parts/library.json`) and can keep growing without touching v1. v1 is pinned by one
   saved run file per library part (`results/v1-runs/`, `tests/test_v1_pin.py`): the test fails if
   any of them changes. Then the repo is tagged `v1.0`. Before going public, Kayra reviews every commit
   author email, personal detail and link to a private repo, and picks the license.
6. **The compiler:** any digital circuit becomes an orb graph, checked on random circuits (the
   research goal's constructive proof). **The composer is built** (2026-12-11, see [compiler.md](compiler.md)): a gate
   netlist becomes one composed part on library 1.0, with an exact node-count formula, checked on
   random circuits. Still open: the completeness lemma, the cost of NOT padding, delay-0 wires.
7. **The necessity experiments:** remove each rule and see what breaks (the research goal's second
   part).
8. **The paper.**

Later, in no fixed order: analog parts from pulses (the table above: divider, integrator and
oscillator first, then the amplifier and the ring "inductor"); a composer and a big-graph simulator
(a tool that wires named parts into one graph, and a sparse simulator with edge lists that works only
where orbs move; the composer pads paths to equal delay, since library delays differ, see step 3;
today's code keeps each graph as a full N x N grid; for scale, 1 MB of memory cells
is about 50 million nodes, about 1.5 GB of RAM stored plainly, and 1 GB needs identical cells stored
once, about 8.6 GB); agents (local controllers, under the rule below); the visual editor; the
contraption demos below.

### Contraption ideas (2026-11-27)

Machines that only make sense in orb graph's physics. "Can't be built in electronics" means no
physical circuit behaves this way on its own (any computer can simulate anything). None is built yet.
1. **Size sorter with no gates:** a chain of nodes with different rooms; each takes what fits and
   aims its refused packets (by rear) at the next stage, so sizes 1 to 5 come out on five lines.
2. **Priority bus that never garbles:** senders share one node, packet size is priority; the biggest
   gets in, equal ones bounce together, losers bounce back to their senders to retry.
3. **Tokens that can't be copied:** a lock with exactly k orbs circulating as permits; conservation
   makes double-granting physically impossible.
4. **Reflection routing:** an undeliverable message bounces to an alternate node chosen by its rear.
5. **Self-balancing power grid:** well-fed storage nodes refuse their pumps when full, so supply
   throttles itself everywhere with no regulators.
6. **Exact fraction divider:** weights 3 and 4 split any flow into exactly 3/7 and 4/7 over time,
   remainders waiting instead of being lost.
7. **Energy profiler for algorithms:** count exactly how many orbs a computation drains, or what
   erasing one bit costs (the memory cell's reset drains 3).
8. **Circuit that rewires itself on schedule:** a blind controller turns one machine into another
   mid-run, one weight at a time.
9. **Self-healing circuit:** local agents notice a neighbour going quiet and reroute around it.
10. **One-tick broadcast and settled loops:** with delay-0 edges a signal reaches a whole tree in one
    tick, and a loop of them always settles the same way (each node fires once).
11. **MAX gate and one-tick comparator:** "does x fit in room r?" answers x <= r in one tick; fit
    admitting the biggest packet is a native max.
12. **Law-robust circuits:** run one circuit under every rule switch and see which behaviours depend
    on which law, or search for circuits that work under all of them.

The cheapest first demos: the size sorter, the token lock and the priority bus.

## Later: law switches and experiments (not part of v1)

Kayra, 2026-12-02: these stay outside v1. v1 freezes the rules and the file format as they run now;
none of the ideas below changes them. Each one, if built, comes as a **switch that is off by default**
(like `share` or dropped inputs) or as an experiment, so every v1 file and result repeats exactly.

**A well phase** (Kayra, 2026-11-30): a well could pump on ticks ≡ φ (mod k) instead of always
counting from tick 0, so a NOT deep in a chain can match its input's arrival without padding. It is a
layout setting like the period, not a rule change. Decide once the compiler shows whether the latency
of NOT padding matters. Until then the composer pads every path into a NOT to a multiple of P (see
"Pipelined parts"), with one delay edge once edge delays are merged.

**A "fit-momentum" law switch** (Kayra, 2026-11-30, updated 2026-12-01): admission order uses
momentum = mass x speed, where speed is the edge's whole-number speed (default 1, see "Edge speed"
under "Decided designs"). Both numbers are whole, so momentum is a whole number and comparing it needs
no division and no rounding; delay-0 edges are no special case. **Not the official rule**: delay stays
wire length, and the composer pads with delay, which never changes speed, so padding a path for timing
never changes priority. Test it now that edge delays exist, as a necessity and robustness experiment;
edge speed gets built then. (The 2026-11-30 draft used speed = 1/delay; replaced by edge speed.)

**v5, signed orbs** (Kayra, 2026-12-01): parked as a separate suite, not satisfying yet. Draft
so far: two orb types, + and −, that annihilate one for one (destroyed orbs go to the reservoir, so
the total is still conserved). Nodes are neutral, fire on |count|, and fire whichever sign they hold.
Cancellation with orbs already in a node happens before fit. Opposite packets arriving in the same
tick: if fired in the same tick, they collide by size (the smaller bounces, equal ones both bounce);
if one was fired later (faster), they cancel. Open questions: case sizes, several packets at once,
how a − orb comes into being (pair creation proposed; "flip" edges rejected as unphysical), and
in-flight interactions on two-way edges (A→B against B→A).

## Decided designs, not built yet

### Edge delays (Kayra, 2026-11-27; built 2026-11-30)

Built as decided, in all three ticks; "Edge delays" under "How orb graph works" is the rule as it
runs now, and "Edge delays, built" in [history.md](history.md) has the readings Claude made and the first measurement. The
design as decided:

Every edge gets a **delay**: a whole number of ticks its packets travel before landing.
- **delay 1** is today's edge, and the default, so every old graph and result stays the same;
- **delay 0** is a **simultaneous** edge (A => B): its packets land in the same tick (see waves below),
  so a chain of them acts like a wire with no delay;
- **delay d > 1**: the packet travels for d ticks. A long edge can carry several packets at once, one
  per tick, like a pipeline, so a ring of long edges is memory held in flight, the way early
  computers (EDSAC, UNIVAC) stored data in delay lines.

Why it matters: timing becomes one number instead of chains of relay nodes, so timing-sensitive parts
(A AND NOT B and the memory cell both depend on exact timing) should be easier to find and to build,
and a path's delay is just the sum of its edges' delays. It is also not the same as a relay chain:
with relays, a refused packet would bounce to the last relay's rear; a delay edge keeps the original
sender, so its rear still applies.

**How a tick runs with delay-0 edges: waves.** This is how synchronous electronics is designed (logic
settles between clock ticks; storage steps once per tick), and chip design tools resolve it the same
way, with zero-time sub-steps inside a time step (VHDL calls them delta cycles).
1. Landing, then firing, as now. That firing is wave 0.
2. Packets on delay-0 edges land at once, as wave 1, by the normal landing rules (room, fit, refusal).
3. A node full after wave 1 that has not fired yet this tick fires; its delay-0 packets are wave 2,
   and so on.
4. **A node still fires at most once per tick.** So there are at most as many waves as nodes, and even
   a loop of delay-0 edges (A => B => A) always ends: this is never a "loop until stable".
5. Packets in the same wave compete by size; different waves land at different sub-steps. No tiebreak.

Settled details:
- A delay-0 packet reaching a node that already fired this tick lands by fit and waits for the next
  tick.
- **Echoes take as long as the wire:** a refused packet reaches its rear after max(d, 1) ticks. Long
  wires have long echoes; a delay-0 edge's refused packet still bounces next tick, so a bounce still
  never chains.
- Delays into the exit: delay 0 and 1 count at once, as exits do now; a longer delay counts when the
  packet arrives.
- The delay is part of the layout, like rears. The physics allows any delay; the search picks from a
  small range (0 to 8) so its space doesn't blow up.
- Cost: packets in flight become a queue per edge instead of one slot, so memory grows with the
  longest delay. It is a rule change: all three ticks, with side-by-side tests.
- **Output ports:** a delay-0 edge from a part's output port to the next part fires the same tick,
  so edge delays win back the tick the port costs. **What this means (Kayra, 2026-11-30):** the
  bounce into a port always costs one tick (every port in the library is fed by a bounce, and an
  echo takes at least one tick). What a delay-0 edge saves is the **wiring** tick, from the port into
  the next part. That only shows up in a chain, never on the single-part checker, where delay 0 and 1
  into the exit count the same. **Measured in the composed OR** (see "The composed OR with edge
  delays"): a delay-0 wire out of AND's port takes the OR from delay 6 to 5.
- **Padding:** library parts have different delays (XOR 1, NOT 1, memory 2, A AND NOT B 2 or 3), so
  a composer must pad paths to equal delay where signals meet; with edge delays that is one number
  per edge instead of a chain of relay nodes.

Why "option 1" (skip the flight but no firing in the same tick) was not chosen for delay 0: the tick
lands before it fires, so B would still fire next tick as it does now; it would only change which
packets B's new packet competes with.

### Edge speed (Kayra, 2026-12-01; waits for v2)

**Not in v1** (Kayra, 2026-12-02): edge speed comes with the v2 file format. When it does, it is an
optional field with default 1, so every v1 file keeps loading and running exactly as before (see
"The file format version" under "How a graph is stored").

Every edge may carry a whole-number **speed** next to its whole-number delay. Default speed 1. An
edge's length is then **length = delay x speed**, always a whole number; it is worked out when needed,
never stored. **The core rules ignore speed completely; only law switches read it.** The first is the
"fit-momentum" switch under "Later: law switches and experiments", where momentum = mass x speed. The composer pads paths with
delay, and padding changes only the delay, never the speed, so padding a path for timing never
changes priority.

Kayra offered two ways: (a) store the speed on each edge and work out the length, or (b) store the
length on each edge and work out the speed as length / delay. **Chosen: (a), speed stored** (Claude's
pick, 2026-12-01), for three reasons:
- **Exact.** (a) keeps every number whole: speed is given, length = delay x speed. Under (b) a length
  of 5 over a delay of 2 is a speed of 2.5, so momentum would stop being a whole number, unless lengths
  were forced to be multiples of their delay, which is (a) by another name.
- **Delay 0 works.** Delay-0 edges exist (they land the same tick). Under (b) their speed would be
  length / 0, which has no answer; under (a) a delay-0 edge simply has a speed and length 0.
- **Padding keeps priority.** The composer lengthens a path by raising its delay. Under (a) the speed
  stays put, so priority can't change. Under (b) a fixed length over a bigger delay is a slower
  packet, so padding a wire for timing would change who gets in first, the very thing the
  fit-momentum entry rules out.

Not built yet: it gets built when fit-momentum is tested.

### Node coordinates, for the viewer only (Kayra, 2026-12-01)

Nodes may carry positions in the text format, for the replay viewer and the paper's figures. **The
simulator never reads them**, so no geometry enters the physics, moving a node can never change a
run, and "No geometry" at the top of this README stays true. Not built yet: it gets built with the
viewer's next round. Until then the viewer places nodes by itself, and dragging a node in the page is
not saved.

### Agents remember only through orbs (Kayra, 2026-11-26)

An agent sees the orbs at its own nodes and changes its own weights, with no private memory from one
tick to the next: its whole mind is a fixed rule such as "if my node holds 2, raise this give".
Everything a machine remembers lives in the graph as orbs. Without this rule one agent could compute
anything in its head and use the graph as a screen, which would prove nothing about the graph.
