# orb graph

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24758018.svg)](https://doi.org/10.5281/zenodo.24758018)

The machine side of Persistent World: the same orb physics, with the map taken away. No visuals,
no game, no server. It is built for computers to search, as fast and simple as possible.

## What orb graph is

Orb graph is an electronics simulation with things real electronics can't do. A circuit is a graph:
nodes hold whole orbs, edges carry them, and orbs are never made or destroyed. Signals are exact and
countable, everything moves in lockstep ticks, and the laws themselves are parameters, so the same
circuit can be compared under different physics. Because everything is exact, circuits can be
proven, listed and searched by computer, and designed by hand.

The research goal: find out what it takes for orb graph to be universal for digital circuits, and
which of its rules are actually necessary. The first milestone is a logic base: a library of parts
(AND, OR, NOT, XOR, memory, adders, fan-out) that all meet one signal standard, so the output of one
part is a proper input for the next. Version 1 freezes the rules and the file format.

More: [goals and roadmap](docs/goals-and-roadmap.md).

## How it works, in ten lines

1. Everything happens in ticks, all nodes at once.
2. Each edge has a weight: how many orbs it carries when its node fires.
3. A node's threshold is the sum of its outgoing weights. Holding at least that, it fires once.
4. A node takes what arrives only while it has room (threshold minus what it holds).
5. If packets don't fit, sizes are tried from biggest to smallest: each size goes in whole or back whole.
6. Refused orbs go to the edge's rear: back to the sender, onto another node, out the exit or into a drain.
7. Orbs reaching an exit are the graph's output. Inputs and wells take orbs from a reservoir.
8. A well pumps a fixed packet every k ticks: an exact supply and a clock in one part.
9. Edges have delays: 1 tick by default, longer for a pipeline, 0 to land in the same tick.
10. There is no rounding, no tiebreak and no "repeat until stable" step: everything goes tick by tick.

The full rules in plain words: [how it works](docs/how-it-works.md).

## Quick start

You need Python 3 with numpy, numba and pytest.

```
pip install -r requirements.txt
python -m pytest -q                                   # all tests (4 to 15 minutes, depending on the machine)
python tools/check_parts.py parts/hand-built.json --only 5 --out half-adder.txt   # check the half adder against the signal standard (a minute)
python tools/orb_run.py parts/text/or.orb --html --out my-or.run.json             # record a run of the OR; double-click my-or.html to watch it
python tools/run_grow.py OR --runs 3 --gens 100 --out my-search   # a small search that finds ORs (about 2 minutes)
```

Parts are plain text files in [`parts/text/`](parts/text/), for example
[`refusal-or.orb`](parts/text/refusal-or.orb). Humans and the search write the same format, and the
simulator only reads it. Every command: [commands and files](docs/commands.md).

## Documentation

| file | what's in it |
|---|---|
| [docs/how-it-works.md](docs/how-it-works.md) | every rule in plain words, the file format, the text format, run files, the viewer, the v1 pin |
| [docs/signal-standard.md](docs/signal-standard.md) | the signal standard, the part library and catalogue, every hand-built and composed part |
| [docs/goals-and-roadmap.md](docs/goals-and-roadmap.md) | what orb graph is for, the research goal, the roadmap, later ideas, decided designs not built yet |
| [docs/commands.md](docs/commands.md) | every command and what each file is |
| [docs/history.md](docs/history.md) | dated logs of the searches and rule changes since 2026-11-25 |
| [docs/README.md](docs/README.md) | which file holds each section (older files cite "README, section name") |

## Credits

Designed by Kayra; code written with Claude Code (Anthropic), under his design and review.

## How to cite

If you use orb graph, please cite it with the metadata in [`CITATION.cff`](CITATION.cff) (GitHub's
"Cite this repository" button reads it). The DOI is
[10.5281/zenodo.24758018](https://doi.org/10.5281/zenodo.24758018) (archived on Zenodo).

## License

Apache License 2.0: see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE).
