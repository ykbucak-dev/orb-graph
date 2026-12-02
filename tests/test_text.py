"""The text format (orbgraph/text.py, tools/orb_text.py; Kayra 2026-11-30).

- every part and search hit in the repo goes to text and back unchanged;
- every .orb file in parts/text agrees with its JSON, and no card is stale;
- the parser takes extras in any order and refuses mistakes loudly;
- the fingerprint ignores names, comments and line order, and sees any change to the graph;
- shuffling the node order of every library part changes nothing, tick for tick (no tiebreaks).
"""

import glob
import json
import os
import random
import sys

import numpy as np
import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from orbgraph import reference, sim  # noqa: E402
from orbgraph import text as T  # noqa: E402

import orb_text  # noqa: E402


@pytest.fixture(autouse=True)
def at_root(monkeypatch):
    monkeypatch.chdir(ROOT)


def every_hit():
    for f in sorted(glob.glob(os.path.join(ROOT, "parts", "*.json")) + glob.glob(os.path.join(ROOT, "results", "*", "hits.json"))):
        for i, h in enumerate(json.load(open(f)).get("hits", [])):
            yield f, i, h


def test_every_graph_in_the_repo_round_trips():
    n = 0
    for f, i, h in every_hit():
        g, _ = T.read(T.write(h))
        assert T.same_part(h, g), f"{f} hit {i}"
        n += 1
    assert n > 300


def test_every_orb_agrees_with_its_json():
    assert orb_text.check_all() == []
    assert len(glob.glob("parts/text/*.orb")) >= 12


MEMORY = """
part "memory cell"   # a comment
function memory
origin hand-built
rules pushback+fit+inlet
m 3

nodes S R Rd M G R2
inputs S R Rd

S  2-> M   rear drain
S  1-> G
R  2-> M   rear drain
R  1-> R2
Rd 3-> M   rear exit
M  3-> G
R2 1-> M
"""


def test_reads_the_hand_built_memory_cell():
    h, info = T.read(MEMORY)
    hb = json.load(open("parts/hand-built.json"))["hits"][0]
    assert T.graph(h) == T.graph(hb)
    assert h["inputs"] == hb["inputs"] and h["nodes"] == hb["nodes"] and info["generated"] is None


def test_extras_in_any_order_and_defaults():
    a, _ = T.read("nodes A B\ninputs A\nA 2-> B rear drain delay 3\nwell A 1 every 4\nB 1-> exit")
    b, _ = T.read("nodes A B\ninputs A\nA 2-> B delay 3 rear drain\nwell A 1 every 4\nB 1-> exit")
    assert a == b
    assert a["rears"][0][1] == -2 and a["delays"][0][1] == 3 and a["wells"][0] == [1, 4]
    c, _ = T.read("nodes A B\ninputs A\nA 2-> B\nB 1-> exit")
    assert "delays" not in c and c["rears"] == [[0, 0], [0, 0]] and c["wells"] == [[0, 0], [0, 0]]


def test_several_exits_and_targets():
    h, _ = T.read('nodes A\ninputs A\nexit 0 target copy\nexit 1 target "A AND NOT B"\nA 1-> exit 0\nA 2-> exit 1')
    assert h["weights"] == [[0, 1, 2]] and h["outputs"] == ["copy", "A AND NOT B"]


@pytest.mark.parametrize("bad, words", [
    ("nodes A\nA 1-> B", "unknown node"),
    ("nodes A B\nA 1-> B\nA 2-> B", "written twice"),
    ("nodes A\nA 1-> exit rear drain", "no rear"),
    ("nodes A\nwell A 1 every 0", "every"),
    ("nodes A\nwell A 1", "every"),
    ("nodes A B\nA 1-> B colour red", "unknown keyword"),
    ("nodes A B\nA 1-> B rear", "pairs"),
    ("nodes A A", "twice"),
    ("nodes exit", "bad node name"),
    ("nodes A\nexit 0 target x\nexit 1 target y\nA 1-> exit", "say which"),
    ("nodes A\nlabel blind-controlled agent", "doesn't match"),
    ("nodes A\nrules made-up", "unknown rule set"),
    ("nodes A\nfrobnicate 3", "don't know"),
    ("nodes A B\nA -1-> B", "before the arrow"),
])
def test_mistakes_are_refused(bad, words):
    with pytest.raises(T.FormatError, match=words):
        T.read(bad)


def test_fingerprint_ignores_names_comments_and_line_order():
    a, _ = T.read(MEMORY)
    renamed = MEMORY.replace("R2", "relay").replace("G", "ground")
    lines = MEMORY.strip().splitlines()
    shuffled = "\n".join(lines[:9] + list(reversed(lines[9:]))) + "\n# the end\n"
    for other in (renamed, shuffled):
        b, _ = T.read(other)
        assert T.fingerprint(a) == T.fingerprint(b)
    for change in (MEMORY.replace("M  3-> G", "M  2-> G"), MEMORY.replace("rear exit", "rear drain"),
                   MEMORY + "well G 1 every 2\n", MEMORY.replace("R2 1-> M", "R2 1-> M delay 0")):
        b, _ = T.read(change)
        assert T.fingerprint(a) != T.fingerprint(b)
    # no "delays" and every delay 1 are the same graph
    d = dict(a, delays=[[1] * 7 for _ in range(6)])
    assert T.fingerprint(a) == T.fingerprint(d)


def test_a_changed_graph_makes_its_card_stale(tmp_path):
    text = open("parts/text/and.orb").read()
    _, info = T.read(text)
    assert info["card"]["fingerprint"] == T.fingerprint(T.read(text)[0])
    edited, _ = T.read(text.replace("A 3-> M", "A 2-> M"))  # the library AND by refusal (2026-12-02)
    assert edited["weights"] != T.read(text)[0]["weights"]
    assert info["card"]["fingerprint"] != T.fingerprint(edited)


# ---- no tiebreaks: the node order changes nothing ----------------------------------------------

def library_parts():
    """Every canonical library part (each NOT family member), read from its .orb file."""
    out = []
    for path, _ in orb_text.generated_parts():
        out.append((os.path.basename(path), open(path).read()))
    return out


def shuffled(text, seed):
    """The same part with its rows in a random order, through the text format: the nodes line is
    written in that order and read back, so every array is permuted the same way."""
    h, info = T.read(text)
    order = list(range(h["N"]))
    random.Random(seed).shuffle(order)
    g, info2 = T.read(T.write(h, names=info["names"], order=order))
    return h, info["names"], g, info2["names"]


def schedule(h, seed, ticks):
    """Random inputs: each tick, each input gets m orbs with chance 1 in 6 (after a 64-tick boot)."""
    rng = random.Random(seed)
    m = int(h["pulse"])
    return [{k: m for k in h["inputs"] if t >= 64 and rng.random() < 1 / 6} for t in range(ticks)]


def run_sim(h, names, plan):
    W, R, wl, D = T.graph(h)
    b = sim.Batch(np.array(W)[None], h["rules"], R=np.array(R)[None], wells=np.array(wl)[None],
                  D=np.array(D)[None] if "delays" in h else None)
    at = {n: i for i, n in enumerate(names)}
    rows = []
    for feed in plan:
        x = np.zeros((1, h["N"]), np.int64)
        for k, v in feed.items():
            x[0, h["inputs"][k]] += v
        out = b.step(x)[0].tolist()
        rows.append((out, {n: int(b.stored[0, at[n]]) for n in names},
                     {n: int(b.refused_inlet[0, at[n]]) for n in names}))
    b.check_books()
    return rows


def run_reference(h, names, plan):
    W, R, wl, D = T.graph(h)
    N = h["N"]
    st = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**9}
    at = {n: i for i, n in enumerate(names)}
    rows = []
    for feed in plan:
        x = [0] * N
        for k, v in feed.items():
            x[h["inputs"][k]] += v
        out = reference.step(W, h["rules"], st, x, R=R, wells=wl, D=D if "delays" in h else None)
        rows.append((list(out), {n: st["stored"][at[n]] for n in names}))
    return rows


def test_the_library_has_a_part_with_delays():
    assert any("delays" in T.read(t)[0] for _, t in library_parts())


@pytest.mark.parametrize("name, text", library_parts())
def test_shuffled_node_order_runs_identical(name, text):
    moved = 0
    for seed in range(3):
        h, names, g, gnames = shuffled(text, seed)
        assert sorted(names) == sorted(gnames) and h["inputs"].keys() == g["inputs"].keys()
        moved += names != gnames
        plan = schedule(h, 100 + seed, 400)
        assert run_sim(h, names, plan) == run_sim(g, gnames, plan), f"{name}: numpy tick, order {seed}"
        assert run_reference(h, names, plan) == run_reference(g, gnames, plan), f"{name}: plain tick, order {seed}"
    assert moved, f"{name}: no shuffle moved a node"
