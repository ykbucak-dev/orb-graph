# How orb graph works

The rules of orb graph in plain words, the file and text formats, run files, the viewer and the v1 pin. Back to the [README](../README.md).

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
