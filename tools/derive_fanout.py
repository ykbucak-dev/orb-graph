"""Make the fan-out parts from the gain-2 A AND NOT B (PR #10 hit 4, scaled to m = 3), Kayra's
choices of 2026-11-30 (docs/signal-standard.md, "Fan-out: the splitter and the gain-2 buffer").

    python tools/derive_fanout.py           # writes parts/fanout.json

- **splitter**: hit 4's answer is one edge of weight 6 from node 2 to the exit. It is cut into two
  edges of 3, one to exit 0 and one to exit 1 (option A: no splitter node). Node 2 fires once per
  answer and an edge always carries exactly its weight, so each exit gets 3 in the same tick. Both
  exits have hit 4's target, A AND NOT B.
- **gain-2 buffer**: hit 4 with input B never wired (node 1 stays: only B's input is gone, nodes 0
  and 2 still feed node 1 and it fires), checked as
  a "copy" target: A in, an answer out; silent on an empty period and in every wait. Two versions:
  one exit putting out 6 (gain 2), and the same cut into 3 + 3 on two exits.

Nothing else changes: the graph, the rears and the wells are hit 4's. Check them with
tools/check_parts.py parts/fanout.json --clock 12.

- **buffer without B's node** (Kayra, 2026-11-30, measured, failed): node 1 (B's node) removed, with
  its row and column, rears and wells renumbered, checked as copy (6 out and 3 + 3). Written to
  results/fanout/drop-b-parts.json, not to parts/: node 1 is not idle. It has no well, but nodes 0
  and 2 send to it and it fires as often as node 0 (354 times in the copy scripts on clock 12), so
  dropping it also changes node 0's and node 2's thresholds. Check with
  tools/check_parts.py results/fanout/drop-b-parts.json --clock 12 --out results/fanout/drop-b.txt.
"""

import copy
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import standard as S  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402

SOURCE = ("parts/derived.json", "A AND NOT B grow-wells-small/on #4, scaled x3")


def cut_output(h, sizes):
    """The part with its exit edges cut into several exits: every edge into exit 0 of weight
    sum(sizes) becomes one edge per exit, of weights `sizes` (exit 0, 1, ...)."""
    d = copy.deepcopy(h)
    N = len(h["weights"])
    assert S.exits_of(h) == 1
    W = []
    for row in h["weights"]:
        w = row[N]
        assert w in (0, sum(sizes)), f"exit edge of {w}, can't cut into {sizes}"
        W.append(row[:N] + ([s for s in sizes] if w else [0] * len(sizes)))
    d["weights"] = W
    return d


def drop_node(h, k):
    """The part without node k: its row and its column go, the edges into it vanish (so its senders'
    thresholds drop), rears and wells are renumbered. A rear on node k is refused."""
    d = copy.deepcopy(h)
    N = len(h["weights"])
    keep = [i for i in range(N) if i != k]

    def rear(r):
        assert r != k + 1, f"a rear points at node {k}"
        return r if r <= 0 else keep.index(r - 1) + 1
    d["weights"] = [[h["weights"][i][j] for j in keep] + h["weights"][i][N:] for i in keep]
    if "rears" in h:
        d["rears"] = [[rear(h["rears"][i][j]) for j in keep] for i in keep]
    if "wells" in h:
        d["wells"] = [h["wells"][i] for i in keep]
    d["N"] = N - 1
    return d


def main():
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    f, name = SOURCE
    hits = F.load(f)["hits"]
    n = [h["name"] for h in hits].index(name)
    h = hits[n]
    base = {"origin": "derived", "derived_from": {"file": f, "hit": n, "name": name,
                                                   "origin": "derived (found by search, scaled x3)"}}
    m = int(h["pulse"])
    out = []

    sp = cut_output(h, [m, m])
    sp.update(base, gain=1, outputs=[h["target"], h["target"]], steps=h["steps"] + ["output cut into 3 + 3 (two exits)"],
              name="splitter: A AND NOT B #4, output cut into 3 + 3")
    out.append(sp)

    buf = copy.deepcopy(h)
    buf.update(base, target="copy", inputs={"A": 0}, gain=2, steps=h["steps"] + ["B never wired (checked as copy)"],
               name="gain-2 buffer: A AND NOT B #4 with B never wired, 6 out")
    out.append(buf)

    b2 = cut_output(buf, [m, m])
    b2.update(gain=1, outputs=["copy", "copy"], steps=buf["steps"] + ["output cut into 3 + 3 (two exits)"],
              name="gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3")
    out.append(b2)

    m3 = drop_node(buf, 1)
    m3.update(steps=buf["steps"] + ["node 1 (B's node) removed"],
              name="buffer without B's node: hit 4 minus node 1, 6 out")
    m33 = cut_output(m3, [m, m])
    m33.update(gain=1, outputs=["copy", "copy"], steps=m3["steps"] + ["output cut into 3 + 3 (two exits)"],
               name="buffer without B's node: hit 4 minus node 1, 3 + 3")
    dpath = os.path.join("results", "fanout", "drop-b-parts.json")
    with open(dpath, "w") as fh:
        json.dump({"meta": {"format": F.FORMAT, "about": "The gain-2 buffer with node 1 (B's node) removed, checked as copy (Kayra, "
                                     "2026-11-30). It fails: node 1 is fed by nodes 0 and 2 and fires. Not library "
                                     "parts. Made by tools/derive_fanout.py.", "library_m": S.LIBRARY_M},
                   "hits": [m3, m33]}, fh, indent=1)
    print(f"wrote {dpath}")

    path = os.path.join("parts", "fanout.json")
    with open(path, "w") as fh:
        json.dump({"meta": {"format": F.FORMAT, "about": "Fan-out parts from the gain-2 A AND NOT B (hit 4, scaled x3): the splitter "
                                     "(output cut into 3 + 3 on two exits) and the gain-2 buffer (B never wired, "
                                     "checked as copy). Made by tools/derive_fanout.py.", "library_m": S.LIBRARY_M},
                   "hits": out}, fh, indent=1)
    for d in out:
        print(f"{d['name']}: {d['N']} nodes, {S.exits_of(d)} exit(s), m {d['pulse']}, gain {d['gain']}")
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
