"""The library and the catalogue (Kayra, 2026-11-30).

    python tools/library.py        # writes results/part-check/library.txt and library.json

The **catalogue** keeps every part that passes, with its card: results/part-check/catalogue-cards.json
(made by `check_parts.py parts/derived.json --out results/part-check/catalogue.txt`) and the NOT family
(results/part-check/not-family-cards.json). The **library** has one canonical part per function,
picked by Kayra in parts/library.json. For each function this prints the canonical part's card and,
under it, the alternates: the other catalogue parts with the same function that meet the six checks.

The whole-library clock set comes from the canonical parts only. A family (the NOT, its well
matched to P = 3k) works on a clock P when one of its members is made for P and meets the checks
there. This reads cards; it runs nothing.

The no-ground check (Kayra, 2026-12-02): a card made before it (its protocol has no "grounds_in_twin")
counts as an alternate only if its part has no ground node anything reaches; otherwise it is listed under
"kept, misses the no-ground check", like the cards that were checked with it on and miss it.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

from check_parts import _ranges, card_line  # noqa: E402
from orbgraph import standard as S  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402

CARDS = ["results/part-check/catalogue-cards.json", "results/part-check/not-family-cards.json",
         "results/grow-standard-small/cards.json",  # the search hook's cards (the AND, Kayra's pick 2026-11-30)
         "results/fanout/fanout-cards.json", "results/composed/or-cards.json",  # copy / splitter, composed OR
         "results/part-check/waste-sinks-cards.json",  # parts with waste sinks (Kayra, 2026-12-01)
         "results/part-check/refill-buffer-cards.json", "results/composed/or-refill-cards.json",  # refill buffer, its OR
         "results/part-check/refusal-and-cards.json", "results/composed/aanb-cards.json",
         "results/part-check/refusal-or-cards.json",  # cheaper AND, composed A AND NOT B
         "results/part-check/sink-memory-cards.json",  # the memory cell without a ground (Kayra, 2026-12-02)
         "results/part-check/sum-carry-cards.json"]  # the half adder by refusal (Kayra, 2026-12-02)
PERIODS = list(range(1, 25))  # the clocks the cards were checked on


def function_of(c):
    """A card's function in the library: gain 2, copy / splitter (A in, several m-packets out), else its target."""
    if c.get("exits", 1) > 1:
        outs = c.get("outputs") or []
        if outs == ["XOR", "AND"]:
            return "half adder"
        return "copy / splitter" if all(o == "copy" for o in outs) else " + ".join(outs)
    return "gain 2" if c["kind"] == "gain 2" else c["target"]


def part_of(c):
    """The graph a card was measured on: the hit in its source file, or the search hook's library
    candidate or NOT recipe saved with that hit (found by name)."""
    h = F.load(c["source"]["file"])["hits"][c["source"]["hit"]]
    for k in ("library_part", "not_recipe_part"):
        d = (h.get("standard") or {}).get(k)
        if d and d.get("name") == c["name"]:
            return d
    return h


def misses_no_ground(c):
    """The card misses the no-ground check: checked with it on and failed it, or made before it on a part
    with a ground node something reaches (not checked again)."""
    if c["protocol"].get("grounds_in_twin"):
        return any("no-ground check" in n for n in c.get("notes", []))
    return c["meets"] and bool(S.ground_nodes(part_of(c)))


def clocks_of(pick, cards):
    """The clocks a canonical pick works on: its card's, or for a family, every P one of its members
    is made for and meets the checks at."""
    if "family" in pick:
        members = [c for c in cards if c["name"].startswith(pick["family"] + ", well matched to P = ")]
        return sorted(c["clock"] for c in members if c["library_part"] and c["clock"] in c["clocks_that_work"]), members
    c = next(c for c in cards if c["name"] == pick["name"])
    return list(c["clocks_that_work"]) if c["library_part"] else [], [c]


def build(card_files=CARDS):
    """The library report from the cards in `card_files`: (text, data). Runs nothing, writes nothing."""
    lib = F.load("parts/library.json")
    picks, version = lib["parts"], lib["meta"].get("version", "unversioned")
    cards = [c for f in card_files for c in json.load(open(f))]
    lines = [f"Library {version} (its own version, apart from the v1 rules and file format; Kayra 2026-12-02)",
             "The library: one canonical part per function (parts/library.json, Kayra 2026-11-30). Under each,"
             " the alternates kept in the catalogue (other parts with that function that meet the six checks).", ""]
    out, sets = [], []
    for p in picks:
        clocks, mine = clocks_of(p, cards)
        names = {c["name"] for c in mine}
        same = [c for c in cards if function_of(c) == p["function"] and c["m"] == 3 and c["name"] not in names]
        alts = [c for c in same if c["meets"] and not misses_no_ground(c)]
        kept = [c for c in same if misses_no_ground(c)]
        if "family" in p:  # the family's own first member is the same graph as the plain library NOT
            alts = [c for c in alts if c["name"] != p["family"]] + [c for c in cards if c["name"] == p["family"]]
        sets.append(set(clocks))
        lines.append(f"== {p['function']}: {p.get('name') or p['family'] + ' (family: well matched to P = 3k)'}")
        lines.append(f"   why: {p['why']}; clocks that work: {_ranges(clocks) if clocks else 'none'}")
        for c in mine:
            lines.append("   canonical: " + card_line(c))
        for c in alts:
            lines.append("   alternate: " + card_line(c))
        for c in kept:
            lines.append(("   kept, misses the no-ground check: " if c["protocol"].get("grounds_in_twin") else
                          "   kept, has ground nodes (its card is from before the no-ground check): ") + c["name"])
        lines.append("")
        out.append({"function": p["function"], "pick": p, "clocks": clocks, "canonical": [c["name"] for c in mine],
                    "alternates": [c["name"] for c in alts], "kept_with_grounds": [c["name"] for c in kept]})
    common = sorted(set.intersection(*sets)) if sets else []
    threes = {P: P in common for P in range(12, 25, 3)}
    lines.append("clocks (1-24) that work for every canonical part: " + (_ranges(common) if common else "none"))
    lines.append("P = 3k from 12 to 24: " + ", ".join(f"{P} {'yes' if ok else 'no'}" for P, ok in threes.items()))
    text = "\n".join(lines)
    return text, {"library_version": version, "cards_from": list(card_files), "functions": out, "common_clocks": common,
                  "three_k": {str(k): v for k, v in threes.items()}}


def main():
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    text, data = build()
    print(text)
    with open("results/part-check/library.txt", "w") as fh:
        fh.write(text + "\n")
    with open("results/part-check/library.json", "w") as fh:
        json.dump(data, fh, indent=1)


if __name__ == "__main__":
    main()
