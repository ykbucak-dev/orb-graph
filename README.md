# orb graph

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24758018.svg)](https://doi.org/10.5281/zenodo.24758018)

The machine side of Persistent World: the same orb physics, with the map taken away. No visuals,
no game, no server. It is built for computers to search, as fast and simple as possible.

## Credits

Designed by Kayra; code written with Claude Code (Anthropic), under his design and review.

## How to cite

If you use orb graph, please cite it with the metadata in [`CITATION.cff`](CITATION.cff) (GitHub's
"Cite this repository" button reads it). The DOI is
[10.5281/zenodo.24758018](https://doi.org/10.5281/zenodo.24758018) (archived on Zenodo).

## License

Apache License 2.0: see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).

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
found a memory, and the memory cell below was designed by hand in minutes, because exact physics
lets you calculate what a contraption will do before running it. So both humans and machines build,
and machine automation (search, checker, compiler) stays a strong, nearly essential tool rather than
the only way in.

The rule that keeps this from repeating Persistent World's mistakes (orbs spawning, a sandbox locked
to fixed cells): **one file format, two authors.** A graph is a plain file (its nodes, weights,
rears, wells, delays). Humans write it, the search writes it, and the simulator only ever reads it.
An editor never gets rules of its own, and the physics never bends for an editor.

What gets built, cheapest and most useful first:
1. **A text format humans can write**, like a netlist (the text files electronics engineers use to
   describe circuits for simulators). The memory cell would read almost as it does below:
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
   cell below, put in the code as a hand-built part and as a seed piece, with a test of whether the search can find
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
   research goal's constructive proof).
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
runs now, and "Edge delays, built" below has the readings Claude made and the first measurement. The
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

## The hand-built memory cell (2026-11-26)

The growing search never found a memory, so one was designed by hand. It works on the official
rules (`pushback+fit+inlet`), with 6 nodes, no wells and pulse 3:

```
S  --2--> M (rear: drain),   S  --1--> G
R  --2--> M (rear: drain),   R  --1--> R2,   R2 --1--> M
Rd --3--> M (rear: exit)
M  --3--> G          (G is a ground node: no gives, it keeps everything)
```

M holds the bit: 2 orbs = 1, empty = 0 (M's threshold is 3).
- **Set:** S sends 2. An empty M takes them; an M already holding 2 has room for only 1, so the
  packet doesn't fit and drains away. Setting twice changes nothing.
- **Read:** Rd sends 3. Bit 0: the 3 fits exactly, M fires into ground and is empty again, silent.
  Bit 1: room 1, the 3 is refused and bounces out through its rear, the exit: that is the answer,
  and M is untouched.
- **Reset:** R sends 2 now and 1 a tick later (through R2). Bit 1: the 2 is refused, the 1 fits, M
  reaches 3 and fires into ground. Bit 0: the 2 and then the 1 go in, M reaches 3 and fires. Either
  way M ends empty.

It passes the official and held-out memory scripts, and 500 of 500 longer random scripts (30
events, waits up to 99 ticks, start-ups up to 60 ticks), with the books balanced every tick. Its
label is blind-controlled ("orbs fed"), like every gate. Its graph file is `parts/hand-built.json`
(2026-11-30). Its Read answers by a bounce out of the exit, so for the library it gets an output port
(`parts/derived.json`, 7 nodes, delay 2), and then it meets the signal standard at m = 3 on a clock of
12. It is not a seed piece for the search yet. Its ground G misses the no-ground check (2026-12-02), so
the library memory is now the version with a **busy sink** in place of G (see "The no-ground check").

## The signal standard (decided by Kayra, 2026-11-30)

The tests ask only whether *any* orb comes out in an answer window. To chain parts, one part's output
must be a proper input for the next. The **signal standard** says what that takes. It was proposed in
PRs #13 and #14 and decided by Kayra on 2026-11-30 (the "Decided" list below); `orbgraph/standard.py`
checks it.

**The setting.** Every part of the library uses one pulse size, **m = 3**. Events arrive only on the
ticks of a **system clock**: every P ticks, counted from tick 0, the tick every well counts from, so
the wells of one build are in step by construction (synchronous logic). The test's boot of 64 ticks
is rounded up to a multiple of P, so the first event is on the clock. **P must be in every part's
"clocks that work"** (the checker tries every P from 1 to 24 with the six checks). The library (one
canonical part per function, below) works on **P = 3k from 12, checked to 24**, with the NOT's well
matched to P. **P = 12** is the checker's default (`--clock`).

**The six checks**, with events on the clock:

1. **Right answers**: every answer right (gates and memory: silent in every wait). The answer to an
   event is what comes out in its clock period.
2. **Exactly m**: every "on" answer is exactly m orbs; a **gain-k** part (decision 6) puts out
   exactly k x m.
3. **One tick**: those orbs come out in the same tick, as one pulse.
4. **One fixed delay**: the same number of ticks after the event for every event kind and every
   script (0 = the tick the input lands). A part further down a chain can't know which input caused a
   pulse, so the timing must not depend on it.
5. **Clean reset within the clock period**: before the next event can arrive (P ticks later), the
   part is back in exactly the state it would be in if only the events that change its logical state
   had happened. For a gate or NOT that means no event at all; for a memory, only a Set of a 0 and a
   Reset of a 1. The checker runs an "ideal twin" of the part next to it, fed only those events, and
   compares the two states (orbs in every node, orbs in flight, bounces, well phases). Since the
   **no-ground check** (Kayra, 2026-12-02) that includes the orbs in ground nodes (threshold 0): a part
   whose ground fills on an event the twin doesn't get never resets clean (before, grounds were left
   out, since nothing depends on how much they hold; `standard.GROUNDS_IN_TWIN = False` repeats that,
   and every card's protocol says which it used, `grounds_in_twin`). The answer window of the
   search's test (12 ticks; NOT 8) is only a test setting and plays no part here.
6. **Drain outputs**: a refused output packet must never bounce back into the part that sent it.
   **The wiring rule:** when parts are wired together, an edge into the exit becomes an edge into
   the next part with a drain rear. An answer made by a **bounce** (an edge whose rear is the exit,
   as in the memory cell's Read) can't drain: under the rules a refused bounce goes back into its
   sender. Such a part fails check 6 until its bounce goes through an **output port**: one new node O
   with room m that passes what it gets on to the exit (`standard.with_output_port`). O is empty at rest
   and fires the tick it fills, so a port costs one node and one tick of delay. Decided by Kayra
   (2026-11-30): a port, one node and one tick, rather than any change to the physics.

**Refused inputs are allowed** (decision 3): refusal is one of orb graph's own logic operations, and
check 6 makes it safe in a chain. Whether every input is taken at rest is still measured and shown on
each card, as information.

Measured beside the checks, on every card:
- **Cycle time**, the part's rated speed: the larger of the shortest gap between events at which every
  answer is right (gaps 1 to 40, events not on a clock, starting at every well phase) and the settle
  time. **Information only**: it is the part's speed with events off the clock, and it decides
  nothing. Which clocks a part runs on is decided only by "clocks that work": XOR #1 has a cycle time
  of 11 but works at P = 10. (A part that runs on its own clock, like NOT, has no cycle time against
  events that come at any tick: it only works on clocks that match it.)
- **Settle time**: the most ticks any event needed to reach the clean state.
- **Clocks that work**: every P from 1 to 24 at which the part meets the six checks.
- **Library part**: meets the six checks with m = 3.
- **Waste sinks and drained orbs** (Kayra, 2026-12-01; see "Waste sinks" below): the part's waste
  sinks, which must hold nothing on every tick of every check (a part whose sink ever takes an orb
  fails, whatever the six checks say), and the **drained orbs per event kind**: the fired orbs
  refused into a drain rear in the event's clock period (dumps into waste sinks, and in a composed
  part refusals on the wires between parts), and per empty period of a wait (idle). Information
  only, like the cycle time.
- **Orbs spent** (Kayra, 2026-12-01; information only, it decides nothing, like cycle time): for each
  event kind, the orbs taken from the reservoir (inputs and well pumps the graph accepted; a refused
  packet goes straight back and isn't taken) minus the orbs given out of answer exits, beyond what the
  same stretch costs with no event, measured on the clock after the boot. Also the **idle cost** per
  clock period (should be 0 or close). See "Orbs spent per operation" below.

**Scaling.** Under fit with no leak, multiplying every weight, every well's pump and the pulse by a
whole number s gives exactly the same run with s times the orbs, tick for tick: every packet, room and
threshold grows by the same factor, and fit only compares them (`tests/test_standard.py` checks it on
random graphs with rears and wells). So a part made for m = 1 becomes a part for m = 3. This would
**not** hold under the rounded `share` rule (floor(excess x size / arrivals) doesn't scale) or under
`leak-one` (it loses one orb at a time whatever the scale); with `leak-all` it does hold. A part can
only be scaled down when every weight divides.

**Part cards.** `tools/check_parts.py` writes a JSON entry (`<out>-cards.json`) and one readable line
(`<out>-cards.txt`) per part: name, target, kind (plain or gain k), origin, the steps it was derived by,
nodes, m, clock, delay, settle and cycle time, clocks that work, which checks pass, library part,
inputs at rest, the label and what the outside did, the rules and the protocol. Hand-built parts live
in `parts/hand-built.json`; parts derived from others (output port, scaled to m = 3, a retuned well) in
`parts/derived.json`, made by `tools/derive_parts.py`, with the originals left as they were. Every one
goes through the same checker.

### The library and the catalogue (Kayra, 2026-11-30)

The **library** has one canonical part per function, picked by Kayra in `parts/library.json`. The
**catalogue** keeps every part that passes, as alternates with their cards
(`results/part-check/catalogue*` and `results/part-check/not-family*`). `tools/library.py` reads the
cards and writes `results/part-check/library.txt`: each canonical part's card with its alternates
under it, and the clock set of the whole library, **from the canonical parts only**.

| function | canonical part | nodes | delay | settle | clocks that work | why | alternates |
|---|---|---|---|---|---|---|---|
| A AND NOT B | **stopgap until a direct design**: (A XOR B) AND A composed from the refill buffer, the library XOR and the AND by refusal (`parts/composed.json`, Kayra's pick 2026-12-02) | 10 | 3 | 5 | 5-24 | spends 4 / 3 / 10 (hit 2: 18 / 9 / 18) | hits 0 (even clocks 6-24) and 1 (9-24); hit 2 with a waste sink (4 nodes, delay 2, clocks 4-24, 18 / 9 / 18); kept, with a ground: hit 2 as it was |
| XOR | PR #11 xor-on #6, scaled x3 | 3 | 1 | 2 | 2-24 | settle 2, clocks 2-24 | xor-on #1, #3, #4 (#6 was also found as xor-off #5, with wells off: one design, listed once with both origins) |
| memory | the hand-built memory cell with a busy sink in place of its ground (`parts/text/sink-memory.orb`, 2026-12-02) | 7 | 2 | 4 | 4-24 | no ground (the no-ground check); spends 3 per set, reset and read of 0, 0 for a read of 1 | kept, misses the no-ground check: the memory cell with its ground |
| NOT | the NOT family: well 1 orb every k ticks on P = 3k | 3 | 1 | 2k + 2 | 12, 15, 18, 21, 24 (each member its own) | well matched to P | the plain library NOT (the k = 4 member); the m = 2 NOT on P = 12 (meets, but not m = 3) |
| gain 2 | PR #10 hit 4, scaled x3, its ground made a waste sink (2026-12-02) | 4 | 2 | 6 | 6-24 | 6 orbs for A, the first step of a splitter; spends 9 / 3 / 6 | kept, with grounds: hit 4 as it was, the search hook's hits 0 and 1 (port, scaled x3, clocks 9-24) |
| AND | the AND by refusal (`parts/text/refusal-and.orb`, Kayra's pick 2026-12-02) | 5 | 2 | 4 | 4-24 | spends 3 / 3 / 3 (the floor), no wells | search hook hit 15 with a waste sink (spends 9 / 3 / 9); kept, with grounds: hits 13, 14 and 15 as found |
| copy / splitter | the hand-built refill buffer (`parts/text/refill-buffer.orb`, Kayra's pick 2026-12-01) | 2 | 0 | 3 | 3-24 | A in, two 3-orb copies out in one tick, 1 orb spent per input | the A AND NOT B #4 buffer with a waste sink (spends 9); kept, with grounds: that buffer as it was and the splitter (hit 4 with A and B, output cut into 3 + 3) |
| half adder | the half adder by refusal, Kayra's design (`parts/text/sum-carry.orb`, 2026-12-02): sum on exit 0, carry on exit 1 | 5 | 2 | 3 | 3-24 | one collision node, no wells; both answers on the same tick; spends 0 / 0 / 3 (the floor) | none |
| OR | the OR by refusal, Kayra's design (`parts/text/refusal-or.orb`, 2026-12-02) | 4 | 2 | 3 | 3-24 | one collision node, no copies, no wells; spends 0 / 0 / 3 (the floor) | the composed ORs: 12-node refill OR (delay 3, 10 / 4 / 17), the 16-node delay-5 OR with waste sinks (18 / 12 / 33); kept, with grounds: the other 16-node ORs and the 17-node relay OR |

**The whole library works on P = 3k from 12, checked to 24**: 12, 15, 18, 21 and 24 all pass with
the canonical parts. (15 and 21 failed before only because A AND NOT B hit 0, now an alternate, needs
an even clock.) The common clocks from 1 to 24 are exactly those five, since the NOT family has one
member per clock 3k. Clocks above 24 were not checked.

**Library 1.0** (Kayra, 2026-12-02): the library has its own version, apart from v1. v1 freezes the
rules and the file format; the library is the set of canonical parts above and can keep growing. Its
version is in `parts/library.json` (`"version": "1.0"`) and at the top of `results/part-check/library.txt`.
Adding a function or swapping a canonical part makes it 1.1, 1.2, ...; that never changes v1.

**Card files: what the library reads, what is history** (Kayra, 2026-12-02). The cards the library
reads (`tools/library.py` `CARDS`) were all measured again under today's checkers (busy-sink rhythm,
the no-ground check, several exits) by `tools/refresh_cards.py`, with the settings each was made with.
Those files are: `results/part-check/` catalogue, not-family, waste-sinks, refill-buffer, refusal-and,
refusal-or, sink-memory and sum-carry cards; `results/composed/` or, or-refill and aanb cards;
`results/fanout/fanout-cards.json`; and the search hook's `results/grow-standard-small/cards.json` (only
its cards file: the `"standard"` records inside that run's `hits.json` stay as the run saved them).
The full adder's cards (`results/composed/full-adder-cards.json`) were made on 2026-12-02 under today's
checkers too; it is not a library function, so it is not in the refresh. **Every other card file is
history**: `results/part-check/official-rules-cards.json`, `older-rules`, `results/composed/or-delays` and
`or-refill-variants`, `results/fanout/drop-b`, and the cards of every other search run (`results/grow-*/
cards.json`). Each was right for the checkers of its day and says so in its protocol; none is re-made,
and nothing reads them to decide anything.

What the refresh changed: every card gained the `busy_sinks` field (empty for all but the memory cell)
and composed cards their exit map; no canonical part and no alternate changed. The only moves are the
search hook's five candidates with a ground node (A AND NOT B #0 and #1, AND #13, #14 and #15, port,
scaled x3): their old cards were from before the no-ground check, and now they fail it, so they are
listed as "kept, misses the no-ground check" instead of "kept, has ground nodes". (A AND NOT B #0 and #1
were also read as gain-2 candidates before; with the ground counted, the hook no longer sees their gain.
Both are kept either way.)

**Roadmap step 3 is closed (Kayra, 2026-11-30)** with this library: AND, XOR, A AND NOT B, the NOT
family, the memory cell, gain 2, copy / splitter and the OR (the composed OR then; Kayra's 4-node OR by
refusal since 2026-12-02), every one meeting all six checks
at m = 3 (each card is in `results/part-check/library.txt`). Delays differ (1, 2 or 5), each fixed: the
composer **aligns** paths (Kayra, 2026-12-01: every path into a merge point arrives on the same tick,
as early as possible, not "pad to equal"), and every path into a NOT arrives on a multiple of P. **Still open:**
- **A smaller OR: solved (Kayra, 2026-12-02).** The composed OR was 16 nodes and 4 wells because it is
  built only from library parts. The **OR by refusal** (`parts/text/refusal-or.orb`) is 4 nodes and no
  wells: input ports A and B each fire 3 into a collision node C (room 3), C fires 3 into the port P, P
  fires 3 to the exit. The cap is C's room, and different rears keep it from making an XOR: A's edge
  into C has rear P, B's has rear drain. A lone input fits C and reaches P at t + 2; A with B are both
  refused at C, A's echo reaches P on the same tick t + 2, and B's drains. Delay 2, settle 3, clocks
  3-24, spends 0 / 0 / 3 (the floor). It is the library OR; the composed ORs stay in the catalogue.
- **A delay part.** Padding uses relay nodes today (one node, one tick each). Edge delays (PR #19) make
  a delay one number on an edge; a library delay part is needed only if edge delays aren't enough.
- Left out on purpose: the 3-node buffer without B's node (it never settles, `results/fanout/drop-b.txt`),
  the m = 2 NOTs, and parts that meet the checks only at m = 1.

**The catalogue at m = 3, clock 12** (`results/part-check/catalogue*`, every derived part):

| part | derived by | nodes | delay | cycle time | clocks that work |
|---|---|---|---|---|---|
| memory cell | output port | 7 | 2 | 4 | 4-24 |
| A AND NOT B (PR #10 hit 0) | output port, scaled x3 | 5 | 2 | 9 | even clocks 6-24 |
| A AND NOT B (PR #10 hit 1) | output port, scaled x3 | 5 | 3 | 9 | 9-24 |
| A AND NOT B (PR #10 hit 2) | output port, scaled x3 | 4 | 2 | 4 | 4-24 |
| **gain 2:** A AND NOT B (PR #10 hit 4) | scaled x3 | 4 | 2 | 6 | 6-24 |
| XOR (PR #11, 5 graphs) | scaled x3 | 3 | 1 | 2 to 11 | 2-24, 6-24 (two), 10 and 12-24 |
| NOT (quiet search #4) | output port, node 0 and port sized to m = 3 (hand) | 3 | 1 | none (runs on its own clock) | **12 only** (a family: well 1/k works on 3k, below) |

**11 catalogue parts at m = 3**: the memory cell, three A AND NOT B, one gain-2 A AND NOT B, five
XOR and the NOT, every one meeting all six checks on a clock of 12 (126 scripts each). Taking all
eleven together, the only common clock would be 12, and with the NOT matched to P, 12, 18 and 24 (A
AND NOT B hit 0 needs an even clock). That is why the clock set now comes from the canonical parts
only. 12 also suits every part: every well period 1 to 4 divides it, so every well is at the same
phase at every event.

**Gain 2 (decision 6).** PR #10's A AND NOT B hit 4, scaled to m = 3 and checked in gain-2 mode,
puts out exactly 6 orbs in one tick, 2 ticks after A, cleanly, on every clock from 6 to 24. It is the
first gain part: a splitter is a gain-2 part whose output divides into two m-packets.

**The library NOT (hand-sized, decided by Kayra 2026-11-30).** The 2-node NOT from the quiet search
answers with a bounce, so it gets an output port. Its well sends 1 orb every 4 ticks; with no input,
each orb bounces into the port, and the port fires when it is full. So **the port's room sets the
pulse size**, and no scaling is needed. Two rooms go from 2 to 3 and the well is left alone: node 0's
room (so it takes a 3-orb input) and the port's room and its give to the exit; pulse 3. The graph,
port included: weights `[[3,0,0,0],[1,0,0,0],[0,0,0,3]]`, rears `[[-2,0,0],[3,0,0],[0,0,0]]`, wells
`[[0,0],[1,4],[0,0]]`. Its origin says "derived, with a hand step". It meets all six checks on P = 12:
126/126 scripts, 1764/1764 clean events, delay 1, settle time 10. **Settle 10 out of 12 is tight**:
it leaves only 2 ticks of margin, so any change that slows it at all breaks it on this clock (on
larger clocks the margin grows, see the family below).

**The general rule:** a clocked NOT like this one answers once every (port room) x (well period)
ticks, so with a port of room 3 it needs a well period of P/3, and it only works on that one clock
(the m = 2 version with a well every 4 ticks works only at P = 8; a well of 1 orb every 2 ticks would
work at P = 6). It doesn't fit a clock, it sets one.

**The NOT family (Kayra, 2026-11-30; `parts/not-family.json`, `results/part-check/not-family*`).**
The library NOT is a family, not one part: with a well of 1 orb every k ticks (port room 3) it is
made for P = 3k. Each variant is a derived part with the step "well matched to P = 3k" and a `clock`
of its own, which the checker uses instead of `--clock`. Checked for k = 4 to 8:

| well | clock P | meets all six | delay | settle | margin (P - settle) | clocks that work (1-24) |
|---|---|---|---|---|---|---|
| 1 every 4 | 12 | yes | 1 | 10 | 2 | 12 |
| 1 every 5 | 15 | yes | 1 | 12 | 3 | 15 |
| 1 every 6 | 18 | yes | 1 | 14 | 4 | 18 |
| 1 every 7 | 21 | yes | 1 | 16 | 5 | 21 |
| 1 every 8 | 24 | yes | 1 | 18 | 6 | 24 |

All five pass, and each works only on its own clock. The settle time is 2k + 2, so the margin
(k - 2 ticks) grows with the clock. With the canonical parts, **the library works on P = 3k from
12, checked to 24** (see "The library and the catalogue"). Nothing picks the well automatically yet:
a build chooses P and uses the matching NOT.

The two m = 2 versions (port only, on P = 8; port and a well every 6 ticks, on P = 12) stay in
`parts/derived.json` as they were, as history: neither is a library part, since their pulse is 2.

### Waste sinks: no orbs piling up in grounds (Kayra, 2026-12-01; `orbgraph/sinks.py`, `parts/waste-sinks.json`)

**The problem.** Some edges exist only to make a node's threshold right: the gain-2 buffer's node 1
needs 9 orbs to fire and gives 6 back to node 0, so the other 3 must go somewhere. They went into a
**ground node** (threshold 0), which takes every packet and keeps it forever. Every input event put 9
orbs into each buffer's ground, the AND put 3 to 9 into its own, and after 280 ticks of the first
official OR script the composed OR's three grounds held 96, 105 and 96 orbs.

**The fix, decided by Kayra** (design 2 of two proposed, over a labelled "waste exit"; no rule changes,
no new field in the part file): each ground becomes a **waste sink**. It gets one self-loop of weight 1,
so its threshold is 1 and its **room is 1**. Every dump packet is 3 orbs (the library's m), and under
fit a packet is never split, so the sink refuses it. Every edge into the sink gets a **drain rear**, so
the refused orbs go straight back to the reservoir. The AND's bounce that used to land in its ground
(a rear pointing at it) goes to a drain directly, since a sink that refused a bounce would send it
back into its sender. The sink never holds an orb.

**Why nothing else changes.** With a drain rear, the sender of a packet never learns whether it was
taken or refused: its orbs are gone either way. So the part answers exactly as before, tick for tick
(`tests/test_sinks.py` runs the old and new AND, buffer and OR side by side for 3000 ticks with random
inputs: every exit and every other node agree on every tick, and the grounds' 1000+ orbs become 0 in
the sinks). The checker gives the same cards: the same answers, exactly m, delays (the OR still 5),
settle and cycle times and clocks that work.

**Tested, not assumed.** The design only works while every packet into a sink is 2 orbs or more (a raw
m = 1 search hit would fill its sink). So the checkers watch every waste sink on every tick of every
check (`sinks.WatchedBatch`: nothing stored in it, nothing in flight out of it, nothing pushed back to
it): `check_parts.py` (the six checks, the clocks that work, the cycle time, inputs at rest) and
`check_hits.py` (through `evolve.exact_details`) fail a part whose sink ever takes an orb, and say on how
many ticks. The m = 1 AND with a sink is the test case that must fail.

**How a sink is recognised**: from the graph alone, like a threshold, never stored as data. A node whose
only edge is a self-loop, with no well, not an input, with at least one edge coming in and every edge
coming in having a drain rear, and no rear pointing at it. The text format marks sinks in its
thresholds comment and with a `# waste sinks:` comment line; the viewer writes "waste sink" under the
node (dotted ring); run files list them (`waste_sinks`), so nobody reads them as junk.

**Drained orbs on the cards.** Every card now reports the drained orbs per event kind (fired orbs
refused into a drain rear, in the event's clock period) and per empty period of a wait. On clock 12:
the AND drains 9 for A and AB and 3 for B, the buffer 9 per input, the OR 18 for A, 12 for B and 33 for
both, and all three drain 0 when idle. It decides nothing; it feeds the cost-per-operation work.

`tools/derive_sinks.py` makes the AND and the buffer with sinks (`standard.with_waste_sinks`) into
`parts/waste-sinks.json`, `tools/compose.py` rebuilds the OR from them (`parts/composed.json`, last
entry), and the library points at the three. The originals stay in the catalogue.

### Fan-out: the splitter and the gain-2 buffer (Kayra, 2026-11-30; `results/fanout/`)

**A part with several outputs** has one exit per output, and each output has its own target (its own
truth table, `"outputs"` in the part file, one per exit). A splitter is the case where every output
has the same target; a half adder (XOR and AND) or a memory cell with Q and not-Q will need different
ones. The checks, decided by Kayra: every exit answers right; every "on" output is exactly m (gain k:
k x m) in one tick, and nothing on "off"; all outputs share one fixed delay (check 4); drain is check 6
run on every exit edge. A part with one exit is checked exactly as before.

**The splitter (option A, chosen).** Hit 4's answer is one edge of 6 from node 2 to the exit. Cutting
that edge into two edges of 3, to exit 0 and exit 1, is the whole splitter: no new node. Node 2 fires
once per answer and an edge always carries exactly its weight, so each exit gets 3 in the same tick.
Checked at m = 3 on a clock of 12 (126 scripts): all six checks on both exits, delay 2, settle 6,
cycle time 6, clocks that work 6-24. A library part.

**Option B, measured and not chosen:** a splitter node S of room 6 after hit 4, giving 3 and 3. Same
results, but one more node and one more tick (delay 3) for nothing.

**The gain-2 buffer, the fan-out part for any signal.** Hit 4 with input B never wired (its node stays:
nodes 0 and 2 still feed node 1, and it fires as often as node 0), checked as a `copy` target: A in, an answer out, silent on an empty period and
in every wait (it uses NOT's scripts, events A and "-", with the gates' silent waits). Node 1 doesn't
need B to behave. As one exit putting out 6 (gain 2) and as two exits of 3 + 3: all six checks, delay
2, settle 6, cycle time 6, clocks that work 6-24. Library parts. Wired after any part, it turns one
m-pulse into two, two ticks later.

**Without B's node, it fails** (Kayra asked, 2026-11-30): removing node 1 also removes the edges
0 -> 1 and 2 -> 1, so nodes 0 and 2 get lower thresholds and the machine changes. As copy, 6 out and
3 + 3: 0 of 126 scripts right, never settles, no clock works (`results/fanout/drop-b.txt`). The
buffer stays the 4-node part.

Made by `tools/derive_fanout.py` (`parts/fanout.json`); `copy` is a target of the checker only, not of
the searches.

### The composed OR (Kayra, 2026-11-30; `tools/compose.py`, `parts/composed.json`, `results/composed/`)

The first composition test, and the first OR that puts out exactly m for A and B together.
`tools/compose.py` wires parts into one graph by the wiring rule: every part keeps its nodes, edges,
rears and wells; a wire turns every edge into a part's exit into an edge into the next part's input
node, same weight, with a **drain** rear; unwired exits become the composed part's exits. It adds no
rule of its own and writes the same file format as every part. A wire costs one tick.

The composed OR (17 nodes): A and B each go into a gain-2 buffer cut into 3 + 3 (`parts/fanout.json`),
one copy to the library XOR (delay 1) and one to the AND picked from the search hook (hit 15 of
`results/grow-standard-small`, delay 2). XOR's answer goes through one relay node of room 3 to match
AND's delay, then both go into one output port of room 3. XOR answers A alone or B alone, AND answers
both together, so they never meet in the port.

Checked like any part (`tools/check_parts.py parts/composed.json --clock 12`): **all six checks**,
126/126 scripts, exactly 3 orbs in one tick for A, B and A with B, **delay 6** for every event (buffer 2,
wire, AND 2 or XOR 1 + relay, wire, port), **clocks that work 6-24** (12 included). Settle: 6 under the
pipelined reading (every part inside settles within 6); 8 for the whole graph under the old window
reading, which gave clocks 8-24.
The delay adds up exactly as the parts' delays plus one tick per wire, which is what the composer
will need to pad paths. It is big for an OR (17 nodes, 4 wells) because it is made only of library
parts. The smaller OR came later: Kayra's 4-node OR by refusal (2026-12-02, see "The OR by refusal").

### The composed OR with edge delays (Kayra, 2026-11-30 and 2026-12-01; `python tools/compose.py --delays`, `results/composed/or-delays.txt`)

A wire can now carry a delay (`(part, exit, part, input, delay)`, 1 when left out, so every older
composition is the same graph as before, with no delay columns). Kayra asked for the OR rebuilt with a
delay-2 wire in place of the relay node and delay-0 wires out of the output ports. The only port wired
into another part is AND's (the final port feeds the exit, where delay 0 and 1 count the same). Each
variant was checked like the original (clock 12, official + held-out + 100 fresh scripts):

| variant | nodes | delay | settle (pipelined / old window) | clocks | verdict |
|---|---|---|---|---|---|
| today's OR: XOR + relay, every wire 1 | 17 | 6 | 6 / 8 | 6-24 | meets all six |
| XOR wire 2 (no relay), AND port wire 0 (as asked) | 16 | - | 6 / - | none | **fails**: right answers, one tick, fixed delay |
| XOR wire 2 (no relay), AND port wire 1 | 16 | 6 | 6 / 8 | 6-24 | meets all six |
| XOR wire 1 (no relay), AND port wire 0 | 16 | **5** | 6 / 8 | 6-24 | meets all six |

- The literal ask fails because the two paths no longer match: the delay-0 port wire makes AND's
  answer one tick earlier, and the delay-2 wire keeps XOR's where it was, so A with B answers 2 ticks
  before A or B alone (590 wrong answers). Padding is always relative: shortening one path means
  shortening the other.
- The relay node is exactly a delay-2 wire (one node fewer, same delay 6, same settle).
- The delay-0 port wire saves exactly the wiring tick, as predicted: delay 6 -> 5, once the XOR wire
  is shortened to 1 to match. **This 16-node delay-5 OR is the library OR** (Kayra, 2026-12-01).
- **The composer's rule is "align"** (Kayra, 2026-12-01): every path into a merge point arrives on
  the same tick, as early as possible. Not "pad to equal".

**Delay-0 buffer wires too** (Kayra's follow-up, 2026-12-01): the four buffer-to-gate wires set to 0
on both paths, so both stay aligned:

| variant (buffer wires 0) | nodes | delay | settle (pipelined) | clocks | verdict |
|---|---|---|---|---|---|
| XOR wire 2, AND port wire 1 | 16 | 5 | 6 | 6-24 | meets all six |
| XOR wire 1, AND port wire 0 (aligned) | 16 | **4** | 6 | 6-24 | meets all six |
| XOR wire 0, AND port wire 1 | 16 | - | 6 | none | **fails** (paths 2 ticks apart) |
| XOR wire 0, AND port wire 0 | 16 | - | 6 | none | **fails** (paths 1 tick apart) |

- **Delay 4 is the lowest that meets the standard**, and the lowest this design can reach: with every
  wire on AND's path at 0, the answer takes the buffer's 2 ticks plus AND's 2 ticks. XOR answers one
  tick faster than AND, so its wire must stay at 1 to arrive on the same tick; at 0 the paths split.
- `parts/composed.json` holds all three that pass (17-node relay OR, the library OR at delay 5, this
  delay-4 OR as an alternate); `python tools/compose.py --delays` checks all eight variants.
- Settle doesn't change: 6 under the pipelined reading (every part inside still settles within 6),
  8 under the old window reading. (The "settle 8" quoted for today's OR is the old window figure.)

### Orbs spent per operation (Kayra, 2026-12-01; `tools/part_cost.py`, `results/part-check/cost.txt`)

Every operation takes orbs from the reservoir (the input packets and the well pumps the graph
accepts) and gives some back as the answer. What doesn't come back as the answer is **spent**: it
went into a ground node (threshold 0, kept forever) or into a drain (a refused packet whose rear is a
drain, back to the reservoir: the way PR 1's waste sinks send spent orbs home). `standard.orbs_spent` measures it for every event
kind: one run with the event on a clock tick after the boot, minus the same run with no event, over 64
ticks, tried on 6 successive clock ticks (a value that changes with the tick is shown as a range). A
memory's events are measured in each stored state ("S on 0", "S on 1", ...). The idle cost is an empty
run of 24 clock periods, per period. It is on every card (`orbs_spent`) and decides nothing. A NOT's
empty period is its idle (3 pumped, 3 out: 0); its A costs the 3 well orbs that didn't come out.

Every exit is an answer exit (Kayra picked waste sinks over a waste exit, 2026-12-01). `sim.Batch` gained one record next to
`refused_inlet`: `refused_pump`, the well packets refused this tick. It is a record only, no rule.

Measured on clock 12 before any rebuild (`results/part-check/cost.txt`, every idle cost 0):

| part | A | B | AB | where the spent orbs go |
|---|---|---|---|---|
| composed OR (library, 16 nodes) | 18 | 12 | 33 | grounds 18 / 12 / 27, AB also 6 into drains |
| A AND NOT B hit 2 (library) | 18 | 9 | 18 | grounds 6 / 3 / 6, the rest into a drain rear |
| AND hit 15 (library) | 9 | 3 | 9 | grounds |
| gain-2 buffer and gain-2 part | 9 | (3) | (6) | grounds (buffer: A only) |
| XOR #6 (library) | 0 | 0 | 6 | drains |
| memory cell | S 3, R 3, Rd on 0: 3, Rd on 1: 0 | | | grounds and drains |
| NOT family (every k) | A 3 | | | drains |

Each OR operation spends 12 to 33 orbs to give 3: two gain-2 buffers (9 each for the input they get),
then the XOR or the AND. The gain-2 buffer is the first to make cheaper.

#### A cheaper gain-2 buffer, by hand (2026-12-01; `parts/text/refill-buffer.orb`, `results/part-check/refill-buffer.txt`)

The library buffer spends 9 orbs per input (it pumps 15, gives 6). The least any copy part can spend is
0: the answer is 6, the input brings 3, so a well only has to add 3. Why one node can't do it: a node
A that fires 3 + 3 has room 6; to fire on the input's 3 it must rest holding 3 (room 3). A refill packet
that tops A back up to 3 would also fit at rest (3 fits a room of 3) and fire A with no input. Under
fit a packet goes in whole or not at all, so the refill has to be **bigger than the input**: A gets one
extra orb of threshold (7: 3 + 3 + 1) and rests holding 4 (room 3), and the refill is one packet of 4.

The design, two nodes: **A** (the input node, threshold 7: 3 to exit 0, 3 to exit 1, 1 to G with rear
drain) and **G** (threshold 4: 4 to A, well 4 every tick). At rest G throws its 4 at A every tick, A
refuses it (room 3), the packet bounces back into G and G fires it again: the refill circulates and
takes nothing from the reservoir (G is full, so every pump is refused). When the input lands, A takes
the 3 (and refuses that tick's 4), fires 3 + 3, and the next tick takes G's packet: back to 4. A's
extra orb reaches G the tick G's returned packet fills it, so it drains. That one orb is the only cost.

Checked like any part (`check_parts.py parts/hand-built.json --only 1`, clock 12, 126 scripts): all six
checks, **spent 1 per input (was 9), delay 0 (was 2), settle 3 (was 6), cycle time 3, clocks that work
3-24 (was 6-24)**, idle 0, every input taken at rest. **Kayra made it the library buffer (2026-12-01)**;
the A AND NOT B #4 buffers (with a ground and with a waste sink) stay in the catalogue.

**The floor.** 1 orb per input is the floor for this design: its refill packet must be bigger than an
input, so A holds one orb more than it gives out, and that orb drains. Whether any gain-2 buffer under
fit can spend less (the true floor, between 0 and 1) is an open question.

**The OR rebuilt with it** (Kayra, 2026-12-01; `tools/compose.py` `composed_or_refill`,
`results/composed/or-refill.txt`): the same wiring as before (XOR wire delay 1, wire out of AND's port
delay 0), the waste-sink AND, a refill buffer on A and on B. The buffer feeds both paths, so they stay
aligned. Checked fresh on clock 12 (126 scripts): all six checks, **12 nodes (was 16), delay 3 (was 5),
spends A 10, B 4, A+B 17 (was 18 / 12 / 33)**, exactly what adding up the parts gives (buffer 1 per input
plus the AND's 9 / 3 / 9 and the XOR's 0 / 0 / 6), idle 0, settle 4, cycle time 4, clocks that work 4 and
6-24 (P = 5 fails; the library's clocks P = 3k from 12 all work). With delay-0 buffer-to-gate wires
(aligned too): delay 2, clocks 4-24, same costs; checked as an alternate in
`results/composed/or-refill-variants.txt`, not picked.

#### A cheaper AND, by hand (2026-12-01; `parts/text/refusal-and.orb`, `results/part-check/refusal-and*.txt`)

The floor for an AND: an input that lands alone can't be refused at the door (A's node can't know
whether B came too in the same tick), so its 3 orbs are taken and can never come out: **3 for A, 3 for
B, and 3 for A with B** (6 in, 3 out). The library AND (hit 15 with a waste sink) spends 9 / 3 / 9.

The design uses refusal, not a refill: five nodes and no wells. A and B (room 3) each pass their 3 to
M (room 3), with rear C. One packet alone fits M, which fires it into the waste sink S, so it drains.
Two packets together are 6 orbs for a room of 3; fit refuses both (two packets of the same size go in
together or not at all), and their rear sends them to C (room 6), which fires 3 to the exit and 3 into
the sink. Checked: `check_parts.py parts/hand-built.json --only 2` (126 scripts, clock 12) all six
checks, **3 / 3 / 3 spent (the floor), delay 2, settle 4, cycle 4, clocks 4-24 (the same delay and clocks
as the library AND)**, idle 0, every input taken at rest; `check_hits.py` passes it (300 fresh scripts per
setting, boots 64/80/120, waits up to 99, boot scan 0-120). **The library AND since 2026-12-02** (Kayra's pick).

#### A cheaper A AND NOT B, composed (2026-12-01; `tools/compose.py` `composed_aanb`, `results/composed/aanb*.txt`)

The floor: A alone 0 (3 in, 3 out), B alone 3, A with B 6 (no answer, so all 6 input orbs are spent).
The library A AND NOT B (hit 2) spends 18 / 9 / 18. No direct design with the refill or the refusal
trick was found: one room-3 node with A and B refuses both together, but B alone fits it just as A
alone does, and a node can't tell whose packet it took. So this one is composed from the cheap parts,
**A AND NOT B = (A XOR B) AND A**: A goes into a refill buffer; one copy meets B at the library XOR, the
other meets the XOR's answer at the AND by refusal. Aligned: the buffer's wire into the XOR has delay
0 (to meet B, which lands on the XOR directly), the XOR's wire into the AND delay 0, the copy's wire
into the AND delay 1. Checked: all six checks (126 scripts, clock 12), **spends 4 / 3 / 10 (was 18 / 9 /
18)**, 10 nodes (was 4), delay 3 (was 2), settle 5, clocks 5-24 (was 4-24), idle 0; `check_hits.py`
passes it. Bigger and slower than hit 2, cheaper to run. **The library A AND NOT B since 2026-12-02, as a stopgap until there is a direct design** (Kayra); its card says so.

#### The OR by refusal, Kayra's design (2026-12-02; `parts/text/refusal-or.orb`, `results/part-check/refusal-or*.txt`)

Kayra's reading of the AND by refusal: one collision node does XOR (a lone packet is taken) and AND (a
pair is refused) at once, so an OR needs no copies. Four nodes, no wells: input ports **IA** and **IB**
(room 3) each fire 3 into **C** (room 3); C fires 3 into the port **P**, which fires 3 to the exit. IA's
edge into C has rear P; IB's has rear drain (if both rears went to P, the two equal echoes would be
refused together at P and it would be an XOR). A lone A or B: C takes it (tick t + 1) and fires into P,
which fires out at t + 2. A with B: C refuses both at t + 1; A's echo reaches P at t + 2, the same tick,
and B's drains. Checked: all six checks (126 scripts, clock 12), **spends 0 / 0 / 3 (the floor), delay 2,
settle 3, cycle 3, clocks 3-24**, idle 0, every input taken at rest; `check_hits.py` passes it (boot scan
right after every boot 0-120). It replaced the composed OR in the library (Kayra, 2026-12-02); the
composed ORs stay in the catalogue.

#### The half adder by refusal, Kayra's design (2026-12-02; `parts/text/sum-carry.orb`, `results/part-check/sum-carry*.txt`)

The OR by refusal's collision node, with its two answers kept apart: two exits, **sum** (A XOR B) on exit
0 and **carry** (A AND B) on exit 1. Five nodes, no wells: input ports A and B (room 3) each fire 3 into
C (room 3); C fires 3 into the sum port S, which fires 3 out of exit 0. A's edge into C has its rear on
the carry port K, which fires 3 out of exit 1; B's edge into C has a drain. A lone A or B fits C: C fires
at t + 1, S at t + 2, sum out at t + 2. A with B: C refuses both at t + 1, A's echo reaches K at t + 2,
carry out at t + 2, and B's drains. **Both answers come out on the same tick: delay 2 for sum and carry
alike**, so it passes the fixed-delay check across both exits. Checked with `check_parts.py`: all six
checks (126 scripts, clock 12, every exit judged by its own target), exactly 3 orbs in one tick on each
answering exit, settle 3, cycle 3, **clocks 3-24**, **spends 0 / 0 / 3** (A / B / A with B; the 3 is B's
drained packet, the floor: two inputs in, one m out), idle 0, every input taken at rest. **It passes
`check_hits.py`** too, since that takes parts with several exits (see below): official 6/6, held out
20/20, 300 of 300 fresh scripts at every boot (64, 80, 120) and wait (24, 48, 99), and the boot scan right
after every boot from 0 to 120 (`results/part-check/sum-carry-hits.txt`). **It is the library half adder**
(Kayra, 2026-12-02): a new function in `parts/library.json`, sum on exit 0, carry on exit 1.

#### check_hits on parts with several exits (Kayra, 2026-12-02)

`check_hits.py` used to refuse a part with more than one exit. Now it checks one the same way as any hit:
the official and held-out scripts, 300 fresh scripts for every boot and wait, and the boot scan, with
**each exit judged by its own truth table** (the part's `"outputs"`, one target per exit) on the same
scripts, and every exit silent in the waits (`evolve.exact_details(..., outputs=...)`,
`experiments.run_script(..., all_exits=True)`). A one-exit hit is checked exactly as before. Nothing with
several exits counts as found until it passes. The test case that must fail: the half adder with its two
exits labelled the wrong way round (`tests/test_check_hits_exits.py`). The refill buffer passes too
(`results/part-check/refill-buffer-hits.txt`); the boot scan got copy events (A, and no signal) for it.

#### The full adder, composed (Kayra, 2026-12-02; `tools/compose.py` `composed_full_adder`, `results/composed/full-adder*.txt`)

Two half adders and the OR by refusal, wired by the composer: the first composition with a two-exit part.
Three inputs A, B and C (the carry in); sum (A XOR B XOR C) on exit 0 and carry (two or three of them) on
exit 1. Counting from an event landing on the input ports at tick t:
- half adder 1 takes A and B. Its sum (exit 0) goes to half adder 2's A over a wire of delay 1, landing at
  t + 3. C goes through a relay node whose wire into half adder 2's B has delay 3, so it lands at t + 3 too.
- half adder 1's carry (exit 1) goes to the OR's A over a wire of delay 4 and lands at t + 6, the same tick
  as half adder 2's carry (its exit 1, wire delay 1). The two carries can never both be on, so the OR
  never sees them together.
- half adder 2's sum (exit 0) goes through a second relay over a wire of delay 3, so it comes out at t + 8,
  the same tick as the OR's answer: one fixed delay for both exits, as the standard asks.

**The exits: what went wrong first.** The composer used to number the composed part's exits in part order,
then exit order. Here that put the OR's answer (the carry) on exit 0 and the sum on exit 1, the wrong way
round, and nothing complained. `compose(..., exits=[...])` now says which (part, exit) becomes each exit of
the composed part, and it must name every unwired exit once. The composer also refuses a wire from an exit
a part doesn't have, to an input it doesn't have, or an `outputs` list that doesn't name every unwired
exit. The full adder uses `exits=[("pad", 0), ("or", 0)]`, and each of its exits is judged by its own
truth table.

**Checked**: `check_parts.py` all six checks (126 scripts, clock 12), exactly 3 orbs in one tick on each
answering exit, **delay 8 for every event on both exits**, settle 4, clocks 4-24 (cycle time 9, information
only), every input taken at rest; `check_hits.py` passes it (300 of 300 fresh scripts at every setting,
boot scan right after every boot 0-120). 16 nodes, no wells. Its targets are two new check targets,
`SUM3` and `CARRY3` (`experiments.ADDER3_NAMES`, events A, B, C, AB, AC, BC, ABC, every one at least once
per script; final for v1 like every protocol).

**Cost: it adds up from the parts.** Spent: A, B or C alone 0; any two 3; all three 3; idle 0. From the
parts: a lone input passes through half adders and relays for nothing. Two inputs that meet at a half
adder drain one packet (3) and the carry goes on alone (the OR takes a lone packet for nothing). All three:
half adder 1 drains B's 3 and sends a carry; half adder 2 gets C alone and sends the sum; the OR gets one
carry: 3. Every spent orb is drained, none kept.

### The no-ground check (Kayra, 2026-12-02; `tests/test_no_ground.py`)

**The check.** A ground node (threshold 0) keeps every orb it takes, so a part that dumps into one piles
orbs up forever. The clean-reset check (check 5) now counts the orbs in ground nodes when it compares a
part with its ideal twin (`standard.GROUNDS_IN_TWIN`, `standard.twin_state`). A ground that fills on an
event the twin doesn't get (every gate event, a memory's reads and repeated sets) never matches again,
so the part misses "clean reset"; the card says which ground nodes did it ("keeps orbs in ground nodes
...", and a note). A ground the twin fills the same way (during the boot, say) is not caught: it is the
ground growth caused by the events that the check is about. It costs nothing extra to run.

**What it caught.** Re-checking every card file: exactly the three library parts that still had a ground
(the memory cell, A AND NOT B hit 2 and the gain-2 part #4) and the older parts with grounds: the three
fan-out parts made from hit 4 (the splitter and both gain-2 buffers before their waste sinks), and the
three composed ORs with grounds (the 17-node relay OR and two 16-node delay ORs). Everything else passes
as before, the library still works on P = 12, 15, 18, 21 and 24. The search hook's AND hits 13 to 15 and
A AND NOT B hits 0 and 1 have grounds too; their cards are from before the check and were not re-run.

**The three rebuilt**, each passing `check_parts.py` (all six checks, 126 scripts) and `check_hits.py`:
- **A AND NOT B hit 2 and the gain-2 part #4**: their grounds made waste sinks (`tools/derive_sinks.py`,
  `parts/waste-sinks.json`). Same answers and costs (18 / 9 / 18 and 9 / 3 / 6 spent), delay 2; hit 2
  clocks 4-24, gain 2 clocks 6-24. The gain-2 part with a sink is the library gain 2 now.
- **The memory cell, small redesign** (`parts/text/sink-memory.orb`): its ground took single orbs (S's
  extra 1 on a set), which a waste sink (room 1) would take. G is replaced by a **busy sink K**: a node
  with a self-loop of 2 and a well of 1 every tick. Once the well has given it 2 orbs (during the boot) it
  throws its own packet of 2 at itself every tick, and that packet lands every tick, so K's room is always
  filled first by it (fit: biggest packet first). Every other packet into K, S's 1, M's 3 and its own
  well's 1, is refused; the edges into K have drain rears, so S's and M's orbs go straight back to the
  reservoir, and a refused well packet is never taken. It answers exactly like the old cell: delay 2,
  settle 4, clocks 4-24, the same costs (3 for every set, reset and read of 0; a read of 1 spends 0),
  idle 0. 7 nodes and one well. It is the library memory now.

**The sink guards** (Kayra, 2026-12-02; `orbgraph/sinks.py`). Both kinds of sink are watched by both
checkers (`check_parts.py` through `standard.boot_part`, `check_hits.py` through `evolve.exact_details`)
on every tick, and a sink that ever leaves its state fails the part ("a sink left its state", counted in
`sink_filled`):
- a **waste sink** must stay at 0 on every tick from the first: nothing held, nothing in flight out of
  it, nothing pushed back to it (as since 2026-12-01);
- a **busy sink** must keep its rhythm: from the first tick it holds its packet (stored plus in flight out
  of it equals its self-loop's weight w), exactly w orbs belong to it on every tick, and it must be in that
  rhythm by the end of the boot. A busy sink is recognised from the graph like a waste sink: its only edge
  is a self-loop of 2 or more, it has a well, it is not an input, every edge into it has a drain rear and
  no rear points at it. Cards list both kinds (`busy_sinks`). The test case that must fail: the memory
  cell with K's well raised to 2, so the well's packet and K's own are the same size, are refused
  together, and K loses its rhythm (`tests/test_no_ground.py`). A boot of 1 tick also fails it: K holds
  only 1 orb by then.

The replaced parts stay in the catalogue. `tools/library.py` lists them under each function as
"kept, misses the no-ground check"; a card made before the check (the search hook's cards in
`results/grow-standard-small/`, which were not re-run) whose part has a ground node is listed as "kept,
has ground nodes" instead of as an alternate.

### Pipelined parts (Kayra, 2026-11-30; `results/pipelined/`)

**The reading.** On a clock, the checker now plays each script as one unbroken run and takes the
answer to an event as what comes out **exactly d ticks after it**, d being the part's one fixed delay
(the delay at which the most answers are right), even when d is longer than P: a deep chain can hold
several events at once, like a pipeline. Gates and memory must put out nothing at any other tick; NOT,
which also answers the empty periods of a wait, nothing except d ticks after a clock tick. A single
part is clean as before (back on its ideal twin within P after every event); a **composed** part is
clean when **every part inside it** settles within P (no part differs from the twin for more than P
ticks in a row), found from its node names ("part.node"). `check_part(..., window=True)` keeps the old
window reading, so old results repeat. Every card's protocol says which reading made it.

**What changed** (`tools/pipeline_compare.py`, `compare.txt`: 56 results, each part on its clock):
no verdict changes (33 parts meet under both readings) and no delay changes; every library part
reads the same, since each has d < P. 16 results change only in *which* checks a failing part
misses (an answer spread over ticks now also shows up as a wrong answer at d, for example). Clocks
that work changed for one part: the composed OR, 8-24 under the window reading, 6-24 now, because its
parts settle within 6 though the whole graph takes 8.

**A chain deeper than one period** (`tools/chain_depth.py`, `chains.txt`, clock 12, single-input
chains of library parts: XOR and A AND NOT B with B never wired copy A, a relay, the NOT made for
P = 12): every chain of parts without a clock of their own meets the standard with **delay = the
parts' delays added up + one tick per wire**, up to 12 A AND NOT B in a row (48 nodes, delay 35, three
events in flight at once); the window reading fails every chain from 4 parts on. `tests/test_standard.py`
checks random chains against that sum.

**The NOT is different, and this matters for the composer**: it runs on its own well, so it works only
when its input arrives **on a clock tick**. A NOT whose input comes 12 ticks after the first NOT's
clock tick passes with the summed delay (13); one tick early it still passes, but answers on its own
clock (delay 13, not the summed 12), so it re-times the signal; one tick late, or 2 ticks after the
clock (XOR then NOT), it fails. So a path into a NOT must be padded to a multiple of P.

### The parts as found, under the decided standard (`results/part-check/official-rules*`)

The 27 parts checked in PR #14 (memory cell, PR #10's six A AND NOT B, PR #11's 15 XOR, the five quiet
NOTs), unchanged, on a clock of 12: **5 meet all six checks** (the five XORs that were ready before),
but none is a library part, since they use m = 1 (their m = 3 versions above are). Every
refusal-based part (the memory cell, A AND NOT B hits 0 to 3, the NOTs) fails only the drain-output
check, or that and more; hit 4 is the gain candidate.

**9 of the 15 XORs never settle**, so no clock works for them and they can never be library parts as
they are: xor-on #0, #5, #7, #8 and xor-off #0 to #4. They give right answers in the search's test,
but they are never back at rest before the next event (they fail the clean-reset check at every clock
from 1 to 24). Only 6 of the 15 XORs settle, and 5 of those are in the library. On the
clock, A AND NOT B hit 0's delay is fixed (it varied with random waits).

### Decided (Kayra, 2026-11-30)

The seven questions of PR #14, answered:

1. **One fixed delay for every event kind** (as built). A part further down a chain can't know which
   input caused a pulse, so the timing must not depend on it.
2. **Clean = settled within the cycle time**, not within the answer window, which is only a test
   setting. The part must be back at rest (matching its ideal twin) before the next event can arrive.
   The cycle time is the part's rated speed and is on its card. Built: on the clock, every event must
   settle within P, and the cycle time includes the settle time.
3. **Refused-but-effective inputs are allowed**, with a new rule: every part's output edges have drain
   rears, so a refused packet can never bounce back into the part that sent it. The input check no
   longer fails a part; a part fails if an output can't drain. Built as check 6 with the wiring rule;
   bounce answers get an output port (decided by Kayra: one node and one tick, over any physics
   change). The three affected parts were re-checked: A
   AND NOT B hits 0 and 1 with a port are library parts (hit 0's delay, which varied with random
   waits, is fixed once events come on the clock); the NOT meets every check with a port on a matching
   clock, at pulse 2 (the library NOT, sized by hand to pulse 3, came after: see above).
4. **A system clock**: events only on ticks of a clock, every P ticks, counted from tick 0 like every
   well. **P must be in every part's "clocks that work"** (reworded with Kayra: the first wording, "at
   least the slowest part's cycle time", was wrong, since XOR #1 has a cycle time of 11 but works at
   P = 10; cycle time is measured with events off the clock and stays on the cards for information
   only). Built (`--clock`, P on every card). With the NOT's well matched to P (the NOT family),
   the library (canonical parts) works on P = 3k from 12, checked to 24. NOT's delay becomes fixed under the clock.
5. **m = 3 for the whole library.** Scaling a whole part by a whole number is exact under fit with no
   leak (not under share or leak-one). The ready parts with m = 1 are scaled to m = 3 and stored as new
   part files with their own cards; the originals stay.
6. **Gain parts are their own kind**: "gain k" puts out k x m, in one tick, at a fixed delay, cleanly.
   They are what fan-out needs: a splitter is a gain-2 part whose output divides into two m-packets.
   Built (`gain` in a part file, `check_part(..., gain=k)`); A AND NOT B hit 4 passes as gain 2 at m = 3.
7. **An OR putting out 2m is a fail.** A library OR needs a cap, and the obvious cap (a node with room
   m) turns an OR into an XOR: two equal m-packets share one fate and both are refused. A library OR
   needs a smarter design (different sizes or timings). See roadmap step 3. **Solved 2026-12-02**
   without either: the same cap, with different rears on the two input edges (A's echo to the output
   port, B's to a drain), Kayra's OR by refusal.
8. **Pipelined parts** (Kayra, 2026-11-30). Check 1: the answer to an event is what comes out
   exactly at the part's fixed delay d, even when d is longer than P. Check 5: a composed part is clean
   when every part inside it settles within P; a single part is unchanged. Built: see "Pipelined
   parts" below.

**Aiming the search at the standard** (Kayra approved the order): first, at the end of every
growing-search run, each hit goes through the standard and its card is saved with it, with nothing
about the search changed (next, in its own PR). Partial credit in the score comes after Kayra has seen
how many hits come out ready; an ideal twin inside the search only if both aren't enough (dropped, Kayra 2026-11-30: see "What this says" below).

**Built (the first item):** `tools/run_grow.py` ends every run by putting each hit through the six
checks on the system clock (`--clock`, 12), twice: **as found**, and as its **library candidate**,
made the way `tools/derive_parts.py` does it with no hand step (an output port if it answers by a
bounce, scaled to m = 3 when 3 / m is whole, checked as gain k if it already puts out k x m). A hit
whose candidate meets all six checks at m = 3 is **ready to chain**. The record, the candidate's graph
and both part cards are saved with the hit (`"standard"` in hits.json), in `cards.json` / `cards.txt`,
and as one line per hit in `summary.txt`. To keep it quick it uses official + held-out + 20 fresh
scripts (`--standard-fresh`), and measures cycle time and clocks that work only for parts that meet
the checks ("not measured" on the others). `--no-standard` skips it. The search itself and its score
are unchanged, and `check_hits.py` still decides whether a hit counts as found.

**Duplicates and per-run counts** (Kayra, 2026-11-30): the same graph (same target, rule set,
weights, rears and wells) found by several runs is one hit, kept once with `found_in_runs`. The
summary says, per target, how many runs gave at least one part ready to chain.

**The NOT recipe** (Kayra, 2026-11-30), its own labelled attempt (step "NOT recipe"), tried only on
NOT hits whose library version fails, never on other targets and never counted as "library
version": an output port of room m, the input node's room set to m, every well 1 orb every P / 3
ticks, pulse m. A quiet NOT answers with 1-orb bounces from its well and the port adds them up, so
the port's room sets the pulse and the well sets the clock (the library NOT of PR #16 is this recipe
by hand). It applies when the input node has one out-edge and the part has a well; its card and graph
are saved as `not_recipe` / `not_recipe_part`.

**First measurement** (`results/grow-standard-small/`, official rules `pushback+fit+inlet`, rears and
wells on, 3 runs per target, 300 generations): 19 hits, 17 distinct graphs, **8 ready to chain**, and
all 8, plus the NOT that passes with the recipe, also pass `check_hits.py` (300 fresh scripts per boot and wait, `check-hits.txt`):

| target | distinct hits | runs with a ready part | ready ones: delay, clocks that work | why the others aren't |
|---|---|---|---|---|
| A AND NOT B | 4 | 1 of 3 (2 parts, both **gain 2**: port, scaled x3) | delay 2, clocks 9-24 | one gives the wrong size spread over ticks and does not settle within the clock period; one has m = 2 |
| XOR | 5 | 2 of 3 (3 parts, scaled x3) | delay 1; clocks 10 and 12-24, 6-24, 6-24 | wrong size spread over ticks; two of them also do not settle within the clock period |
| AND | 5 | 1 of 3 (3 parts, port, scaled x3) | delay 2; clocks 10-24, 3 and 6-24, 4-24 | two have a delay that varies and do not settle within the clock period |
| NOT | 3 | 0 of 3; **NOT recipe: 2 of 3** (1 graph, found by 2 runs) | NOT recipe: delay 1, settle 10, clock 12 only | every NOT has m = 2, which can't be scaled to 3; with the recipe the other two give wrong answers and don't settle |

These are the **first ANDs ready for the library** (the long evolutionary run found none, on older
rules), and two more gain-2 parts besides PR #10's hit 4. Only 3 of the 17 meet the checks as found:
most need the output port or the scale to m = 3, which is why the hook checks the candidate too.
**The per-run count is the sobering part**: the ready parts cluster in single runs, so by the "5 of
6 runs" bar of roadmap step 3 no target is reliably findable yet. The NOT that passes with the recipe
is the same graph as the library NOT of PR #16 (well 1 every 4 ticks, clock 12 only).

**Base rate** (Kayra, 2026-11-30; `results/grow-base-rate/` and `results/grow-base-rate-restarts/`, the
same settings as the first measurement, nothing in the search changed). First 6 runs of 300
generations per target; then, since every target was under 5 of 6, the same budget as restarts: 24
runs of 75 generations (seeds 1000 to 1023), counted as 6 groups of 4 (`tools/restart_groups.py`; a
group has a ready part if any of its 4 runs found one). Runs with at least one part ready to chain,
duplicates merged:

| target | 6 runs of 300 | 6 groups of 4 x 75 | runs with any hit (long / short) |
|---|---|---|---|
| A AND NOT B | 3 of 6 | 3 of 6 | 6 of 6 / 10 of 24 |
| XOR | 3 of 6 | 3 of 6 | 6 of 6 / 23 of 24 |
| AND | 2 of 6 | **6 of 6** | 4 of 6 / 19 of 24 |
| NOT with the recipe | 3 of 6 | **5 of 6** | 3 of 6 / 10 of 24 |

Restarts bring AND and the recipe NOT over the bar; A AND NOT B and XOR stay at 3 of 6. The reason
is the stop rule: a run ends at its first exact hit, ready or not, and for XOR and A AND NOT B the
first hit is usually one that isn't ready: XOR's most common hit (4 of the 6 long runs, 12 of the 24
short ones) gives the wrong size spread over ticks, and 6 of the 10 A AND NOT B hits from short runs
aren't ready (short runs also find A AND NOT B less often: it sometimes needs the size to grow).
More runs land on the same graphs, so restarts can't fix that; the search has to be pointed at the
standard itself. The library NOT stays at 0: every NOT found has m = 2, which can't scale to 3.

**Restarts are the default** (Kayra, 2026-11-30): they tie or beat one long run on every target, so
`tools/run_grow.py` now splits each run into `--restarts` (4) shorter runs of `--gens / --restarts`
generations, seeds counted through every restart (`--seed` + restart number). A run is one attempt: it
has a hit, or a ready part, if any of its restarts found one. `--restarts 1` is one long run, as before.

**The stop rule** (Kayra, 2026-11-30, option 2 of the proposal): `--stop-at ready` lets a restart go on
past exact hits that aren't ready and stop only at one that is ready to chain; the score is unchanged.
Each new exact graph is pruned and asked once (`check_parts.is_ready`: a quick screen on the official
scripts, then the full scripts of the end-of-run check, so it is the same verdict; in the measurement
below every restart that stopped had a hit the end-of-run check calls ready). `--stop-at exact` (the
default) is the old rule.

**Partial credit** (Kayra approved it as the next step if the stop rule left a target under 5 of 6):
`--credit` gives every exact graph a score of 1 + `--credit-step` (0.1) x the share of the six checks
its library candidate meets on the official scripts (0 when there is no candidate, for example m = 2).
Graphs that aren't exact keep their score, so they stay below every exact one; it only changes which
exact graphs breed. It implies the stop rule. The summary and curves still show the plain score.

Measured on the default restarts, same seeds (1000 to 1023), runs with a part ready to chain:

| target | restarts alone (`grow-base-rate-restarts`) | + stop rule (`grow-stop-at-ready`) | + partial credit (`grow-credit`) |
|---|---|---|---|
| A AND NOT B | 3 of 6 | 4 of 6 | 4 of 6 |
| XOR | 3 of 6 | 3 of 6 | 4 of 6 |
| restarts that stopped at a ready hit (of 24) | | A AND NOT B 6, XOR 4 | A AND NOT B 5, XOR 7 |

**What this says** (Kayra, 2026-11-30): with restarts, AND (6 of 6) and the NOT with the recipe
(5 of 6) are reliably findable. A AND NOT B and XOR land about half the time (3 of 6). The stop
rule and partial credit each moved one run out of 6, which is within noise, at about 25 times the
cost (XOR: about 25 minutes on 4 cores with either switch, against about 1 minute with restarts
alone; most of it checking exact graphs against the standard). So both stay as switches, off by
default, and restarts are the default. **No ideal twin inside the search** (Kayra, 2026-11-30): the
README's last item for aiming the search is dropped.

### Parts found on older rule sets (`results/part-check/older-rules.txt`)

167 parts, none meets the standard. The 144 ORs from the first evolutionary run all answer right and
reset cleanly, but none puts out exactly m: A and B together give about twice as much as one alone,
the natural thing for an OR made of two wires. The 19 A AND NOT B on leak rules answer in one tick at
a fixed delay and reset cleanly, but put out 1 or 2 orbs for a pulse of 3 or 4. The two
`pushback+fit` memories still fail the scripts (the known fakes). These rule sets are not the
official ones, so this is only for the record (checked with the first version of the checker, before
cycle time, inputs at rest and part cards).

## How orb graph works

This section is the whole set of rules in plain words. The code says the same thing three times
(see "Where the rules live" at the end), and the tests check that all three agree.

### The pieces

- **Orbs** are the only stuff. They are never made and never destroyed: every orb is always
  somewhere (in a node, in flight, or in the reservoir), and the tests count them after every tick.
- **Nodes** hold a whole number of orbs.
- **Edges** go from a node to a node (or to an exit). Each edge has a **weight**, its "give": how many
  orbs it carries when the node fires. A weight is a whole number, 0 or more.
- A node's **threshold** is the sum of its outgoing weights. A node with threshold 0 never fires and
  keeps everything it gets: it acts like ground, a dump for orbs. A library part that must throw orbs
  away uses a **waste sink** instead (an ordinary node with a self-loop of 1 that refuses every dump
  packet into a drain; see "Waste sinks" under the signal standard), so spent orbs go back to the
  reservoir instead of piling up.
- **Exits** are edge targets outside the graph. Orbs that reach an exit are the graph's **output**.
  Most graphs have one exit, exit 0; a part with several outputs has several exits (exit 0, 1, ...),
  each counted on its own (Kayra, 2026-11-30: a format change, not a rule change; an exit edge behaves
  the same whichever exit it goes to). A rear into "the exit" always means exit 0.
- The **reservoir** is where orbs come from and go back to: inputs and wells take orbs from it, and
  exits and drains give them back.

### One tick, step by step

Everything happens in ticks, all nodes at once. A tick has five steps:

1. **Controllers act.** Anything outside the physics that changes a weight does it now (see
   Controllers below). Most runs have none.
2. **Orbs come in from outside.** Test inputs and wells take orbs from the reservoir (see Inputs and
   Wells below).
3. **Landing.** Everything sent last tick arrives, together with this tick's inlet and well orbs.
   Each node decides what it takes and what it pushes back (see Landing below).
4. **Firing.** Every node holding at least its threshold (threshold above 0) fires once: each edge
   gets its weight, and the node loses its threshold. Fired orbs land next tick; orbs fired into an
   exit count as output at once. A node fires at most once per tick, whatever it holds.
5. **Leak** (only if the rule set has one): a node that got nothing and didn't fire for a while
   gives its orbs back to the reservoir.

There is never a "repeat until nothing moves" step: a closed graph can fire forever, so everything
goes one tick at a time.

### Landing: what a node takes

A node's **room** is its threshold minus what it already holds (never below 0). What arrives comes in
**packets**: each sender's fired batch is one packet, each bounce is one packet, each inlet input and
each well pump is one packet. Orbs pushed back into a node last tick ("returned" orbs) always go in.

With `pushback` on, what happens when the packets don't fit depends on the **overflow** rule:

- **`fit`** (the official rule since 2026-11-26, Kayra's: exact, no rounding, never a tiebreak).
  If everything fits the room, it all goes in. If not, packets are looked at **from the biggest size
  down**: if all the packets of one size fit in the room that is left, they go in; if not, they all
  go back, and the next smaller size still gets its turn. Equal packets always share one fate, and a
  packet is never split.
  Examples, room 3: packets 2 and 1: everything fits, all in. Packets 2 and 2: the two 2s don't fit
  together, so both go back and nothing goes in. Room 2, packets 3 and 1: the 3 goes back, the 1
  goes in.
- **`share`** (the old rule): if the arrivals fill the room, the excess is pushed back, each packet
  giving back floor(excess x its size / all arrivals); what rounding leaves over stays in the node.

With `pushback` off, everything that arrives goes in, and `keep_excess` says what a node does with
what it holds after firing: keep it (on) or spill it back to the reservoir (off).

### Rears: where pushed-back orbs go

Every edge i -> j between nodes has a **rear**: where orbs that j pushes back to i land. It copies the
game, where pushed-back orbs swing around the sender into the cell behind it. A rear is one of:

| rear | code | what happens to the pushed-back orbs |
|---|---|---|
| the sender | 0 (default) | back into i next tick, as returned orbs (they always go in) |
| node k | k + 1 | onto node k next tick, as a bounce packet; if k doesn't take it, it goes back into i (a bounce never chains) |
| the exit | -1 | out of exit 0 at once, counted as output |
| a drain | -2 | back to the reservoir at once, not counted |

Refused inlet and well packets have no sender in the graph: they always go back to the reservoir.

### Inputs: how a test feeds orbs in

- **`inlet`** (the official rule since 2026-11-26): each input arrives at its node as one packet
  from outside and lands by the landing rules above, so it can be refused. A refused input goes back
  to the reservoir.
- **`drop`** (the old rule): input orbs are put straight into the node, skipping the landing rules.
  They can never be refused, which is a small cheat: some machines found with dropped inputs stop
  working with inlets.

An inlet can feed **any** node (Kayra, 2026-11-26). The game's idea of feeding only through a side
with no neighbour doesn't carry over: a graph has no sides, and a node can take packets from any
number of senders anyway. If a dedicated input node is ever wanted, that is a **port**: a node that
only receives the inlet and passes the orbs on with its own gives (one node and one tick more). The
search can build ports by itself when they help, so none is forced.

### Wells: orbs from the reservoir, by the graph itself

A well is part of the graph's layout, like its weights. A node with well (n, k) gets n orbs from the
reservoir every k ticks, on ticks k-1, 2k-1, 3k-1, ... counted from the start of the run (k = 1 is
every tick). The n orbs come as **one packet** and land like an inlet packet, so a well whose node is
too full has its pump refused and sent back: a full well stops pumping. A pump of n is not the same
as n wells of 1: one packet of n goes in whole or not at all.

A well needs no extra machinery to be a clock: a node with well (1, 3) and threshold 2 fires every 6
ticks.

The growing search can place wells itself (`--wells`, off by default, added 2026-11-26): a fresh
random graph gives each node a well with a 1 in 5 chance, and each child has a `--wells` chance that
one of its nodes gets a new well (half the time the well is removed, otherwise n is 1..K and k is
1..`--well-k`, 4 by default). A node added by splitting an edge starts with no well. Wells are layout,
so they add no label; but a gate test still feeds its inputs in, so a gate that runs on its own wells
is still **blind-controlled** ("orbs fed"). Every hit says whether it runs on wells.

### Edge delays: how long a packet travels (built 2026-11-30)

Every edge, into a node or into an exit, has a **delay**: a whole number of ticks, 0 or more. A
graph with no delays has every delay 1, which is the tick described above, exactly.

- **Delay 1**: the packet lands next tick (as always).
- **Delay d > 1**: the packet lands d ticks after its sender fired. A long edge can hold up to d
  packets at once, one per tick, like a pipeline.
- **Delay 0**: the packet lands in the same tick, in **waves**. Firing (step 4) is wave 0; then the
  delay-0 packets land as wave 1, by the same landing rules (room, fit, refusal); a node full after
  a wave that has not fired yet this tick fires (wave 2), and so on. A node still fires at most once
  per tick, so there are at most as many waves as nodes and a loop of delay-0 edges always ends.
  Packets in one wave compete only with each other. A delay-0 packet reaching a node that already
  fired lands by the rules and waits for the next tick.
- **Into an exit**: delay 0 and 1 count at once (the old rule), delay d > 1 counts d - 1 ticks later,
  so each extra tick of delay is one tick later (decided by Kayra, 2026-11-30).
- **Echoes take as long as the wire**, whatever the rear (decided by Kayra, 2026-11-30): a refused
  packet travels max(d, 1) ticks, so a delay-0 edge's refused packet still bounces next tick. An echo
  into a node (the sender or another one) lands max(d, 1) ticks after the refusal; an echo into the
  exit counts like an exit edge, max(d, 1) - 1 ticks after the refusal, and an echo into a drain
  reaches the reservoir then. With delay 1 that is at once, exactly as before delays.
- A refused bounce goes back into its sender next tick, as before (no edge is involved).

Delays and waves are one axis seen from two ends (Kayra, 2026-11-30): a long edge carries a packet
past one node in d ticks, and a chain of delay-0 edges carries it past n nodes in one tick.

In the code the batch keeps one slot per coming tick (the longest delay + 1, at least 2), so memory
grows with the longest delay. The leak sees wave arrivals and wave firings like any other.

### Controllers: acting on a graph while it runs

(Kayra called these "scripts" at first; in orb graph "scripts" already means the test event lists
below, so they are called controllers.)

A controller is anything outside the physics that changes a graph's weights during a run. It owns
**whole nodes** (all of a node's outgoing weights, like a cell's owner in Persistent World), and each
action changes one of its weights by +1 or -1, at the start of a tick (step 1). Two controllers never
own the same node, so they can never touch the same weight and no tiebreak is needed. Changes are
free for now; a rate limit (`every`) keeps a controller to one change every few ticks.

- **Blind** controllers follow a fixed plan and read nothing (built: `orbgraph/controllers.py`).
- **Local** controllers, agents, would see only the orbs at their own nodes (planned, not built).

Changing a weight from 0 creates an edge; lowering all of a node's weights to 0 turns it into
ground. So with controllers, parts of a machine can appear and disappear while it runs: a lever is
an edge a controller flips (`tests/test_controllers.py` has one).

### Labels: how much outside help a run had

Every run gets one of three labels, by the highest kind of help it had during that run:

| label | what happened during the run |
|---|---|
| **self-sustained** | nothing from outside: no orbs fed, no settings changed (running on its own wells is fine) |
| **blind-controlled** | orbs fed in (any input), or weights changed by a blind controller |
| **agent-controlled** | an agent acted on it |

Mixing is free, but one appearance of a higher kind gives the whole run that label. Changing the
layout between tries is not help: each try is its own build. Every result also records what the
outside did ("orbs fed", "settings edited"), because a gate that is only fed orbs does all its logic
in the physics, while one rewired mid-run does not, and both are blind-controlled. Every gate test
feeds orbs, so every gate found so far is blind-controlled with "orbs fed" only.

### Tests: how a machine is checked

A **test** (the protocol, `PROTOCOL` in `orbgraph/experiments.py`, saved with every result) asks a graph
to behave like a machine: a gate (AND, XOR, A AND NOT B, ...), NOT, or a one-bit memory. It plays
**scripts**: lists of 14 **events** with a random **wait** after each. An event feeds `pulse` orbs (1
to 4, part of the graph) into the event's input nodes as inlet packets: for a gate the events are A,
B and AB (both at once); for memory Set, Reset and Read; for NOT a signal into A, or no signal.

**The protocols are final for v1** (Kayra, 2026-12-02): the 64-tick boot, the scripts, the windows and
the three-input targets (`SUM3`, `CARRY3`) are confirmed as they are, and `PROTOCOL["status"]` says so
in every result saved from now on. Before that they were provisional (Claude's first guess, 2026-11-25).

A test run, in order:

1. **The boot** (Kayra, 2026-11-26): **64 quiet ticks** before the first event. Nothing is fed, but the
   graph's own wells pump, since they are part of it, so it can settle into its resting state. The
   boot is fixed, not random: no machine is asked to work while it is still starting up. Output during
   the boot is not an answer and is not judged, but every hit records it (`boot_out`), so a machine
   that is noisy at start-up is visible. NOT gets the same boot (see "NOT's test" below). Every script
   starts from the same state, the one at the end of the boot.
2. For each event: the event's orbs go in, and the next **window** ticks (12; NOT 8) are its
   **answer**: any output in the window means "on", none means "off".
3. Then the **wait** (0 to 24 ticks; NOT 0 to 16): gates and memory must be **silent** in every wait.
   NOT, which runs on a clock, is only judged in its windows.

**NOT's test: 64 quiet ticks, no power** (Kayra, 2026-11-30, built the same day). PR #11 gave NOT a
64-tick power warm-up as its boot and fed it 1 orb per tick of power into node 0 all through the
test. Decided instead: NOT gets the same boot as every other test, 64 quiet ticks with nothing fed,
and the test feeds it no power at all. A NOT that needs a clock brings its own well as part of its
layout, so every test is the same and the last orbs a test fed in for free are gone. NOT now has one
input node, A (node 0). The old test stays as a switch so old results repeat (`PROTOCOL["not_test"]`:
`"quiet"`, the default, or `"power"`; `--not-test power` on `run_grow.py`, `run_evolve.py`,
`run_fast.py` and `run_exhaustive.py`). Every NOT hit records its `not_test`; NOT hits saved before
have none and used the power test, and `check_hits.py` checks each with the test it was made with.
The NOTs from PR #11 used the test's power, so they don't count until found again.

A graph passes only if every answer of every script is right. The official test uses 6 fixed scripts
(made from a fixed seed). A hit is then checked on 20 **held-out** scripts it was never bred on, so a
graph that learned the official scripts by heart is caught, and `tools/check_hits.py` is stricter
still: hundreds of fresh scripts after boots of 64, 80 and 120 ticks with waits up to 99, plus a
**boot scan** that gives one first event after every boot length from 0 to 120 and lists the boot
lengths after which the first answer is wrong. A short boot is allowed to go wrong; a wrong answer
after a boot of 64 or more means the machine never settles, and it fails.

Results made before 2026-11-26 had no boot (the first event at tick 0). The boot changes nothing for a
graph without wells (it starts empty and stays empty while nothing is fed; a test checks this on every
rule set), so only results with wells change. `--boot 0` on `run_grow.py` and `run_evolve.py` (and
`boot=0` in the code) repeats the old protocol exactly.

### Rule sets

A rule set is a name, saved with every result:

| name | meaning |
|---|---|
| `pushback` | pushback on, the old `share` overflow, dropped inputs |
| `no-pushback-keep`, `no-pushback-spill` | pushback off; keep or spill what is left after firing |
| `+fit` | the exact `fit` overflow (needs pushback) |
| `+inlet` | inputs land as packets |
| `+leak4-all`, `+leak4-one` | after 4 quiet ticks a node loses all its orbs, or one |

**The official rules are `pushback+fit+inlet`.** The others stay so old results can be repeated
exactly.

### How a graph is stored

The compiled code reads one array per graph, N rows (one per node):

```
columns:  [ weights to nodes 0..N-1 | weight to the exit | rears 0..N-1 | well n | well k ]
           <------------- N + 1 -------------------------> <---- N ----> <---- 2 ---->
```

Rears and wells are optional: an array with only the first N + 1 columns has every rear on the
sender and no wells. A graph with E exits has N + E weight columns instead of N + 1
(`sim.split_graph(M, exits=E)`; a part file's weights are N x (N + E)). Every graph made before
2026-11-30, and every graph the searches make, has one exit and loads exactly as before. The numpy and
plain ticks handle any number of exits; the compiled tick (`fasttest.py`), which only the searches use,
reads the one-exit form and refuses anything else with a clear error (a part file goes in through
`fasttest.graph_of`, which counts its exits; Kayra, 2026-11-30), so it never counts several exits as one. `sim.split_graph` and `sim.join_graph` convert between this and separate
`W`, `R` and `wells` arrays, which is what `sim.Batch(W, rules, R=..., wells=...)` takes.

**Edge delays** (2026-11-30) are N + E more columns after the wells, one per weight column, in the
same order as the weights (a part file says them as `"delays"`, N x (N + E), like `"weights"`).
Missing rears and wells are filled with 0 when delays are given (`sim.join_graph(W, R, wells, D)`).
A graph with delay columns must be read with `sim.split_graph(M, exits, delays=True)`, which returns
`(W, R, wells, D)`, so code that doesn't know about delays fails loudly instead of dropping them.
`sim.Batch(..., D=...)` and `reference.step(..., D=...)` take them; the compiled tick for them is
`fasttest._tick_delays` (kept apart from `_tick`, which stays exactly as fast), one-exit form (its flight buffers become rings of `fasttest.ring_size(M)` slots, moved on with
`p = (p + 1) % L`, and `RT` gets one more column for delayed exit orbs). The compiled scores
(`evolve.score`, `score_single`, `groups` and the growing search's scorer) take one-exit graphs
with delays too: `evolve._score_one_d` is `_score_one` on the delay tick, with rings of
`evolve.ring_of(Ms)` slots, and the graphs without delays keep the old function. `prune` puts
delays back to 1 where that changes nothing. The exact checks, `check_hits.py` and the part checker
run on the numpy simulator.

### The file format version (Kayra, 2026-12-02: v1 freezes the file format)

Every part file says which **file format** it was written in. **Format 1 is v1's format**, frozen with
the rules: everything described above (weights, exits, rears, wells, delays, and the part fields `name`,
`origin`, `target`, `outputs`, `pulse`, `clock`, `inputs`, `rules`). `orbgraph/fileformat.py` holds the
number (`FORMAT = 1`):
- a part file (`parts/*.json`, every `hits.json` the searches write) carries `"format": 1` in its
  `"meta"`; a `.orb` text starts with the line `format 1`;
- a file without a format line is format 1 (every file made before 2026-12-02 is);
- a file of a **newer** format is refused with a clear error ("this code reads format 1 and older"),
  never half-read.

**Later fields are optional, with defaults, so old files keep loading.** This is how v1 grew and how
v2 will grow: a field a file leaves out means what the format had before it existed.

| field | added | missing means |
| --- | --- | --- |
| rears | 2026-11-26 | every rear on its sender |
| wells | 2026-11-26 | no wells |
| several exits, `outputs` | 2026-11-30 | one exit, judged by the part's `target` |
| delays | 2026-11-30 | every delay 1 (the old tick) |
| speed (v2, not built) | waits for v2 | every speed 1, which the core rules ignore anyway |

So a v1 file will load and run exactly the same under v2; only a file that uses a v2 field needs v2
code, and v1 code refuses it by its format number instead of running it wrong.

### The text format (decided by Kayra, 2026-11-30)

A part can be written as a small plain text file, `parts/text/*.orb`. It is a second spelling of the
part's JSON, not a model of its own: `orbgraph/text.py` reads a text into exactly the dict a part file
holds (the same weights, rears, wells and delays arrays), and the simulator never sees the text. The
library NOT, as `parts/text/not-p12.orb` writes it (header lines cut):

```
part "NOT grow-not-quiet #4, output port, node 0 and port sized to m = 3 (hand), well matched to P = 12"
function NOT
rules pushback+fit+inlet
m 3   clock 12

nodes A n1 n2
inputs A
well n1 1 every 4
# thresholds: A 3, n1 1, n2 3

A  3-> A      rear drain
n1 1-> A      rear n2
n2 3-> exit
```

The lines:

| line | example | means |
|---|---|---|
| `part` | `part "memory cell"` | the part's name (text with spaces goes in double quotes) |
| `function` | `function "A AND NOT B"` | what it computes (the JSON's `target`) |
| `gain`, `origin`, `designed` | `origin hand-built` | as in the JSON |
| `derived from` | `derived from "AND grow-standard-small #15" file results/grow-standard-small/hits.json hit 15` | where a derived part came from |
| `steps` | `steps "output port" "scaled x3"` | what was done to it, in order |
| `rules` | `rules pushback+fit+inlet` | the rule set by name (any name `sim.rule_set` knows) |
| `m` | `m 3   clock 12` | the pulse, and the part's own clock if it has one |
| `label` | `label blind-controlled orbs-fed` | the label and what the outside did |
| `meta` | `meta generation 185` | any other key of the JSON, its value as JSON on the rest of the line |
| `nodes` | `nodes S R Rd M G R2` | every node, in order: the order is the row order of the arrays |
| `inputs` | `inputs A B` or `inputs A=bufA.0` | the nodes the test feeds, by input name |
| `exit` | `exit 1 target XOR` | an exit and its target (its truth table, for the multi-output check); only for parts with several exits or `outputs` |
| `well` | `well n1 1 every 4` | node n1 gets 1 orb every 4 ticks, as one packet |
| edge | `S 2-> M` | S gives 2 to M; into an exit: `n3 3-> exit` (exit 0), `n2 3-> exit 1` |
| rear | `S 2-> M   rear drain` | where M's refused orbs from this edge go: `drain`, `exit`, or a node; none written = back to the sender |
| delay | `A 3-> B   delay 0` | the edge's delay (see Edge delays); none written = 1. The library OR uses one: `and.3  3-> port.0   rear drain   delay 0` |
| `card` | indented lines under it | what the checker measured (below) |
| `generated from` | `generated from parts/derived.json hit 3` | this file is made from that JSON: don't edit it |

- **One edge per line**, the weight in the arrow; a self-loop is `A 3-> A`. **Defaults are left out**:
  weight 0, rear back to the sender, delay 1 (an edge of weight 0 is written only if it has a rear or a
  delay, since a controller could raise its weight later). `#` starts a comment, except on a `meta` line.
- **Extras are keyword pairs in any order** (Kayra): `A 2-> B rear drain delay 3` is
  `A 2-> B delay 3 rear drain`, and a well's `every` is one too, so a later field (a well's phase, say)
  is one more keyword, never a format break. An unknown keyword is refused.
- **Names**: letters, digits, `_` and `.`, not starting with a digit, and not `exit`, `drain` or `back`.
  Search hits have no names, so the writer uses the input names and `n<row>` for the rest; a human can
  rename freely, which changes nothing in the graph.
- **Nothing derived is data.** A node's threshold is the sum of its outgoing weights, so the writer puts
  thresholds in a comment line only.
  Waste sinks are derived too (Kayra, 2026-12-01): the thresholds comment marks them `(waste sink)` and a
  `# waste sinks: ...` comment line names them, so a reader never takes them for junk.
- **Mistakes are refused loudly**, with the line number: an unknown node, an edge written twice, a rear
  on an exit edge, a well without `every` or with `every 0`, a label that doesn't match its flags, an
  unknown rule set or line.

**One source per part** (Kayra, 2026-11-30). For a **hand-built** part the `.orb` file is the source
(today `parts/text/memory-cell.orb`): `python tools/orb_text.py write` makes its entry in
`parts/hand-built.json`, which the other tools keep reading. For **derived and found** parts the JSON
is the source: every canonical library part (each NOT family member) gets a generated `.orb`, starting
with a `generated from` line, which `write` rewrites. `tests/test_text.py` checks that every `.orb`
agrees with its JSON (and that all 404 graphs in the repo go to text and back unchanged).

**The card block** is written only from the checker's card files (`write` copies the card measured on
that same part), and nothing reads it for a run. Its `fingerprint` is a short code computed from the
graph arrays alone (weights, rears, wells, delays and the number of exits; Kayra): renames, comments
and line order never change it, any change to an edge, rear, well or delay does, and so does reordering
the `nodes` line, since that permutes the arrays. A card whose fingerprint isn't the graph's is
**stale**, and `python tools/orb_text.py check` says so. New cards from `check_parts.py` carry their
fingerprint too.

**No tiebreaks, checked** (Kayra): `tests/test_text.py` shuffles the node order of every library part
(three orders each, through the text format) and runs the numpy and the plain ticks for 400 ticks with
random inputs: outputs, stored orbs and refused inputs are identical, tick for tick, by node name.

### Run files: what the viewer plays (planned with Kayra 2026-12-01)

`python tools/orb_run.py PART` runs one part and saves the run as `results/runs/<name>.run.json`, which
the viewer page (below) plays tick by tick. It adds no
rule: the run is made by the plain tick, `orbgraph/reference.py`, with a **recorder**
(`orbgraph/record.py`) listening. The recorder only listens: `tests/test_record.py` runs random graphs
(every rule set, with and without delays, one and two exits) with and without it and checks that
every tick and the whole state are the same.

- **The boot is in the file.** Every run starts with the fixed 64 quiet ticks, so you can watch a part
  start up. `--inputs "A@0 B@0 A+B@24"` feeds a pulse into the named inputs; tick 0 is the first tick
  after the boot. Without `--inputs` the run plays the part's first official test script, with its
  events on the clock as the checker plays them (P = the part's own clock or 12; the first event is on
  the first clock tick after the boot, tick 8 at P = 12, since wells count from the start of the boot).
- **The pulse** is the part's own unless `--pulse` is given. The file says which (`pulse_from`).
- **Waves.** Every landing and firing carries its wave: -1 is the landing at the start of the tick
  (everything due, plus inputs and wells), then 0, 2, 4, ... are firings and 1, 3, 5, ... are delay-0
  packets landing (see "Edge delays"). The stored orbs after each wave are saved too, so the page can
  step through a tick wave by wave. The library OR's delay-0 wire out of AND's port shows as a landing
  on the port in wave 1 and the port firing in wave 2, in the same tick.
- **Every orb in flight** is in the file at the end of every tick: packets on edges, echoes heading to
  their rear (the sender, a rear node, the exit or a drain), bounces a rear node refused going back to
  their sender, and output and drain echoes that count later. Each has its source edge (where it has
  one) and its ticks left. The tick keeps some of these only as sums (a node's returned orbs have no
  record of which edge they came back along), so the recorder keeps its own list and checks it against
  the tick's sums after every tick.
- **The orb count** is checked after every tick: orbs out of the reservoir = orbs stored + orbs in
  flight. If anything were missing from the list, the count would be off and the run stops.
- **Controllers:** on every tick a controller changes a weight, the whole weight table is saved with
  that tick, so the page always shows the true numbers. No current part has one.
- **Waste sinks** are listed by node number (`waste_sinks`), found from the graph, so the viewer can mark them.
- Every run file says which tick made it (`made_by`), its rules and rule set, its protocol (boot,
  clock, pulse and where it came from, the script), its label, and the part itself (graph and text).

The default runs answer exactly as the cards say: for every `.orb` with a card, the output at each
event's tick plus the card's delay is the right answer and, for gates and memories, nothing comes out
at any other tick after the boot (`tests/test_record.py`).

### The v1 pin (Kayra, 2026-12-02)

v1 is pinned by **one saved run file per library part**, in `results/v1-runs/` (13 files: the canonical
part of each of the eight functions other than NOT, the half adder among them, and each of the five NOT
family members), made once by
`tools/pin_v1.py`. Each is the part's first official script on its clock, after the 64-tick boot, with
every tick's numbers saved.

`tests/test_v1_pin.py` plays every one of them again and **fails if any number changes**: an orb landing
one tick later, a packet refused that used to fit, an exit giving 2 instead of 3. It plays the part saved
inside each run file (its `text`), not today's library, so the library can grow (library 1.1, ...)
without touching the pin. Only the commit that made the file is left out of the comparison. The pin
plays the plain tick (`reference.py`); the fast and compiled ticks are held to it tick for tick by
`tests/test_sim.py`, `tests/test_rears.py` and `tests/test_delays.py`. So a rule, the file format or a
protocol can't change by accident: if one ever changes on purpose, that is a v2, with new run files next
to these, never an edit of them. `python tools/pin_v1.py check` says the same in words.

### The viewer (planned with Kayra 2026-12-01)

`viewer/viewer.html` is one page, plain JavaScript with no libraries, that plays a run file.
`python tools/orb_run.py PART --html` writes a copy with the run built in, next to the run file:
double-click it, it works offline and can be sent to anyone. The page alone opens any `.run.json`
dropped onto it. It is **read-only and has no rules of its own**: every number it shows comes from the
run file.

- **Controls:** Play/Pause (space), Tick back and forward (arrow keys; a plain step always jumps to the
  end of the next tick), **Sub-step** (down arrow: the arrivals, then each wave, then the end of the
  tick), a slider over every tick, speed, and **Save picture** (an SVG of what is on screen, for the paper).
  It opens at the end of the boot.
- **What it draws:** each node with its orbs/threshold and how full it is (threshold 0 = ground,
  dashed), its well, the inputs and exits, the drain, every edge with its weight (and delay and rear
  when they aren't the defaults; a waste sink has a dotted ring and "waste sink" written under it), and every orb in flight as a numbered dot on its route: blue
  packets, orange refused orbs on the way to their rear, red bounces sent home. On each step the edges
  that carried packets light up, nodes that fired get an orange ring, and a refusal is drawn as a
  dashed route from the refusing node to where its orbs went. The side panel lists what happened, in
  words and wave by wave, and the orb count.
- **Layout** (automatic; node coordinates are decided but not built, see "Decided designs"): orbs can
  go from i to j along an edge, or from j to a rear node when j refuses i's packet; the layout looks only
  at those links. The inputs are column 0 and every node they reach gets its shortest distance. A node
  the inputs can't reach (a NOT's well-fed clock) goes one column before the first node it feeds; one
  fed only by placed nodes goes one column after its last feeder; anything still unplaced gets its own
  column at the end, so every node has a place. A composed part is laid out sub-part by sub-part,
  each in its own box. Dragging a node moves it for this view only; nothing is saved.

### Where the rules live

- `orbgraph/sim.py`: the fast numpy simulator, many graphs at once.
- `orbgraph/reference.py`: the same tick in plain Python, written to be read.
- `orbgraph/fasttest.py`, `_tick`: the compiled tick the searches use.
- `orbgraph/controllers.py`: controllers and labels (they act between ticks, so they sit outside the tick).
- `orbgraph/record.py`: the recorder for run files. Not a rule: it only listens to the reference tick.

A rule change goes into all three ticks; `tests/test_sim.py`, `test_rears.py`,
`test_wells_inlets.py` and `test_delays.py` run them side by side on random graphs and fail if they disagree on a
single tick.

## Commands

```
pip install numpy numba pytest
python -m pytest -q                              # all tests (about 4 minutes on 2 cores)
python tools/run_exhaustive.py 3 2               # every graph with 3 nodes, weights 0..2 (about 4 minutes, 4 cores)
python tools/run_exhaustive.py 3 2 --limit 2000  # a quick speed check on the first 2000 graphs
python tools/run_exhaustive.py 3 2 --rules pushback --full   # one rule set, and every single hit (large file)
python tools/run_fast.py 4 2 --sample 200000     # compiled search on a random sample of 4-node graphs
python tools/run_fast.py 4 2 --rules pushback    # every 4-node graph, one rule set (about 2.7 hours, 4 cores)
python tools/run_evolve.py OR --N 5 --runs 3     # evolutionary search, quick check (finds ORs in seconds)
python tools/run_evolve.py AND,NOT,memory --N 5,6 --runs 3   # evolutionary search for the real targets
python tools/run_grow.py OR --runs 3 --gens 100  # growing search, quick check (should find ORs)
python tools/run_grow.py "A AND NOT B",AND,XOR,NOT,memory --runs 6   # growing search for the targets the long run missed
python tools/run_grow.py "A AND NOT B" --rules pushback+fit+inlet --rears 0.3 --runs 3 --gens 300   # the official rules, with rears (about 2 minutes)
python tools/run_grow.py "A AND NOT B" --rules pushback+fit+inlet --rears 0.3 --wells 0.3 --runs 6 --gens 300   # the same, graphs may place wells
python tools/check_hits.py results/grow-wells-small/on/hits.json --scripts 300   # every hit: fresh scripts, boots 64/80/120, waits up to 99, boot scan (a few minutes)
python tools/run_grow.py "A AND NOT B",XOR,NOT,AND --rules pushback+fit+inlet --rears 0.3 --wells 0.3 --runs 3 --gens 300 --restarts 1 --out results/grow-standard-small   # every hit also through the standard (about 5 minutes on 4 cores, half of it the standard check)
python tools/run_grow.py "A AND NOT B",XOR,NOT,AND --rules pushback+fit+inlet --rears 0.3 --wells 0.3 --runs 24 --gens 75 --restarts 1 --seed 1000 --out results/grow-base-rate-restarts   # restarts by hand: same budget as 6 runs of 300
python tools/restart_groups.py results/grow-base-rate-restarts 4   # count those 24 runs as 6 groups of 4
python tools/run_grow.py "A AND NOT B",XOR --rules pushback+fit+inlet --rears 0.3 --wells 0.3 --runs 6 --gens 300 --seed 1000 --stop-at ready --out results/grow-stop-at-ready   # restarts (the default) + the stop rule (~30 minutes)
python tools/run_grow.py "A AND NOT B",XOR --rules pushback+fit+inlet --rears 0.3 --wells 0.3 --runs 6 --gens 300 --seed 1000 --credit --out results/grow-credit   # + partial credit (~30 minutes)
python tools/compose.py && python tools/check_parts.py parts/composed.json --clock 12 --out results/composed/or.txt   # the composed OR (a minute)
python tools/compose.py --delays   # the composed OR with edge delays, eight variants (results/composed/or-delays.txt)
python tools/check_parts.py parts/hand-built.json results/grow-wells-boot/xor-on/hits.json --out results/part-check/x.txt   # the signal standard, cycle time, inputs at rest, which m, part cards (a minute or two)
python tools/check_parts.py parts/derived.json --out results/part-check/catalogue.txt   # the catalogue (about 4 minutes)
python tools/check_parts.py parts/not-family.json --out results/part-check/not-family.txt   # the NOT family, each variant on its own clock
python tools/orb_text.py write   # the text format: regenerate parts/text/*.orb and their cards; hand-built .orb -> parts/hand-built.json
python tools/orb_text.py check   # every .orb agrees with its JSON, no stale card
python tools/orb_text.py show results/grow-standard-small/hits.json 15   # any part or search hit as text
python tools/orb_run.py parts/text/or.orb   # a run file for the viewer: the part's first official script on its clock, boot included
python tools/orb_run.py parts/text/or.orb --html   # the same, plus a page that plays it (double-click results/runs/or.html)
python tools/orb_run.py parts/text/and.orb --inputs "A@0 B@0 A+B@24" --pulse 3 --ticks 40   # your own inputs (tick 0 = first tick after the boot)
python tools/pin_v1.py check   # the v1 pin: every library part's saved run plays exactly as saved (seconds)
python tools/refresh_cards.py   # re-measure every card the library reads (about 10 minutes on 4 cores)
python tools/part_cost.py   # orbs spent per event and idle, for the whole library and the composed OR (results/part-check/cost.txt, seconds)
python tools/library.py   # the library: canonical part per function with its alternates, whole-library clocks (reads cards)
python tools/derive_fanout.py && python tools/check_parts.py parts/fanout.json --out results/fanout/fanout.txt   # the splitter and the gain-2 buffer (about a minute)
python tools/derive_sinks.py && python tools/check_parts.py parts/waste-sinks.json --clock 12 --out results/part-check/waste-sinks.txt   # the AND, the buffer, A AND NOT B hit 2 and gain 2 with waste sinks; then tools/compose.py for the OR
python tools/check_parts.py parts/hand-built.json --only 4 --out results/part-check/sink-memory.txt   # the memory cell with a busy sink (no ground, 2026-12-02)
python tools/check_parts.py parts/hand-built.json --only 5 --out results/part-check/sum-carry.txt   # the half adder by refusal (2026-12-02)
python tools/check_hits.py parts/hand-built.json --only 5 --out results/part-check/sum-carry-hits.txt   # check_hits on a part with two exits
python tools/compose.py && python tools/check_parts.py parts/composed.json --only 6 --out results/composed/full-adder.txt   # the full adder (two half adders + the OR)
python tools/run_grow.py NOT --rules pushback+fit+inlet --rears 0.3 --wells 0.3 --runs 6 --gens 300   # NOT with the quiet test (about 90 s); --not-test power repeats the old test
python tools/delay_port.py   # edge delays: do delay-0 edges into output ports win back the port's tick? (about 30 s)
python tools/bounce_study.py modes 200000 1,2,3,5   # the overflow rule comparison (about 15 minutes per rule on 2 cores)
```

## Files

```
orbgraph/sim.py          the simulator: many graphs at once as numpy arrays
orbgraph/reference.py    the same tick in plain Python, only for the tests
orbgraph/graphs.py       every graph up to N nodes and weight K, skipping renamed copies
orbgraph/experiments.py  the test protocols (clocks, gates, NOT, amplifier, memory, counter)
orbgraph/fastenum.py     compiled lister with the meaningful skips (numba)
orbgraph/fasttest.py     compiled gates/NOT/memory tester that stops at the first wrong answer
orbgraph/evolve.py       evolutionary search: breed graphs towards a gate, NOT or memory
orbgraph/grow.py         growing search: graphs start small, gain nodes when stuck, species keep variety
orbgraph/controllers.py  controllers (who changes weights during a run) and the three labels
orbgraph/standard.py     the signal standard (decided): six checks, settle and cycle time, inputs at rest, scaling
orbgraph/sinks.py        waste sinks: recognised from the graph, watched on every tick of the checks (no rule)
orbgraph/fileformat.py   the file format version (FORMAT = 1, v1), and the check that refuses a newer one
orbgraph/text.py         the text format: a part as text and back (no rules of its own), the card fingerprint
orbgraph/record.py       the recorder: listens to the reference tick and keeps every event, wave and orb in flight
parts/text/*.orb         the text format's files: hand-built sources (memory-cell.orb) and generated library parts
parts/hand-built.json    hand-built parts (the memory cell), made from parts/text/*.orb by tools/orb_text.py
parts/derived.json       parts derived from others (ports, scaling to m = 3, the hand-sized NOT), by tools/derive_parts.py
parts/not-family.json    the NOT family: well matched to P = 3k, each with its own clock
parts/library.json       the library: Kayra's canonical part per function
parts/fanout.json        the splitter and the gain-2 buffer (tools/derive_fanout.py)
parts/waste-sinks.json   parts with their grounds made waste sinks: the AND, the gain-2 buffer, A AND NOT B hit 2, gain 2 (tools/derive_sinks.py)
tools/check_parts.py     how far each part is from the signal standard, with a part card per part
tools/pipeline_compare.py  how many results change under the pipelined reading (window vs pipelined)
tools/chain_depth.py     chains of library parts deeper than one clock period, both readings
tools/compose.py         wires parts into one graph (the wiring rule: exit edges become edges with drain rears); the composed OR
tools/derive_parts.py    makes parts/derived.json and parts/not-family.json
tools/derive_sinks.py    makes parts/waste-sinks.json (grounds made waste sinks)
tools/orb_text.py        writes and checks parts/text/*.orb; prints any part as text
tools/orb_run.py         records one run of a part as a run file for the viewer (results/runs/); --html adds the page
tools/pin_v1.py          the v1 pin: one run file per library part in results/v1-runs/ (check: play them again)
tools/refresh_cards.py   re-measures the cards the library reads under today's checkers (Kayra, 2026-12-02)
viewer/viewer.html       the viewer: one page that plays a run file, tick by tick or wave by wave (no rules of its own)
tools/library.py         the library report: canonical parts, their alternates, whole-library clocks
tools/part_cost.py       orbs spent per event and idle cost, for the library and the composed OR (results/part-check/cost.txt)
tools/run_fast.py        the compiled search, for 4 nodes and up
tools/run_evolve.py      the evolutionary search, writes results/evolve-*/
tools/run_grow.py        the growing search, writes results/grow-*/
tools/check_hits.py      every hit of a results file: fresh scripts, several boots and long waits, boot scan (catches fake hits)
tools/run_exhaustive.py  runs every graph through every protocol, writes results/
tests/test_sim.py        conservation, determinism, fast vs plain copy, hand-made examples, enumeration
tests/test_scoring.py    the random scripts accept a real OR and reject a one-shot AND
tests/test_fast.py       the compiled lister and tester agree exactly with the numpy ones
tests/test_evolve.py     the evolution score is 1.0 exactly on the graphs the exact tester accepts
tests/test_grow.py       growing keeps graphs valid and the books balanced, same score, repeatable runs
tests/test_rears.py      rears and the fit overflow: numpy, plain and compiled ticks agree; hand cases; machines
tests/test_wells_inlets.py  wells and inlets: the three ticks agree; a well is a clock; inputs obey landing
tests/test_controllers.py   labels, a lever, controlled runs match the plain copy, ownership checks
tests/test_sinks.py      waste sinks change nothing else tick for tick, stay empty, drain the dumps; a filling sink fails
tests/test_standard.py   the signal standard: the memory cell meets it, parts that break one check are caught, scaling is exact
tests/test_delays.py     edge delays: no delays = every delay 1 in all three ticks; random delays agree; hand cases
tools/delay_port.py      edge delays, first measurement: delay-0 edges into output ports
tests/test_boot.py       the boot: compiled score and numpy check agree group by group; no change without wells
tests/test_library.py    tools/library.py and card lines read every saved card in results/ (old cards lack newer fields)
tests/test_text.py       the text format: round trips, .orb vs JSON, refusals, fingerprint, shuffled node order runs identical
tests/test_record.py     the recorder changes nothing and misses nothing; run files: boot, inputs, pulse, controllers, cards
tests/test_check_hits_exits.py  check_hits on several exits, the full adder's exits, the composer's exit map
tests/test_no_ground.py  the no-ground check: the old ground parts miss only clean reset, the rebuilt ones meet, spend the same, the busy sink
results/n3k2/            the first catalogue: catalogue.json (grouped) and summary.txt
```

## Scoring (2026-11-25)

The test protocols are in `PROTOCOL` in `orbgraph/experiments.py` and are saved with every result
(final for v1 since 2026-12-02, see "Tests: how a machine is checked"). Gates, NOT and memory are scored on **random scripts** (Kayra's choice, 2026-11-25): 6 sequences of
14 events each, with random waits, made from a fixed seed. A machine must give the right answer to
every event in every script, and stay silent during the waits (NOT, which has a running clock,
only has to be right in its answer windows). A one-shot gate that leaves orbs behind fails, and so
does a clock that only looks like memory at one rhythm (the lesson from the game's memory search).
Clocks and counters use fixed schedules; the amplifier test is still the weak one (it counts a
trigger that only makes the machine fire early).

## The first run: N=3, K=2 (2026-11-25)

531,441 weight matrices, 89,694 after skipping renamed copies (a graph counts once however its
nodes are numbered). Every graph has one exit. All three rule sets take about 6 minutes on 4 cores.

Speed: about 5.5 million graph-ticks per second on one core with N=3 (batches of 8192 graphs).

Found on every rule set: clocks with periods up to 58-64 (the search stops looking at 64), counters
(output once every 2 to 8 pulses), repeatable OR gates, and "amplifiers" by the weak test.
**Not found** at this size, on any rule set: AND, XOR, A AND NOT B, NOT, one-bit memory.
See `results/n3k2/summary.txt`.

## Listing bigger graphs (2026-11-25)

At 4 nodes and weights 0..2 there are 3.5 billion weight matrices. `orbgraph/fastenum.py` lists
them compiled (numba, all cores) and keeps 143,031,096, in about 3.5 minutes. It skips:

- renamed copies (the same graph with its nodes numbered differently): the big saving, about 24x;
- graphs with no edge to the exit (nothing can ever come out);
- graphs in separate pieces (two smaller machines side by side);
- graphs with more than one threshold-0 node (those only swallow orbs, like ground; one is enough).

The last three save only about 2%: almost every 4-node graph is connected and reaches the exit.

Then `orbgraph/fasttest.py` tests gates, NOT and memory one graph at a time and stops the moment a
machine answers wrong. Most fail within the first two events. Per test it also skips a choice of
input nodes when some node can't be reached from them (that graph acts like a smaller one) or an
input goes into a threshold-0 node. It finds exactly the same machines as the numpy tester on
3-node graphs (`tests/test_fast.py`), and it is compiled separately for each graph size, which
measured 5 times faster. About 1.4 microseconds per test.

Estimated full 4-node run, ORs not looked for: about 2.7 hours per rule set on 4 cores (gates 39
min, NOT 45 min, memory 78 min).

First look (2026-11-25): a random sample of 2,000,000 of the 143 million 4-node graphs (1.4%,
`python tools/run_fast.py 4 2 --sample 2000000`, about 6.5 minutes for all three rule sets) found
no AND, XOR, A AND NOT B, NOT or one-bit memory on any rule set.

## Evolutionary search (2026-11-25)

Listing every graph stops being possible past 4 nodes, so `orbgraph/evolve.py` breeds graphs
instead: a population of 512 random graphs, each scored, the best 16 kept as they are, the rest
made from winners of small tournaments by mixing two parents' rows and changing one to three
weights, plus a few fresh random graphs each generation. The pulse size is one of the genes; the
input nodes are fixed (renaming nodes makes any other choice the same graph).

The score uses the same random scripts as the exact tests, but gives partial credit so evolution
can climb: the share of right answers in each kind of moment (for AND: "A alone", "B alone",
"A and B", "the waits"), averaged so that the "should answer" side and the "should be silent" side
count half each. Only a graph that passes the exact test scores 1.0 (`tests/test_evolve.py` checks
this against the exact tester on 4,500 three-node graphs, every target, every rule set). Every hit
is checked again with the plain numpy simulator, and on 20 fresh scripts it was never bred on.

Speed: about 17 microseconds per graph on 4 cores at 5-6 nodes (compiled per graph size), so one
run of 300 generations takes about 3 seconds.

First small run (`results/evolve-small`, 5 and 6 nodes, weights 0..2, 3 runs of 300 generations
per target and rule set, 4.3 minutes in all): ORs on every rule set, all 144 passing the fresh
scripts too (but random graphs already contain ORs, so they turn up in the first generation).
**No AND, XOR, A AND NOT B, NOT or memory.** The scores climb and then stall; the closest:
memory 0.944 (6 nodes, pushback: wrong on 5 of 19 reads of a 0 and 1 of 22 reads of a 1), XOR
0.946 (5 nodes, no pushback with spill), AND 0.906, A AND NOT B 0.875, NOT 0.774. See
`results/evolve-small/summary.txt` for each near miss and what it gets wrong.

## Growing search (2026-11-25, not run yet)

The long evolutionary run (360 runs at 6 and 8 nodes) found nothing, and its best scores stopped
at the same values on every seed: A AND NOT B at 0.833 is "answer A, ignore B". The population
fills up with copies of one easy answer, and a big random graph has so many weights that almost
every small change makes it worse. `orbgraph/grow.py` changes how the search moves, in the spirit
of NEAT:

- **Start small**: every graph starts with the input nodes plus one node.
- **Grow by splitting an edge**: an edge i -> j of weight w becomes i -> k -> j (both w). The new
  node passes on exactly what it gets, one tick later, so the grown graph still does what its
  parent did, and later changes can give node k a job.
- **Grow when stuck**: the largest size allowed goes up by one each time the best score has not
  improved for `--patience` generations (60), up to `--max-n` (8). Below it, each child has a 3%
  chance of gaining a node.
- **Species keep variety**: graphs are grouped by size and by what they get right (the share right
  in each kind of moment, rounded to eighths). Each species keeps its best graph and gets its own
  share of children (more for better species, `--pressure`), and parents are only mixed inside a
  species. So "answer A, ignore B" can no longer take over the whole population, and a newly grown
  graph gets time to improve before it must beat the old winners.

The score and the final checks are exactly evolve.py's. Graphs are scored at their real size.

First small run (2026-11-26, `results/grow-small-anotb`, A AND NOT B, 2 runs x 300 generations of
1,024 graphs per rule set, 49 seconds in all): no hit, but every run left the 0.833 trap ("answer
A, ignore B") that the long evolutionary run could not leave in 1.1 billion graphs on some seeds.
Best scores 0.861 to 0.899 with 4 to 6 nodes; the old long run's best was 0.907 with about 1,800
times more graphs. The closest graphs now get "A and B" partly right (13 to 21 of 25) instead of
never. Allowed sizes grew to 6 or 7 in 300 generations; there were 150 to 400 species, of which
only the best 40 had children.

## The exact overflow rule and rears (2026-11-26)

Kayra wants every rule exact: no rounding and never a tiebreak. The game's pushback shares are
rounded down (floor), so they had to go. Every rule below was tried on the bounce study's random
sample (`results/bounce-study/REPORT.md`): 200,000 gate graphs at each of N = 3, 4, 5, weights up
to 2, 60% of edges with a random rear, every input choice and pulse 1 to 4, the same seeds for all.

| Rule | AND | XOR | A AND NOT B |
|---|---|---|---|
| All or nothing (nothing goes in unless everything fits) | 1,059 | 8 | 6 |
| Equal shares (1 orb per batch per round) | 1,063 | 0 | 0 |
| Heavy first (sizes from the biggest down; the first misfit jams the door) | 1,054 | 12 | 6 |
| Heavy first + the game's valve (a single misfit squeezes in) | 1,035 | 14 | 1 |
| Heavy first + the valve only for a lone packet | 1,025 | 13 | 0 |
| **Fit: misfits bounce, heavy first among the rest (chosen)** | **1,121** | **12** | **0** |

Why equal shares is weak: on overflow it always fills the room, so the node always fires, and two
arrivals meeting can never stop a firing; every blocker needs that. Why fit was chosen over heavy
first (Kayra): a packet that doesn't fit has no business stopping smaller ones that do. Its cost on
the random sample is A AND NOT B, but the sample is crude. The game's 5x5 memory fails on every
exact rule: it needs 2 + 1 orbs into room 2 to keep all 3, which only the rounding allowed.

Growing search, A AND NOT B, 3 runs x 300 generations of 1,024 graphs, max 8 nodes, rears changed
in 30% of children (`--rears 0.3`):

| Rules | Runs with a hit | Best scores |
|---|---|---|
| fit + rears (`results/grow-fit-anotb`) | **2 / 3** | 1.0, 1.0, 0.98 |
| shares (rounded) + rears | 0 / 3 | 0.993, 0.952, 0.993 |
| fit, no rears | 0 / 3 | 0.862, 0.862, 0.862 |

Both hits have 4 nodes and pass the official and the held-out scripts: the first A AND NOT B the
growing search has found. One of them, nodes A, B, G (a ground node) and Y:

```
A --2--> Bn,  A --2--> Y,  Bn --1--> Bn (itself),  Bn --2--> G,  Y --2--> Bn (rear: the exit).  Pulse 4.
```

Bn rests holding 2 (room 1). A alone: A's 2 can't fit, so it goes back into A; a tick later Y's 2
can't fit either and bounces into the exit: the answer. With B, B's 4 orbs make Bn fire for a few
ticks, which changes its room, so Y's batch goes in and nothing bounces out. Then Bn settles back
at 2. A keeps 0 or 2 orbs between events; both work.

The same settings on NOT and memory (`results/grow-fit-not-memory`) found graphs that pass the
official scripts but **fail the held-out ones**: they learned the scripts' timing, not the job.
They don't count.

Not done yet: the GPU score has no rears or fit (it refuses them); the exhaustive listers
(`fastenum.py`, `run_fast.py`) list weights only, without rears.

## Wells, inlets, controllers and labels (2026-11-26, step 1)

Decided with Kayra: the outside world and agents are one idea, controllers (players, in the game's
words), told apart by what they can see; every run is labeled by the most outside help it had;
inputs land as inlet packets; wells give the graph its own orbs. Built in this step: wells (n orbs
every k ticks), inlet inputs, blind controllers that own whole nodes, the three labels with the
"orbs fed / settings edited" record, and labels on every growing-search hit. Agents are next.

Inlets are honest, and they cost: the growing search's A AND NOT B (3 runs x 300 generations,
`--rears 0.3`) went from 2 of 3 runs with a hit (dropped inputs) to **0 of 6** with inlets (two
batches of 3 runs, best scores 0.876 to 0.946; `results/grow-fit-inlet-anotb`). Both 4-node machines
found before fail with inlets: in their resting state the A node already holds 2 orbs, so A's input
packet of 4 no longer fits and is refused. They only worked because dropped inputs could not be
refused. The closest graph now (3 nodes, 0.946) is right on every B-alone moment and every wait,
and misses 2 of 29 A-alone and 3 of 25 A-and-B moments.

XOR and AND are still found quickly with inlets (XOR in 2 of 2 short runs, 3 nodes; AND in 1 of 2).

Not done yet: the searches don't place controllers (they can be given by hand; wells: see the next
section); the GPU score refuses rears, wells, fit and inlets; local controllers (agents) are not built.

## The growing search places wells (2026-11-26)

Built: wells in the growing search's graphs (`--wells`, see "Wells" above; off by default, and with it
off a run repeats the old one exactly, checked on two runs before and after the change), plus
`tools/check_hits.py`, which runs every hit on hundreds of fresh scripts.

Small comparison, A AND NOT B, `pushback+fit+inlet --rears 0.3`, 6 runs x 300 generations each
(`results/grow-wells-small`):

| | runs with a hit | best score per run | graphs scored | time |
|---|---|---|---|---|
| wells off | **0 / 6** | 0.876, 0.946, 0.908, 0.881, 0.899, 0.897 | 1.84 M | 139 s |
| wells on (`--wells 0.3`) | **6 / 6** | 1.0 in every run | 1.00 M (runs stop at a hit) | 89 s |

Every hit uses wells. Checked on 300 fresh scripts for each of: waits up to 24 or 48 ticks, and a
"boot" of 0 or 40 quiet ticks before the first event (`results/grow-wells-small/check.txt`):

- 4 hits (two with 3 nodes, two with 4) pass every script in every setting.
- 1 hit (4 nodes) fails the held-out scripts, but only because of its own start-up: given 40 quiet
  ticks to settle first, it passes every script. It is a real machine that needs time to boot.
- 1 hit (5 nodes) is fake: it fails about half the scripts in every setting.

So 5 of 6 runs found a real A AND NOT B on the official rules. Why wells help: a well keeps a node
topped up to a resting level, a "primed" start, and the earlier studies found that pushback blocks only
from primed starts. For example one 3-node hit: A's node has a well of 2 orbs every tick and threshold
2, and it sits at rest holding 1 orb, so the well's packet of 2 never fits and is refused (a full well
stops pumping). A's input of 1 fills it exactly and starts a short chain that ends, 3 ticks later, with
B's node refusing an orb from A's node, which bounces out of the exit (that edge's rear): the answer.
B's input shifts the resting state of the other two nodes, so the same chain ends with the orb taken:
silence. After every event the graph settles back to rest.

Label, said plainly: every one of these hits is **blind-controlled** ("orbs fed": the test feeds
A and B in). It runs on its own wells, which are layout and add no label, but it is not self-sustained.

One thing the official test does not catch: the first event always comes at tick 0, so a machine whose
start-up would make a stray output can hide it behind that first event's answer window. The boot
check in `tools/check_hits.py` catches that.

## The fixed boot, and wells on NOT, memory and XOR (2026-11-26)

**The boot.** A second look at the wells hits (in the chat after PR #10) found that all five real ones
answer wrong when their first event lands while their wells are still filling the nodes to their
resting levels (boots of 1 to 11 ticks). The old test hid this because its first event came at tick 0,
which happens to line up with the fresh start. Kayra's decision: every test starts with a fixed boot of
64 quiet ticks (see "Tests: how a machine is checked" above). It is in every place the protocol is used:
`experiments.py`, the compiled scorers of the evolutionary and growing searches, `exact_pass`,
`fasttest.py` and `tools/check_hits.py`. Every hit saves `boot` and `boot_out`.

What changed in old numbers, said plainly: nothing for graphs without wells. The PR #10 wells hits,
re-checked under the new protocol (`results/grow-wells-small/check-boot.txt`; the old
`check.txt` stays as it was): hits 0 to 4 pass everything (official, held-out, 900 fresh scripts after
boots of 64, 80 and 120 with waits up to 99, first answer right after every boot from 12 up to 120).
Hit 1, which failed the held-out scripts without a boot, now passes them. Hit 5 is still fake: it now
also fails the official scripts (4 of 6), and its first answer is wrong after every boot from 4 to 120.

**Wells on NOT, memory and XOR.** The same small size as PR #10: `pushback+fit+inlet --rears 0.3`,
6 runs x 300 generations of 1,024 graphs, wells on (`--wells 0.3`) and off, with the boot
(`results/grow-wells-boot/<target>-<on|off>/`, each with `check.txt` from `check_hits.py --scripts 300`):

| target | wells | runs with a hit | hits that pass the checker | best score per run | time |
|---|---|---|---|---|---|
| NOT | on | 3 / 6 | **1** of 3 (3 nodes) | 1.0, .881, .929, 1.0, 1.0, .940 | 117 s |
| NOT | off | 2 / 6 | **1** of 2 (3 nodes) | .893, 1.0, .964, .964, .988, 1.0 | 99 s |
| memory | on | 0 / 6 | none | .993, .983, .987, .983, .977, .988 | 176 s |
| memory | off | 0 / 6 | none | .956, .961, .956, .964, .947, .980 | 151 s |
| XOR | on | 6 / 6 | 9 of 9 (3 nodes) | 1.0 in every run | 12 s |
| XOR | off | 5 / 6 | 6 of 6 (3 nodes) | 1.0 x5, .946 | 44 s |

- **NOT: the first NOTs on the official rules that pass the checker**, one in each setting, both with 3 nodes. Each
  passes the official and held-out scripts and 900 fresh scripts with waits up to 99. The wells-on one
  answers right after every boot from 0 to 120; the wells-off one needs a boot of 10. The other three
  NOT hits are fakes, failing from about a tenth to more than half of the fresh scripts, as the earlier NOT "hits"
  did. Wells did not help NOT here (one real NOT each way); the power clock already gives it a primed
  resting state. NOT sends output during its boot (12 to 16 orbs), as expected for a clock: only its
  answer windows are judged.
- **Memory: still not found.** Wells lift the best scores (about .98 against .96), and the closest
  (6 nodes, .993) gets every moment right except one Read while the bit is 0.
- **XOR: found either way**, as before (PR #9). Wells make it faster, but most XOR hits use no wells.

Labels: every hit here is **blind-controlled** ("orbs fed"); NOT is also fed its power (the old NOT
test, replaced on 2026-11-30: these NOTs don't count until found again with the quiet test).

## NOT with the quiet test (2026-11-30)

The new NOT test (64 quiet ticks, no power; see "NOT's test" under Tests) on the same small size as
PR #11: `pushback+fit+inlet --rears 0.3 --wells 0.3`, 6 runs x 300 generations of 1,024 graphs
(`results/grow-not-quiet/`, 86 s in the cloud):

| runs with a hit | hits | hits that pass `check_hits.py` | best score per run |
|---|---|---|---|
| **3 / 6** | 5 | **3, all the same 2-node graph** | .988, 1.0, 1.0, 1.0, .976, .940 |

So NOT is found again without the test's power, and it is smaller than PR #11's (2 nodes against 3):

```
A --2--> A (itself, rear: drain)            pulse 2
C --1--> A (rear: the exit),  C has a well of 1 orb every 4 ticks
```

At rest A keeps 2 orbs circling through itself, so the orb C sends every 4 ticks doesn't fit and
bounces out of the exit: two orbs in every 8-tick window, the "yes". A's input of 2 lands in the same
tick as the circling 2: equal packets share one fate, so both are refused, the circle stops, and for
a while C's orbs go quietly into A, the "no", until A is full and circles again. It passes the
official and held-out scripts and 900 fresh scripts (boots 64, 80 and 120, waits up to 99); it
answers wrong only when the first event comes in the first 8 ticks of the boot. The other two hits
are fakes (they fail about half the fresh scripts). It is **blind-controlled** ("orbs fed": its input),
and runs on its own well.

Against the signal standard as first proposed it was not ready to chain: its "yes" was 1 + 1 orbs over
two ticks and its delay followed its own clock. With the system clock and an output port (decided
2026-11-30) it meets every check on a clock of 8, or of 12 with its well retuned, but at pulse 2, not
the library's 3. With node 0 and the port sized to 3 by hand (Kayra, 2026-11-30) it is the library
NOT: pulse 3, clock 12; with its well matched (1 orb every k ticks) it works on P = 3k (see "The
signal standard", the NOT family).

## Edge delays, built (2026-11-30)

Roadmap step 2. Every edge now has a delay (see "Edge delays" under "How orb graph works"), in the
numpy simulator, the plain reference and the compiled tick.

**Old graphs are unchanged.** A graph with no delays runs the old code. `tests/test_delays.py`
checks that "every delay 1" gives the same exits and stored orbs on every tick as no delays, in all
three ticks, on random graphs with rears, wells and inlets under six rule sets, and that every part
in `parts/derived.json`, `parts/not-family.json` and `parts/fanout.json` gets the same check result
both ways. With random delays 0 to 4 the three ticks agree tick for tick and the books balance every
tick (the tests exercise waves past wave 1 and refusals inside waves).

**Two details, decided by Kayra 2026-11-30 (PR #19 review):**
1. A delayed exit edge (d > 1) counts d - 1 ticks after the firing, so every extra tick of delay is one
   tick later (Claude's reading, accepted).
2. Every echo travels max(d, 1) ticks, whatever its rear (Claude had proposed that echoes into the exit
   or a drain act at once; changed). An echo into the exit counts with the same offset as an exit edge,
   max(d, 1) - 1 ticks after the refusal, so delay 1 repeats the old rule exactly. Tests: a long edge
   refused into an exit rear counts max(d, 1) - 1 ticks after the refusal; one refused into a drain
   reaches the reservoir then, with the books balanced every tick.

**First measurement: the bounce into a port always costs its tick** (`tools/delay_port.py`,
`results/edge-delays/port.txt`). Every part with an output port was checked on its clock with every
edge into the port given delay 0. Nothing changed: every port in the library (memory, the A AND NOT B
ports, the NOT family) is fed by a bounce, not an edge, and an echo always takes a tick. The tick a
delay-0 edge saves is the wiring tick from the port into the next part, which the single-part
checker can't see (delay 0 and 1 into the exit count the same); it is to be measured in the
composed OR (Kayra, 2026-11-30).

**The compiled score learned delays** (Kayra's review, 2026-11-30): `evolve._score_one_d` scores
graphs with delays, and agrees with the exact numpy check (`tests/test_delays.py`). The growing search
does not place delays yet (no delay columns in its graphs, no delay mutation); that is the next step,
waiting for Kayra's go, followed by one small measurement (one target, delays from {0, 1, 2}).

## The growing search with delays (2026-11-30)

Kayra's review of PR #19: teach the fast scorer delays, then measure small (one target, delays from
{0, 1, 2}) against the 6-run base rate, and widen to 0-8 only if delays lift the run counts.

Built: `evolve._score_one_d` (the compiled score on the delay tick), and the growing search places
delays (`--delays 0,1,2`, `--p-delay` 0.3: see `orbgraph/grow.py`). With `--delays` left out nothing
changes, not even one random number.

Measured on AND, the same settings as the base rate (PR #17's: pushback+fit+inlet, K 2, pop 1024,
300 generations, rears 0.3, wells 0.3, seeds 0-5), counting runs with at least one part ready to chain
(duplicates removed), every hit through `check_hits.py`:

| delays allowed | runs with a hit | runs with a ready part | hits passing check_hits | results |
|---|---|---|---|---|
| none (base rate, the base-rate thread) | | 2 of 6 | | |
| {0, 1, 2} | 4 of 6 | **4 of 6** | 4 of 4 | `results/grow-delays-small` |
| 0 to 8 | 3 of 6 | **0 of 6** | 2 of 3 | `results/grow-delays-wide` |

Every hit with delays uses them (each has at least one edge with delay 0 or 2). Delays {0, 1, 2} lifted
AND from 2 to 4 of 6, still under the 5-of-6 bar; six runs are few, so this is a hint, not proof. The
wide range 0 to 8 made it worse: no ready part, and one hit that fails `check_hits`. The small range
stays the one to use.

**Against restarts, the current default** (Kayra, 2026-11-30: delays only count as a help if they
beat restarts alone). The same budget as 24 runs of 75 generations (seeds 1000-1023), counted as 6
groups of 4 by `tools/restart_groups.py` (from PR #22), runs with at least one part ready to chain:

| target | restarts, no delays (PR #22, `results/grow-base-rate-restarts`) | restarts, delays {0, 1, 2} (`results/grow-restarts-delays`) |
|---|---|---|
| A AND NOT B | 3 of 6 | 3 of 6 |
| XOR | 3 of 6 | 2 of 6 |
| AND | 6 of 6 | 5 of 6 |

**A negative result (Kayra, 2026-11-30): delays {0, 1, 2} don't help the search on A AND NOT B, XOR or
AND.** Against restarts they tie on A AND NOT B and come out one group
lower on XOR and AND. The earlier lift on AND (2 to 4 of 6 with long runs) was smaller than what
restarts alone give (6 of 6). The run without delays reuses PR #22's result: with `--delays` left out
the search draws exactly the same random numbers, so a re-run would repeat it.
All 17 ready hits of the delay run pass `check_hits.py` (`results/grow-restarts-delays/check-hits.txt`),
so the delay column is not lowered by fake hits.
`--delays` stays in the search, off by default. It is a candidate to retry if the search is ever aimed
at a timing-heavy target, such as a memory cell.

