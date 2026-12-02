"""Pin v1 (Kayra, 2026-12-02): one saved run file per library part, in results/v1-runs/.

    python tools/pin_v1.py           # write the run files (once, when v1 is frozen)
    python tools/pin_v1.py check     # play every pinned run again and say whether anything changed

Each run file is the part played on the plain tick (tools/orb_run.py, the recorder listening) with
its first official test script on its clock, after the 64-tick boot: every tick's orbs stored, in
flight, landed, refused, fired and out of each exit. tests/test_v1_pin.py plays every pinned run again
from the part saved inside the run file (its `text`), not from today's library, so the library can
keep growing (library 1.0, 1.1, ...) while the pin keeps testing the same graphs. If any number in any
run changes, the rules, the file format or the protocols have changed, and v1 is broken.

Only `made_by.commit` (the commit that made the file) is left out of the comparison.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import orb_run  # noqa: E402
import orb_text  # noqa: E402
from orbgraph import text as T  # noqa: E402

OUT = "results/v1-runs"


def library_parts():
    """[(slug, part)] for every canonical library part (the NOT family: each member), from the
    library's .orb files."""
    out = []
    for path, _src in orb_text.generated_parts():
        out.append((os.path.splitext(os.path.basename(path))[0], T.read(open(path).read())[0]))
    return out


def comparable(run):
    """The run without the commit that made it."""
    run = json.loads(json.dumps(run))
    run["made_by"].pop("commit", None)
    return run


def replay(run):
    """The same run made again today, from the part saved inside it."""
    h = T.read(run["text"])[0]
    p = run["protocol"]
    if p["script_from"] == "--inputs":
        inputs = [(e["tick"], e["inputs"]) for e in p["script"]]
    else:
        inputs = None
    pulse = p["pulse"] if p["pulse_from"] == "--pulse" else None
    return orb_run.record_run(h, inputs, p["ticks_after_boot"], pulse, boot=p["boot"])


def pinned():
    return sorted(os.path.join(OUT, f) for f in os.listdir(OUT) if f.endswith(".run.json"))


def write():
    os.makedirs(OUT, exist_ok=True)
    for slug, h in library_parts():
        run = orb_run.record_run(h)
        path = os.path.join(OUT, slug + ".run.json")
        with open(path, "w") as fh:
            json.dump(run, fh, separators=(",", ":"))
        print(f"{path}: {h['name']}, {len(run['ticks'])} ticks, {len(run['protocol']['script'])} events, "
              f"{os.path.getsize(path) // 1024} KB")


def check():
    bad = []
    for path in pinned():
        run = json.load(open(path))
        if comparable(replay(run)) != comparable(run):
            bad.append(path)
    for b in bad:
        print(f"{b}: CHANGED")
    print(f"{len(pinned()) - len(bad)} of {len(pinned())} pinned runs play exactly as saved")
    return 1 if bad else 0


def main(argv=None):
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["check"]:
        return check()
    write()
    return 0


if __name__ == "__main__":
    sys.exit(main())
