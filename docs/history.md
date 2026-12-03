# History

Dated logs of the searches, measurements and rule changes, oldest first. The current rules are in [how-it-works.md](how-it-works.md); where a log and that file differ, that file wins. Back to the [README](../README.md).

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
64 quiet ticks (see "Tests: how a machine is checked" in [how-it-works.md](how-it-works.md)). It is in every place the protocol is used:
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
