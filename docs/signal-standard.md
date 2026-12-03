# The signal standard and the parts

The signal standard every library part meets, the library and the catalogue, and every hand-built and composed part. Back to the [README](../README.md).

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
