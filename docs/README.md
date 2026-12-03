# The docs

Until 2026-12-03 all of this was one long README. It was split into these files word for word,
nothing rewritten. Older files (part origins, result files, run files) cite sections as
"README, section name": every section is listed below with the file that holds it now.

| file | what's in it |
|---|---|
| [how-it-works.md](how-it-works.md) | The rules of orb graph in plain words, the file and text formats, run files, the viewer and the v1 pin. |
| [signal-standard.md](signal-standard.md) | The signal standard every library part meets, the library and the catalogue, and every hand-built and composed part. |
| [goals-and-roadmap.md](goals-and-roadmap.md) | What orb graph is for, the research goal, the order of work, ideas for later and decided designs not built yet. |
| [commands.md](commands.md) | Every command, and what each file in the repository is. |
| [history.md](history.md) | Dated logs of the searches, measurements and rule changes, oldest first. |

## Every section and where it lives

- What orb graph is for (Kayra, 2026-11-27): [goals-and-roadmap.md](goals-and-roadmap.md)
  - What it has that real electronics doesn't: [goals-and-roadmap.md](goals-and-roadmap.md)
  - Who builds: humans and machines (Kayra, 2026-11-30): [goals-and-roadmap.md](goals-and-roadmap.md)
  - Analog, built from pulses (a design claim, not built yet): [goals-and-roadmap.md](goals-and-roadmap.md)
- The research goal (Kayra, 2026-11-27): [goals-and-roadmap.md](goals-and-roadmap.md)
- Roadmap (updated 2026-12-02): [goals-and-roadmap.md](goals-and-roadmap.md)
  - Contraption ideas (2026-11-27): [goals-and-roadmap.md](goals-and-roadmap.md)
- Later: law switches and experiments (not part of v1): [goals-and-roadmap.md](goals-and-roadmap.md)
- Decided designs, not built yet: [goals-and-roadmap.md](goals-and-roadmap.md)
  - Edge delays (Kayra, 2026-11-27; built 2026-11-30): [goals-and-roadmap.md](goals-and-roadmap.md)
  - Edge speed (Kayra, 2026-12-01; waits for v2): [goals-and-roadmap.md](goals-and-roadmap.md)
  - Node coordinates, for the viewer only (Kayra, 2026-12-01): [goals-and-roadmap.md](goals-and-roadmap.md)
  - Agents remember only through orbs (Kayra, 2026-11-26): [goals-and-roadmap.md](goals-and-roadmap.md)
- The hand-built memory cell (2026-11-26): [signal-standard.md](signal-standard.md)
- The signal standard (decided by Kayra, 2026-11-30): [signal-standard.md](signal-standard.md)
  - The library and the catalogue (Kayra, 2026-11-30): [signal-standard.md](signal-standard.md)
  - Waste sinks: no orbs piling up in grounds (Kayra, 2026-12-01; `orbgraph/sinks.py`, `parts/waste-sinks.json`): [signal-standard.md](signal-standard.md)
  - Fan-out: the splitter and the gain-2 buffer (Kayra, 2026-11-30; `results/fanout/`): [signal-standard.md](signal-standard.md)
  - The composed OR (Kayra, 2026-11-30; `tools/compose.py`, `parts/composed.json`, `results/composed/`): [signal-standard.md](signal-standard.md)
  - The composed OR with edge delays (Kayra, 2026-11-30 and 2026-12-01; `python tools/compose.py --delays`, `results/composed/or-delays.txt`): [signal-standard.md](signal-standard.md)
  - Orbs spent per operation (Kayra, 2026-12-01; `tools/part_cost.py`, `results/part-check/cost.txt`): [signal-standard.md](signal-standard.md)
    - A cheaper gain-2 buffer, by hand (2026-12-01; `parts/text/refill-buffer.orb`, `results/part-check/refill-buffer.txt`): [signal-standard.md](signal-standard.md)
    - A cheaper AND, by hand (2026-12-01; `parts/text/refusal-and.orb`, `results/part-check/refusal-and*.txt`): [signal-standard.md](signal-standard.md)
    - A cheaper A AND NOT B, composed (2026-12-01; `tools/compose.py` `composed_aanb`, `results/composed/aanb*.txt`): [signal-standard.md](signal-standard.md)
    - The OR by refusal, Kayra's design (2026-12-02; `parts/text/refusal-or.orb`, `results/part-check/refusal-or*.txt`): [signal-standard.md](signal-standard.md)
    - The half adder by refusal, Kayra's design (2026-12-02; `parts/text/sum-carry.orb`, `results/part-check/sum-carry*.txt`): [signal-standard.md](signal-standard.md)
    - check_hits on parts with several exits (Kayra, 2026-12-02): [signal-standard.md](signal-standard.md)
    - The full adder, composed (Kayra, 2026-12-02; `tools/compose.py` `composed_full_adder`, `results/composed/full-adder*.txt`): [signal-standard.md](signal-standard.md)
  - The no-ground check (Kayra, 2026-12-02; `tests/test_no_ground.py`): [signal-standard.md](signal-standard.md)
  - Pipelined parts (Kayra, 2026-11-30; `results/pipelined/`): [signal-standard.md](signal-standard.md)
  - The parts as found, under the decided standard (`results/part-check/official-rules*`): [signal-standard.md](signal-standard.md)
  - Decided (Kayra, 2026-11-30): [signal-standard.md](signal-standard.md)
  - Parts found on older rule sets (`results/part-check/older-rules.txt`): [signal-standard.md](signal-standard.md)
- How orb graph works: [how-it-works.md](how-it-works.md)
  - The pieces: [how-it-works.md](how-it-works.md)
  - One tick, step by step: [how-it-works.md](how-it-works.md)
  - Landing: what a node takes: [how-it-works.md](how-it-works.md)
  - Rears: where pushed-back orbs go: [how-it-works.md](how-it-works.md)
  - Inputs: how a test feeds orbs in: [how-it-works.md](how-it-works.md)
  - Wells: orbs from the reservoir, by the graph itself: [how-it-works.md](how-it-works.md)
  - Edge delays: how long a packet travels (built 2026-11-30): [how-it-works.md](how-it-works.md)
  - Controllers: acting on a graph while it runs: [how-it-works.md](how-it-works.md)
  - Labels: how much outside help a run had: [how-it-works.md](how-it-works.md)
  - Tests: how a machine is checked: [how-it-works.md](how-it-works.md)
  - Rule sets: [how-it-works.md](how-it-works.md)
  - How a graph is stored: [how-it-works.md](how-it-works.md)
  - The file format version (Kayra, 2026-12-02: v1 freezes the file format): [how-it-works.md](how-it-works.md)
  - The text format (decided by Kayra, 2026-11-30): [how-it-works.md](how-it-works.md)
  - Run files: what the viewer plays (planned with Kayra 2026-12-01): [how-it-works.md](how-it-works.md)
  - The v1 pin (Kayra, 2026-12-02): [how-it-works.md](how-it-works.md)
  - The viewer (planned with Kayra 2026-12-01): [how-it-works.md](how-it-works.md)
  - Where the rules live: [how-it-works.md](how-it-works.md)
- Commands: [commands.md](commands.md)
- Files: [commands.md](commands.md)
- Scoring (2026-11-25): [history.md](history.md)
- The first run: N=3, K=2 (2026-11-25): [history.md](history.md)
- Listing bigger graphs (2026-11-25): [history.md](history.md)
- Evolutionary search (2026-11-25): [history.md](history.md)
- Growing search (2026-11-25, not run yet): [history.md](history.md)
- The exact overflow rule and rears (2026-11-26): [history.md](history.md)
- Wells, inlets, controllers and labels (2026-11-26, step 1): [history.md](history.md)
- The growing search places wells (2026-11-26): [history.md](history.md)
- The fixed boot, and wells on NOT, memory and XOR (2026-11-26): [history.md](history.md)
- NOT with the quiet test (2026-11-30): [history.md](history.md)
- Edge delays, built (2026-11-30): [history.md](history.md)
- The growing search with delays (2026-11-30): [history.md](history.md)
