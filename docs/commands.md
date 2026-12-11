# Commands and files

Every command, and what each file in the repository is. Back to the [README](../README.md).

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
python tools/netlist.py examples/full-adder.net   # compile a gate netlist into one orb graph and check it (docs/compiler.md)
python tools/netlist.py --random 40 --seed 2      # compile and check 40 random circuits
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
