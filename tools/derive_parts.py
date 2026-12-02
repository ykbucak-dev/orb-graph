"""Make the library candidates at m = 3 from the parts found so far (Kayra, 2026-11-30: m = 3 for the
whole library; scaled versions are new part files, the originals stay).

    python tools/derive_parts.py            # writes parts/derived.json

Each derived part records where it came from and every step applied to it:
- "output port": the part answered with a bounce (an edge whose rear is the exit), which can't drain
  in a chain (rule 6 of the standard), so the bounce goes to a new output node that passes it on
  through a plain exit edge (orbgraph/standard.py, with_output_port);
- "scaled xs": every weight, well pump and the pulse multiplied by s (exact under fit with no leak);
- "well retuned": a hand change to a well's period (said which), so a clock part fits the system clock;
- "node 0 and port sized to m = 3 (hand)": the library NOT (Kayra, 2026-11-30). The quiet NOT answers
  with 1-orb bounces from its well, and the output port adds them up into one pulse, so the port's
  room sets the pulse size and no scaling is needed: node 0's room and the port's room and exit give go
  from 2 to 3, the well stays 1 orb every 4 ticks, pulse 3. Its origin says a hand step was involved;
- "well matched to P = 3k": the NOT family (Kayra, 2026-11-30). The library NOT answers once every
  3 x (well period) ticks, so a well of 1 orb every k ticks fits a clock of P = 3k, and only that
  one. These variants go in parts/not-family.json, each with its own "clock", for k = 4 to 8
  (P = 12 to 24); k = 4 is the library NOT itself. Nothing picks the well automatically.

The sources are the parts that met the standard's checks (or all but the drain outputs) in
results/part-check/ (PR #14), plus A AND NOT B hit 0 (its delay is fixed once events come on the
clock), the gain candidate and the NOT. Check the result with
tools/check_parts.py parts/derived.json.

One design, one entry (Kayra, 2026-11-30): sources that derive to the same graph (same target, rules,
inputs, pulse, gain, weights, rears and wells, a well of 0 counting as no well) are listed once, under
the first source's name, with every origin in "found_as" (XOR xor-on #6, found with wells on, and
xor-off #5, found with wells off).
"""

import copy
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import standard as S  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402

SOURCES = [  # (file, hit, extra fields for the derived part)
    ("parts/hand-built.json", 0, {}),
    ("results/grow-wells-small/on/hits.json", 0, {}),
    ("results/grow-wells-small/on/hits.json", 1, {}),
    ("results/grow-wells-small/on/hits.json", 2, {}),
    ("results/grow-wells-small/on/hits.json", 4, {"gain": 2}),
    ("results/grow-wells-boot/xor-on/hits.json", 1, {}),
    ("results/grow-wells-boot/xor-on/hits.json", 3, {}),
    ("results/grow-wells-boot/xor-on/hits.json", 4, {}),
    ("results/grow-wells-boot/xor-on/hits.json", 6, {}),
    ("results/grow-wells-boot/xor-off/hits.json", 5, {}),
    ("results/grow-not-quiet/hits.json", 4, {}),
]


def source_name(f, n, h):
    if h.get("name"):
        return h["name"]
    return f"{h['target']} {os.path.relpath(os.path.dirname(f), 'results')} #{n}"


def derive(f, n, h, extra):
    steps = []
    d = copy.deepcopy(h)
    d.update(extra)
    if S.bounce_outputs(d):
        d = S.with_output_port(d)
        steps.append("output port")
    m = int(d["pulse"])
    if m != S.LIBRARY_M and S.LIBRARY_M % m == 0:
        s = S.LIBRARY_M // m
        d = S.scaled(d, s)
        steps.append(f"scaled x{s}")
    d["origin"] = "derived"
    d["derived_from"] = {"file": f, "hit": n, "name": source_name(f, n, h), "origin": h.get("origin", "found by search")}
    d["steps"] = steps
    d["name"] = f"{source_name(f, n, h)}, " + ", ".join(steps) if steps else source_name(f, n, h)
    return d


def library_not(d):
    """The library NOT at m = 3, sized by hand from the NOT with its output port (Kayra, 2026-11-30).
    Its well sends 1 orb every 4 ticks, and those single orbs bounce into the port one at a time; the
    port fires when it holds m. So the port's room sets the pulse: node 0's room and the port's room
    (its give to the exit) go from 2 to 3, and the well is left alone. It answers once every 12 ticks,
    so it works on a clock of 12 only."""
    t = copy.deepcopy(d)
    W = t["weights"]
    port = t["N"] - 1
    assert W[0][0] == 2 and W[port][-1] == 2 and t["wells"][1] == [1, 4]
    W[0][0] = S.LIBRARY_M  # node 0's room: takes a 3-orb input
    W[port][-1] = S.LIBRARY_M  # the port's room and its give to the exit
    t["pulse"] = S.LIBRARY_M
    t["origin"] = "derived, with a hand step"
    t["steps"] = d["steps"] + [f"node 0 and port sized to m = {S.LIBRARY_M} (hand)"]
    t["name"] = d["name"] + f", node 0 and port sized to m = {S.LIBRARY_M} (hand)"
    return t


FAMILY_K = range(4, 9)  # the NOT family: well 1/k on a clock of 3k, P = 12 to 24


def not_matched(lib_not, k):
    """The library NOT with its well matched to a clock of P = 3k: 1 orb every k ticks, so the port
    (room 3) fills once every 3k ticks. Kayra, 2026-11-30: the library NOT is a family."""
    t = copy.deepcopy(lib_not)
    t["wells"][1] = [1, k]
    t["clock"] = 3 * k
    t["steps"] = lib_not["steps"] + [f"well matched to P = {3 * k} (node 1: 1 orb every {k} ticks)"]
    t["name"] = lib_not["name"] + f", well matched to P = {3 * k}"
    return t


def design_key(d):
    """What makes two derived parts the same design: a well that pumps 0 counts as no well."""
    wells = d.get("wells")
    if wells is not None and not any(w[0] and w[1] for w in wells):
        wells = None
    return json.dumps([d["target"], d.get("rule_set"), d["rules"], d["inputs"], d["pulse"], d.get("gain", 1),
                       d["weights"], d.get("rears"), wells], sort_keys=True)


def origin_note(f):
    """Which search setting a source came from, in plain words (wells on or off), for found_as."""
    run = os.path.basename(os.path.dirname(f))
    return " (wells off)" if run.endswith("-off") else " (wells on)" if run.endswith("-on") else ""


def merge_designs(out, sources):
    """One entry per design: a later source with the same graph as an earlier one is dropped, and its
    origin added to the earlier one's "found_as" (which lists every origin, the kept one first)."""
    kept, index = [], {}
    for d, (f, n) in zip(out, sources):
        k = design_key(d)
        name = d["derived_from"]["name"] + origin_note(f)
        if k in index:
            first = index[k]
            first.setdefault("found_as", [first["derived_from"]["name"] + origin_note(first["derived_from"]["file"])])
            first["found_as"].append(name)
            first.setdefault("also_derived_from", []).append(d["derived_from"])
            continue
        index[k] = d
        kept.append(d)
    return kept


def main():
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))  # paths are from the repo folder
    out, srcs = [], []
    for f, n, extra in SOURCES:
        h = F.load(f)["hits"][n]
        d = derive(f, n, h, extra)
        out.append(d)
        srcs.append((f, n))
        if h["target"] == "NOT":
            # its clock is a well of 1 orb every 4 ticks and the port passes on 2 bounces at a time, so
            # it answers once every 8 ticks: it fits a clock of P = 8 only. With the well every 6 ticks
            # it answers once every 12 and fits P = 12. Its pulse stays 2: m = 3 can't be reached by
            # scaling (3 / 2 isn't whole), so neither is a library part. Both stay as history; the
            # library NOT is library_not() below: rooms sized to 3 by hand, the well left alone.
            t = copy.deepcopy(d)
            w = len(h["weights"]) - 1  # the clock node: the part's last node before the port
            assert t["wells"][w] == [1, 4]
            t["wells"][w] = [1, 6]
            t["steps"] = d["steps"] + [f"well retuned (node {w}: 1 orb every 6 ticks, was every 4)"]
            t["name"] = d["name"] + ", well retuned for P = 12"
            out.append(t)
            srcs.append((f, n))
            lib_not = library_not(d)
            out.append(lib_not)
            srcs.append((f, n))
            family = [not_matched(lib_not, k) for k in FAMILY_K]
    out = merge_designs(out, srcs)
    path = os.path.join("parts", "derived.json")
    with open(path, "w") as fh:
        json.dump({"meta": {"format": F.FORMAT, "about": "Library candidates derived from found parts: output ports, scaling to m = 3, "
                                     "retuned wells. Made by tools/derive_parts.py; the originals are unchanged.",
                            "library_m": S.LIBRARY_M}, "hits": out}, fh, indent=1)
    fpath = os.path.join("parts", "not-family.json")
    with open(fpath, "w") as fh:
        json.dump({"meta": {"format": F.FORMAT, "about": "The NOT family: the library NOT with its well matched to the clock (1 orb every k "
                                     "ticks on P = 3k), each part checked on its own clock. Made by tools/derive_parts.py.",
                            "library_m": S.LIBRARY_M}, "hits": family}, fh, indent=1)
    for d in family:
        print(f"{d['name']}: clock {d['clock']}")
    print(f"wrote {fpath}")
    for d in out:
        print(f"{d['name']}: {d['N']} nodes, m {d['pulse']}" + (f", gain {d['gain']}" if d.get("gain") else ""))
    print(f"wrote {path}")


if __name__ == "__main__":
    main()
