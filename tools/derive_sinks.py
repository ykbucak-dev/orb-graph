"""Library parts with waste sinks instead of ground nodes (Kayra, 2026-12-01; orbgraph/sinks.py).

    python tools/derive_sinks.py            # writes parts/waste-sinks.json

A ground node (threshold 0) takes every packet and keeps it forever, so every operation of the
gain-2 buffer left 9 orbs in its ground and the AND 3 to 9 in its own. Here each ground node is made
a **waste sink** (`standard.with_waste_sinks`): it gets a self-loop of weight 1, so its room is 1
and every dump packet (2 orbs or more) is refused; every edge into it gets a drain rear, so the
refused orbs go straight back to the reservoir; and the AND's bounce that used to land in its ground
goes to a drain directly. No rule changes, and with a drain rear a sender never learns whether its
packet was taken, so the part behaves exactly as before (tests/test_sinks.py checks it tick for
tick); the checkers watch every sink on every tick.

Made here (the originals stay where they are, in the catalogue):
- the AND (grow-standard-small #15, output port, scaled x3): its node n2 becomes a waste sink;
- the gain-2 buffer, 3 + 3 (parts/fanout.json): its node 3 becomes a waste sink;
- A AND NOT B hit 2 and the gain-2 part (#4) from parts/derived.json, for the no-ground check
  (Kayra, 2026-12-02): their ground nodes become waste sinks.
The composed OR is rebuilt from these two by `python tools/compose.py` (parts/composed.json).
Check them with tools/check_parts.py parts/waste-sinks.json --clock 12.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import standard as S  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402

STEP = "ground made a waste sink (self-loop 1, drain rears)"
AND_SOURCE = ("results/grow-standard-small/hits.json", 15)
BUF_SOURCE = ("parts/fanout.json", "gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3")
# the no-ground check (Kayra, 2026-12-02): the last two search parts with ground nodes
DERIVED = [("parts/derived.json", "A AND NOT B grow-wells-small/on #2, output port, scaled x3"),
           ("parts/derived.json", "A AND NOT B grow-wells-small/on #4, scaled x3")]


def library_and():
    """The library AND as tools/compose.py reads it: hit 15's library candidate, completed."""
    f, n = AND_SOURCE
    hit = F.load(f)["hits"][n]
    assert hit["target"] == "AND" and hit["standard"]["ready_to_chain"]
    return dict(hit["standard"]["library_part"], target="AND", inputs=hit["inputs"], rules=hit["rules"],
                rule_set=hit["rule_set"])


def sink_and():
    a = library_and()
    d = S.with_waste_sinks(a)
    f, n = AND_SOURCE
    d.update(origin="derived", steps=list(a.get("steps", [])) + [STEP], name=a["name"] + ", waste sink",
             derived_from={"file": f, "hit": n, "name": a["name"], "origin": "derived (found by search)"})
    return d


def sink_buffer(f=None, name=None, origin="derived (found by search, scaled x3)"):
    if f is None:
        f, name = BUF_SOURCE
    hits = F.load(f)["hits"]
    n = [h["name"] for h in hits].index(name)
    b = hits[n]
    d = S.with_waste_sinks(b)
    d.update(origin="derived", steps=list(b.get("steps", [])) + [STEP], name=name + ", waste sink",
             derived_from={"file": f, "hit": n, "name": name, "origin": origin})
    return d


def main():
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    out = [sink_and(), sink_buffer()] + [sink_buffer(f, name) for f, name in DERIVED]
    for d in out:
        sinks = S.waste_sinks_of(d)
        assert sinks, f"{d['name']}: no waste sink found"
        print(f"{d['name']}: {d['N']} nodes, waste sinks at nodes {sinks}")
    path = os.path.join("parts", "waste-sinks.json")
    with open(path, "w") as fh:
        json.dump({"meta": {"format": F.FORMAT, "about": "Library parts with their ground nodes made waste sinks (Kayra, 2026-12-01): "
                                     "spent orbs drain back to the reservoir instead of piling up. Made by "
                                     "tools/derive_sinks.py; the originals stay in the catalogue.",
                            "library_m": S.LIBRARY_M}, "hits": out}, fh, indent=1)
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
