# CLAUDE.md

Explain each step in plain words: what you did and why.
Measure small first; run big searches only on the version Kayra likes.

- The README is short on purpose (Kayra, 2026-12-03): what orb graph is, ten lines on how it works, a quick
  start, credits, citing, license. The documentation lives in `docs/`, and `docs/README.md` lists every
  section with the file that holds it (older files cite "README, section name"; that list finds them).
  New documentation goes into the docs/ file it belongs to, not the README. A new section heading also
  goes into the list in `docs/README.md`.

- The rules live in `orbgraph/sim.py` (fast) and `orbgraph/reference.py` (slow, plain), plus the
  compiled tick `_tick` in `orbgraph/fasttest.py` that the searches use. Change a rule in all three;
  `tests/test_sim.py` and `tests/test_rears.py` compare them tick for tick and check conservation.
- A graph may have several exits (Kayra, 2026-11-30, a format change): weights N x (N + E), one target
  per exit in a part's `"outputs"`. sim.py and reference.py handle any E; the compiled tick reads one
  exit (searches only) and refuses a graph with more (`fasttest.graph_of` for part files). Old one-exit files load and run exactly as before (`tests/test_sim.py`).
- Edge delays (Kayra's design 2026-11-27, built 2026-11-30): every edge has a delay (0 = same-tick
  waves, d > 1 = lands d ticks later, every echo takes max(d, 1) whatever its rear; into the exit
  counts one tick sooner, like an exit edge). No delays = every delay 1 = the old tick,
  checked in all three ticks by `tests/test_delays.py`. A graph with delay columns must be read with
  `split_graph(..., delays=True)`. The compiled scores take delays (`evolve._score_one_d`); the growing
  search places them with `--delays` (off by default: no help on A AND NOT B, XOR or AND, Kayra 2026-11-30).
- Rules are exact: no rounding and never a tiebreak (Kayra, 2026-11-26). The official rule set is
  `pushback+fit+inlet`: the `fit` overflow, rears per edge, inputs landing as inlet packets. The old
  switches (`share`, dropped inputs) stay so old results repeat exactly.
- `docs/how-it-works.md` ("How orb graph works") is the plain-words description of every rule. Keep it in step with
  the code: a rule change is not done until that section says it clearly.
- Controllers and labels live in `orbgraph/controllers.py`. Every result says its label
  (self-sustained, blind-controlled, agent-controlled) and what the outside did.
- One file format, two authors: humans and the search write the same plain graph files, and the
  simulator only reads them. A text format, a viewer or an editor never gets rules of its own.
  Every part records its origin (hand-built or found by search) and goes through the same checker.
- `docs/goals-and-roadmap.md`: "Roadmap" is the order of work, and "Decided designs, not built yet" holds Kayra's decisions
  waiting to be built: read both before starting a step.
- The text format (`orbgraph/text.py`, `tools/orb_text.py`, docs/how-it-works.md "The text format", Kayra 2026-11-30):
  a second spelling of the part JSON, never rules of its own. One source per part: a hand-built part's
  `.orb` in `parts/text/` is its source (`orb_text.py write` makes `parts/hand-built.json` from it); for
  derived and found parts the JSON is the source and their `.orb` is generated ("don't edit"). Re-run
  `python tools/orb_text.py write` after changing a library part or its card, then `check`. The card
  fingerprint is from the graph arrays only. `tests/test_text.py` round-trips every graph and checks that
  shuffling a library part's node order changes nothing, tick for tick (no tiebreaks).
- Run files for the viewer (`tools/orb_run.py`, `orbgraph/record.py`, docs/how-it-works.md "Run files", Kayra 2026-12-01):
  made by `reference.step(..., rec=Recorder())`. The recorder only listens (every hook is behind `if rec`);
  if you touch the reference tick, keep its hooks in step, and `tests/test_record.py` checks that the
  recorder changes nothing, that its orbs in flight match the tick's sums and that the orb count holds.
  `viewer/viewer.html` plays run files (`orb_run.py --html` builds one in); it reads numbers only, never
  computes physics. Node positions and per-edge speed are decided but not built (docs/goals-and-roadmap.md "Decided designs, not built yet").
- Orbs spent per operation (`standard.orbs_spent`, `tools/part_cost.py`, Kayra 2026-12-01): taken from the
  reservoir (accepted inputs + accepted pumps) minus orbs out of the exits (every exit is an answer exit), per
  event kind beyond idle, plus the idle cost per period. On every card (`orbs_spent`), information only, decides
  nothing. `Batch.refused_pump` is a record, like `refused_inlet`.
- Never add a "loop until stable" step: a closed graph can fire forever. Everything goes tick by tick.
- Every result saves the rules and the protocol it was made with.
- The test protocols in `orbgraph/experiments.py` (`PROTOCOL`) are final for v1 (Kayra, 2026-12-02; `PROTOCOL["status"]`).
  Every test, NOT included, starts after a fixed quiet boot (`PROTOCOL["boot"]`, 64 ticks), and NOT
  gets no power (`PROTOCOL["not_test"]` "quiet", since 2026-11-30; "power" repeats the old NOT test, and
  NOT hits without a `not_test` used it). The compiled scorers, `exact_pass`, `fasttest`, `experiments`
  and both checkers all use them; `boot=0` repeats results from before 2026-11-26. Nothing counts as
  found until `check_hits.py` passes it.
- The signal standard (`orbgraph/standard.py`, `tools/check_parts.py`, docs/signal-standard.md),
  decided by Kayra 2026-11-30: m = 3 for the library, events on a system clock of P ticks (P must be
  in every part's "clocks that work"; the NOT is a family, well 1/k on P = 3k, `parts/not-family.json`,
  so the library works on P = 3k from 12, checked to 24), six checks: right answers, exactly m (gain-k parts: k x m), one tick, one
  fixed delay for every event kind, clean reset within the clock period (ideal twin), drain outputs
  (a bounce answer needs an output port: one node, one tick, decided by Kayra). Refused inputs are
  allowed. Cards record settle time, the clocks that work and cycle time (off-clock speed,
  information only: it decides nothing). `check_hits.py` still decides whether a hit counts as found.
  Hand-built parts go in `parts/hand-built.json`; derived ones (ports, scaling) in `parts/derived.json`
  via `tools/derive_parts.py`, originals kept. The library is one canonical part per function
  (`parts/library.json`, Kayra's picks; `tools/library.py` writes `results/part-check/library.txt`
  and the whole-library clocks from the canonical parts only); the catalogue keeps every part that
  passes (`results/part-check/catalogue*`, `not-family*`). A part with its own `clock` is checked on
  it; a derived part with a hand step (the library NOT)
  says so in its origin. Scaling is exact only under fit with no leak-one.
  The growing search puts every hit through the standard at the end of each run (as found and as
  its library candidate: port, scaled to m = 3, gain k; NOT hits also the NOT recipe), saved with the hit;
  duplicates across runs are merged. It changes nothing in the search. Each run is 4 restarts by default
  (`--restarts`, Kayra 2026-11-30; 1 = one long run). Two switches aim the search at the standard:
  `--stop-at ready` (stop only at a hit ready to chain) and `--credit` (partial credit for exact graphs).
- Composition (`tools/compose.py`): parts are wired by the wiring rule only (exit edges become edges
  into the next part's input with a drain rear, inputs reordered to nodes 0, 1, ...); a composed part
  is checked like any other part. A wire may carry a delay (5th element, default 1). The composer's rule
  is **align** (Kayra, 2026-12-01): every path into a merge point arrives on the same tick, as early as
  possible, not "pad to equal". The library OR is Kayra's 4-node OR by refusal (`parts/text/refusal-or.orb`, 2026-12-02); the composed ORs are in the catalogue.
- Waste sinks (Kayra, 2026-12-01; `orbgraph/sinks.py`, docs/signal-standard.md "Waste sinks"): spent orbs leave through
  drains, not ground nodes. A waste sink is a node whose only edge is a self-loop of 1 (room 1), every edge
  into it has a drain rear, no rear points at it; it is recognised from the graph, never stored as data.
  No rule and no file field is involved. The checkers watch every sink on every tick (`sinks.WatchedBatch`,
  used by `standard.boot_part` and `evolve.exact_details`): a sink that takes an orb fails the part. Cards
  carry `waste_sinks`, `sink_filled` and `drained` per event kind (`sim.Batch.drained`, a record only: fired
  orbs refused into a drain this tick). `tools/derive_sinks.py` makes `parts/waste-sinks.json`; the library
  AND is now the AND by refusal (`parts/text/refusal-and.orb`, no sink needed), originals kept in the catalogue. The library buffer is the hand-built refill
  buffer (`parts/text/refill-buffer.orb`, 1 orb spent per input, Kayra 2026-12-01).
- The no-ground check (Kayra, 2026-12-02; docs/signal-standard.md "The no-ground check"): the clean-reset twin compare counts
  the orbs in ground nodes (`standard.GROUNDS_IN_TWIN`, `twin_state`, `_part_state`; saved in every protocol as
  `grounds_in_twin`), so a ground that fills on an event fails "clean reset". `sim.state_matrix` is unchanged (the
  searches' repeat detection still leaves grounds out). No library part has a ground: the memory cell is the busy-sink
  version (`parts/text/sink-memory.orb`, hand-built hit 4), gain 2 the waste-sink one. `library.py` lists parts that
  miss it as "kept"; old cards (no `grounds_in_twin`) on parts with grounds count as missing it.
- Busy sinks (Kayra, 2026-12-02; `sinks.busy_sinks`, `standard.busy_sinks_of`): only edge a self-loop of w >= 2, a
  well, drain rears in, no rear at it. `WatchedBatch` holds each to its rhythm (exactly w orbs held or in flight out of
  it) from the first tick it is in it, and `end_boot()` fails one not in it by the end of the boot. Waste and busy sink
  breaks both count in `filled` / `sink_filled` ("a sink left its state"), which fails the part. Pass `busy_sinks_of(h)`
  to every `boot_part`.
- Several exits in check_hits (Kayra, 2026-12-02): each exit judged by its own target (`"outputs"`), same scripts,
  boot scan per exit (`evolve.exact_details(..., outputs=...)`, `experiments.run_script(..., all_exits=True)`).
  Nothing with several exits counts as found until it passes. The composer takes `exits=[(part, exit), ...]` to say
  which unwired exit becomes which composed exit (without it: part order, then exit order); use it for any part
  with two exits (the full adder, `compose.composed_full_adder`, check targets `SUM3` / `CARRY3`).
- Pipelined reading (Kayra, 2026-11-30): on a clock the answer is what comes out exactly at the fixed
  delay d (d may exceed P); a composed part is clean when every part inside settles within P.
  `check_part(..., window=True)` keeps the old window reading. A NOT needs its input on a clock tick.
- v1 (Kayra, 2026-12-02): v1 freezes **the rules and the file format** only. File format 1 (`orbgraph/fileformat.py`:
  `"format": 1` in every part file's meta, `format 1` in every .orb; missing = 1; a newer one is refused). A later field
  must be optional with a default that means the old behaviour (edge speed waits for v2). Fit-momentum, a well phase
  and signed orbs are outside v1 (docs/goals-and-roadmap.md "Later: law switches and experiments"), only ever as switches off by default.
  The library has its own version (`parts/library.json` meta `version`, library 1.0) and can grow. The pin:
  `results/v1-runs/` (one run file per library part, `tools/pin_v1.py`) and `tests/test_v1_pin.py`, which fails on any
  change. Never edit or re-make those run files; a meant change is a v2 with new ones. Cards the library reads are
  refreshed with `tools/refresh_cards.py`; every other card file is history.
- The compiler (docs/compiler.md, Kayra's decisions 2026-12-10): `orbgraph/netlist.py` reads gate netlists
  (`.net`), `tools/netlist.py` compiles them onto library 1.0 through `compose.compose` only (align rule, gain-2
  splitters, NOT inputs on the clock) and checks them against their own truth tables. No rule of its own.
- Persistent World is where this came from: read it for ideas, never change it.

Run the tests with `python -m pytest -q`.
