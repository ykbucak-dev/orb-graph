"""Orbs spent per operation, for the whole library and the composed OR (Kayra, 2026-12-01).

    python tools/part_cost.py                     # writes results/part-check/cost.txt and cost.json
    python tools/part_cost.py parts/fanout.json   # any part files instead (every part in them)

For each part and each event kind: the orbs taken from the reservoir (inputs and well pumps the graph
accepted) minus the orbs given out of answer exits, beyond what the same stretch costs with no event,
measured on the clock after the boot (`standard.orbs_spent`). Also the idle cost per clock period.
Where the spent orbs went is shown too: ground nodes, drains (the waste sinks' way), or still inside elsewhere.
Information only, like cycle time: it decides nothing.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import experiments as X  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402
from orbgraph import standard as S  # noqa: E402

OUT = "results/part-check/cost.txt"
EXTRA = [  # (label, name): parts measured beside the library, not canonical
    ("OR (older, not canonical)", "composed OR: XOR + AND into one port (buffers on A and B, XOR padded by one relay)"),
    # the library parts as they were before their grounds became waste sinks (Kayra, 2026-12-01)
    ("AND (with a ground, before the waste sink)", "AND grow-standard-small #15, output port, scaled x3"),
    ("copy / splitter (with a ground, before the waste sink)", "gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3"),
    ("OR (with grounds, before the waste sinks)",
     "composed OR with delays: XOR wire delay 1, wire out of AND's port delay 0, no relay"),
    # the waste-sink buffer and OR, library parts until the refill buffer (Kayra, 2026-12-01)
    ("copy / splitter (waste sink, before the refill buffer)",
     "gain-2 buffer: A AND NOT B #4 with B never wired, 3 + 3, waste sink"),
    ("OR (waste sinks, before the refill buffer)",
     "composed OR with delays: XOR wire delay 1, wire out of AND's port delay 0, no relay, waste sinks"),
    # library parts until Kayra swapped in the cheaper ones (2026-12-02)
    ("A AND NOT B (hit 2, before the stopgap)", "A AND NOT B grow-wells-small/on #2, output port, scaled x3"),
    ("AND (waste sink, before the AND by refusal)", "AND grow-standard-small #15, output port, scaled x3, waste sink"),
    ("OR (refill buffers, before the OR by refusal)",
     "composed OR with delays: XOR wire delay 1, wire out of AND's port delay 0, refill buffers"),
    # library parts with a ground until the no-ground check (Kayra, 2026-12-02)
    ("memory (with a ground, before the no-ground check)", "memory cell, output port"),
    ("gain 2 (with a ground, before the no-ground check)", "A AND NOT B grow-wells-small/on #4, scaled x3"),
    # the first composition with a two-exit part (Kayra, 2026-12-02): not a library part
    ("full adder (composed, not canonical)", "full adder: two half adders by refusal and the OR by refusal"),
]


def _hits(path):
    return F.load(path)["hits"]


def find_named(name):
    """A part by its name, in the part files the library is made from."""
    for f in ("parts/derived.json", "parts/hand-built.json", "parts/fanout.json", "parts/composed.json",
              "parts/not-family.json", "parts/waste-sinks.json"):
        for i, h in enumerate(_hits(f)):
            if h.get("name") == name:
                return f, i, h
    if name.startswith("AND grow-standard-small #15"):  # the library AND lives in the search hook's record
        f = "results/grow-standard-small/hits.json"
        hit = _hits(f)[15]
        h = dict(hit["standard"]["library_part"], target="AND", inputs=hit["inputs"], rules=hit["rules"],
                 rule_set=hit["rule_set"], name=name)
        return f, 15, h
    raise KeyError(name)


def library_parts():
    """(function, file, index, part) for every canonical library part (each NOT family member on its
    own clock) and the older composed OR."""
    out = []
    for p in json.load(open("parts/library.json"))["parts"]:
        if "family" in p:
            for i, h in enumerate(_hits("parts/not-family.json")):
                if h["name"].startswith(p["family"]):
                    out.append((p["function"], "parts/not-family.json", i, h))
        else:
            out.append((p["function"], *find_named(p["name"])))
    for label, name in EXTRA:
        out.append((label, *find_named(name)))
    return out


def worst(sp):
    vals = [v["spent"] for v in sp["per_event"].values()]
    return max(v if not isinstance(v, list) else v[1] for v in vals) if vals else 0


def fmt(v):
    return f"{v[0]}-{v[1]}" if isinstance(v, list) else str(v)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv:
        rows = [(h.get("target"), f, i, h) for f in argv for i, h in enumerate(_hits(f))]
        out = None
    else:
        rows = library_parts()
        out = OUT
    lines = ["Orbs spent per operation (Kayra, 2026-12-01; information only, it decides nothing).",
             S.SPENT_HOW, "",
             "Per event kind: spent = taken - answer. taken = inputs + wells (accepted). Where the spent orbs went: "
             "grounds (ground nodes, threshold 0), drained (refused packets sent to a drain), "
             "elsewhere (still inside: not back at rest, or a memory now holding a 1).", ""]
    data = []
    for fn, f, i, h in rows:
        sp = S.orbs_spent(h)
        name = h.get("name") or f"{h['target']} {f} #{i}"
        lines.append(f"{name}  [{fn}; {h['N']} nodes; clock {sp['clock']}; {f} #{i}]")
        for k, v in sp["per_event"].items():
            lines.append(f"  {k:8s} spent {fmt(v['spent']):>5s}  (inputs {fmt(v['inputs'])} + wells {fmt(v['wells'])} "
                         f"- answer {fmt(v['answer'])}; went to grounds {fmt(v['grounds'])}, "
                         f"drained {fmt(v['drained'])}, elsewhere {fmt(v['elsewhere'])})")
        lines.append(f"  idle     {sp['idle_per_period']:g} per clock period")
        lines.append("")
        data.append({"function": fn, "name": name, "file": f, "hit": i, "nodes": h["N"], "rule_set": h.get("rule_set"),
                     "rules": h["rules"], "orbs_spent": sp, "worst": worst(sp)})
    lines.append("Worst event per part, most expensive first:")
    for d in sorted(data, key=lambda d: -d["worst"]):
        lines.append(f"  {d['worst']:3d}  {d['name']}")
    text = "\n".join(lines)
    print(text)
    if out:
        with open(out, "w") as fh:
            fh.write(text + "\n")
        protocol = {"boot": X.PROTOCOL["boot"], "orbs_spent": S.SPENT_HOW, "starts": S.SPENT_STARTS,
                    "ticks": S.SPENT_TICKS, "idle_periods": S.SPENT_IDLE}
        with open(os.path.splitext(out)[0] + ".json", "w") as fh:
            json.dump({"protocol": protocol, "parts": data}, fh, indent=1)


if __name__ == "__main__":
    main()
