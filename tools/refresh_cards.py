"""Refresh the cards the library reads (Kayra, 2026-12-02, for v1): every card file in
tools/library.py's CARDS is measured again under today's checkers, with the settings it was made with.

    python tools/refresh_cards.py          # about 10 minutes on 4 cores
    python tools/refresh_cards.py --dry    # only print what would be re-run

- a check_parts card file (<base>-cards.json) is re-made by `check_parts.py <its source> --only <its hits>
  --clock <its clock> --fresh <its fresh count> --out <base>.txt`, which rewrites <base>.txt, .json,
  -cards.json and -cards.txt;
- the search hook's cards (results/grow-standard-small/cards.json) are re-made by
  `check_parts.hits_against_standard` on that run's hits, with the run's settings; only cards.json and
  cards.txt are rewritten (the "standard" records inside hits.json stay as the run saved them: history).

Every other card file in the repo is history: made by the checkers of its day, never refreshed (docs/signal-standard.md
"Card files: what the library reads, what is history"). Prints, per file, which cards changed.
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import check_parts as CP  # noqa: E402
import library  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402

SEARCH_HOOK = "results/grow-standard-small/cards.json"
# what a refresh is allowed to leave out of the comparison: numbers that only say how it was made
SKIP = {"protocol", "checked", "made"}


def settings_of(cards):
    """(source file, hit numbers, clock, fresh, wait_max, seed) shared by every card in one file."""
    src = {c["source"]["file"] for c in cards}
    assert len(src) == 1, src
    p = {(c["protocol"]["clock"], c["protocol"]["scripts"]) for c in cards}
    assert len(p) == 1, p
    clock, scripts = p.pop()
    m = re.search(r"\+ (\d+) fresh \(waits up to (\d+), seed (\d+)\)", scripts)
    return src.pop(), sorted({c["source"]["hit"] for c in cards}), clock, int(m[1]), int(m[2]), int(m[3])


def changes(old, new):
    """Lines saying which cards differ (by name), and in which fields."""
    o = {c["name"]: c for c in old}
    n = {c["name"]: c for c in new}
    out = []
    for name in sorted(set(o) | set(n)):
        if name not in o or name not in n:
            out.append(f"  {'new' if name in n else 'gone'}: {name}")
            continue
        diff = sorted(k for k in set(o[name]) | set(n[name]) if k not in SKIP and o[name].get(k) != n[name].get(k))
        if diff:
            out.append(f"  changed: {name}: " + ", ".join(
                f"{k} {o[name].get(k)!r} -> {n[name].get(k)!r}" if k in ("meets", "library_part") else k for k in diff))
    return out


def refresh_search_hook(path, workers):
    old = json.load(open(path))
    src, _, clock, fresh, wait_max, seed = settings_of(old)
    hits = F.load(src)["hits"]
    records, _ = CP.hits_against_standard(hits, src, fresh=fresh, wait_max=wait_max, seed=seed, P=clock,
                                          workers=workers)
    cards = [c for rec in records for c in (rec.get("as_found"), rec.get("library"), rec.get("not_recipe")) if c]
    with open(path, "w") as fh:
        json.dump(cards, fh, indent=1)
    with open(path.replace(".json", ".txt"), "w") as fh:
        fh.write("\n".join(CP.card_line(c) for c in cards) + "\n")
    return old, cards


def main(argv=None):
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    a = ap.parse_args(argv)
    report = []
    for path in library.CARDS:
        old = json.load(open(path))
        src, hits, clock, fresh, wait_max, seed = settings_of(old)
        if path == SEARCH_HOOK:
            print(f"{path}: hits_against_standard on {src}, clock {clock}, {fresh} fresh", flush=True)
            if not a.dry:
                old, new = refresh_search_hook(path, a.workers)
                report += [path] + (changes(old, new) or ["  no card changed"])
            continue
        assert path.endswith("-cards.json"), path
        args = [src, "--only", ",".join(map(str, hits)), "--clock", str(clock), "--fresh", str(fresh),
                "--wait-max", str(wait_max), "--seed", str(seed), "--workers", str(a.workers),
                "--out", path[: -len("-cards.json")] + ".txt"]
        print(f"{path}: check_parts.py {' '.join(args)}", flush=True)
        if not a.dry:
            CP.main(args)
            report += [path] + (changes(old, json.load(open(path))) or ["  no card changed"])
    if report:
        print("\n".join(["", "refresh report:"] + report))


if __name__ == "__main__":
    main()
