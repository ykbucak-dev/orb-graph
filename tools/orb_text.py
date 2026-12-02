"""The text format's files (roadmap step 4, Kayra 2026-11-30): parts/text/*.orb.

    python tools/orb_text.py write                    # regenerate the generated .orb files, their cards,
                                                      # and parts/hand-built.json from the hand-built .orb files
    python tools/orb_text.py check                    # every .orb agrees with its JSON, and no card is stale
    python tools/orb_text.py show FILE [HIT]          # print any part or search hit as text (reads only)

One source per part (Kayra, 2026-11-30):
- **hand-built parts**: the .orb file is the source. `write` makes their entries in
  parts/hand-built.json from it (the other tools keep reading the JSON);
- **derived and found parts**: the JSON is the source. Their .orb files start with a `generated from`
  line and are rewritten by `write`; don't edit them.

Which parts get a generated .orb: every canonical part in parts/library.json (the NOT family: each
member). Each .orb's card block is copied from the checker's card files when a card was measured on
that same graph (same name, same source); the card's fingerprint is the graph's.
"""

import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import text as T  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402

TEXT_DIR = "parts/text"
HAND_BUILT = "parts/hand-built.json"
CARD_FILES = ["results/part-check/catalogue-cards.json", "results/part-check/not-family-cards.json",
              "results/part-check/official-rules-cards.json", "results/grow-standard-small/cards.json",
              "results/composed/or-cards.json", "results/fanout/fanout-cards.json",
              "results/part-check/waste-sinks-cards.json",
              "results/part-check/refill-buffer-cards.json", "results/composed/or-refill-cards.json",
              "results/part-check/refusal-and-cards.json", "results/composed/aanb-cards.json",
              "results/part-check/refusal-or-cards.json", "results/part-check/sink-memory-cards.json",
              "results/part-check/sum-carry-cards.json", "results/composed/full-adder-cards.json"]
FIRST = ("name", "origin", "designed", "target", "N", "pulse", "clock", "nodes", "inputs", "outputs",
         "weights", "rears", "wells", "delays")
SLUG = {"A AND NOT B": "a-and-not-b", "XOR": "xor", "memory": "memory", "AND": "and", "NOT": "not",
        "gain 2": "gain-2", "copy / splitter": "copy-splitter", "OR": "or"}


def hits_of(path):
    return F.load(path)["hits"]


def resolve(file, hit, key=None):
    """The part a `generated from` line names. key "standard.library_part": a search hit's library
    candidate, completed with the hit's target, inputs and rules (as tools/compose.py does)."""
    h = hits_of(file)[hit]
    if key is None:
        return h
    if key != "standard.library_part":
        raise ValueError(f"unknown key {key!r}")
    return dict(h["standard"]["library_part"], target=h["target"], inputs=h["inputs"], rules=h["rules"],
                rule_set=h["rule_set"])


def find_part(name):
    """(file, hit, key) of the part with this name: in parts/*.json first, then a search hit's
    library candidate."""
    for f in sorted(glob.glob("parts/*.json")):
        for i, h in enumerate(F.load(f).get("hits", [])):
            if h.get("name") == name:
                return f, i, None
    for f in sorted(glob.glob("results/*/hits.json")):
        for i, h in enumerate(hits_of(f)):
            lp = (h.get("standard") or {}).get("library_part") if isinstance(h.get("standard"), dict) else None
            if lp and lp.get("name") == name:
                return f, i, "standard.library_part"
    raise KeyError(f"no part named {name!r}")


def generated_parts():
    """[(.orb path, (file, hit, key))] for every canonical library part that isn't hand-built."""
    out = []
    for p in json.load(open("parts/library.json"))["parts"]:
        slug = SLUG.get(p["function"]) or re.sub(r"[^a-z0-9]+", "-", p["function"].lower()).strip("-")
        if "family" in p:
            members = [(i, h) for i, h in enumerate(hits_of("parts/not-family.json"))
                       if h["name"].startswith(p["family"] + ", well matched to P = ")]
            for i, h in members:
                out.append((f"{TEXT_DIR}/{slug}-p{h['clock']}.orb", ("parts/not-family.json", i, None)))
        else:
            # a hand-built library part gets its library file too, generated from parts/hand-built.json
            # (its own hand-built .orb stays the source), so every function keeps one file name
            out.append((f"{TEXT_DIR}/{slug}.orb", find_part(p["name"])))
    return out


def load_cards():
    cards = []
    for f in CARD_FILES:
        if os.path.exists(f):
            for c in json.load(open(f)):
                cards.append(dict(c, _from=f))
    return cards


def card_for(part, source, cards):
    """The checker's card for this part: the same name, measured on the same source (file, hit), and,
    when the card carries a fingerprint, on the same graph. None if there is none."""
    fp = T.fingerprint(part)
    for c in cards:
        if c["name"] != part.get("name"):
            continue
        src = c.get("source") or {}
        if (src.get("file"), src.get("hit")) != tuple(source[:2]):
            continue
        if c.get("fingerprint") not in (None, fp):
            continue
        return c
    return None


def sources():
    """The hand-built .orb files (no `generated` line), sorted by file name: [(path, part, info)]."""
    out = []
    for path in sorted(glob.glob(f"{TEXT_DIR}/*.orb")):
        part, info = T.read(open(path).read())
        if info["generated"] is None:
            out.append((path, part, info))
    return out


def with_card(text, card_block):
    """`text` with its card block (from the `card` line to the end) replaced by `card_block`."""
    lines = text.splitlines()
    cut = next((k for k, l in enumerate(lines) if l.startswith("card")), len(lines))
    body = "\n".join(lines[:cut]).rstrip("\n")
    return body + ("\n\n" + "\n".join(card_block) if card_block else "") + "\n"


def write_all():
    os.makedirs(TEXT_DIR, exist_ok=True)
    cards = load_cards()
    done = []
    for path, src in generated_parts():
        part = resolve(*src)
        c = card_for(part, src, cards)
        text = T.write(part, generated=src, card=c)
        with open(path, "w") as fh:
            fh.write(text)
        done.append(f"{path}: generated from {src[0]} hit {src[1]}" + (f" ({src[2]})" if src[2] else "")
                    + ("" if c else "; no card measured on this graph"))
    # hand-built: the .orb is the source; refresh its card block, then its JSON entry
    hb = json.load(open(HAND_BUILT))
    entries = []
    for k, (path, part, info) in enumerate(sources()):
        c = card_for(part, (HAND_BUILT, k), cards)
        block = T.card_lines(c, T.fingerprint(part)) if c else []
        text = open(path).read()
        new = with_card(text, block)
        if new != text:
            with open(path, "w") as fh:
                fh.write(new)
        entries.append(part)
        done.append(f"{path}: hand-built source -> {HAND_BUILT} hit {k}" + ("" if c else "; no card"))
    hb["meta"]["format"] = F.FORMAT  # the file format's version (Kayra, 2026-12-02)
    hb["meta"]["source"] = (f"Each hit is made from a hand-built .orb file in {TEXT_DIR}/ (the source; "
                            "Kayra 2026-11-30), in file name order, by tools/orb_text.py write. Edit the .orb.")
    hb["hits"] = entries
    with open(HAND_BUILT, "w") as fh:
        fh.write(dump_parts(hb))
    return done


def dump_parts(d):
    """A part file as the hand-made ones look: one key per line, a grid's rows one per line."""
    def val(v, pad):
        if isinstance(v, list) and v and all(isinstance(r, list) for r in v):
            rows = [json.dumps(r) for r in v]
            if all(len(r) == 2 for r in v):
                return "[" + ", ".join(rows) + "]"
            return "[" + (",\n" + " " * (pad + 1)).join(rows) + "]"
        return json.dumps(v)
    out = ["{", '  "meta": ' + json.dumps(d["meta"], indent=4).replace("\n}", "\n  }") + ",", '  "hits": [']
    hits = []
    for h in d["hits"]:
        keys = [k for k in FIRST if k in h] + [k for k in h if k not in FIRST]
        lines = []
        for k in keys:
            head = f'      "{k}": '
            lines.append(head + val(h[k], len(head)))
        hits.append("    {\n" + ",\n".join(lines) + "\n    }")
    out.append(",\n".join(hits))
    out.append("  ]")
    out.append("}")
    return "\n".join(out) + "\n"


def check_all():
    """Every problem found, as text lines (empty: all agree)."""
    problems = []
    cards = load_cards()
    want = {path: src for path, src in generated_parts()}
    hand = hits_of(HAND_BUILT)
    k = 0
    for path in sorted(glob.glob(f"{TEXT_DIR}/*.orb")):
        text = open(path).read()
        try:
            part, info = T.read(text)
        except T.FormatError as e:
            problems.append(f"{path}: {e}")
            continue
        if info["generated"] is not None:
            src = info["generated"]
            if path not in want:
                problems.append(f"{path}: generated, but no library part makes it any more")
            elif tuple(want[path]) != tuple(src):
                problems.append(f"{path}: generated from {src}, but the library part now comes from {want[path]}")
            elif text != T.write(resolve(*src), generated=src, card=card_for(resolve(*src), src, cards)):
                problems.append(f"{path}: differs from what its JSON makes (edit the JSON, then run write)")
        else:
            if k >= len(hand) or not T.same_part(part, hand[k]):
                problems.append(f"{path}: hand-built source and {HAND_BUILT} hit {k} disagree (run write)")
            k += 1
        c = info["card"]
        if c is not None:
            if c.get("fingerprint") != T.fingerprint(part):
                problems.append(f"{path}: stale card (fingerprint {c.get('fingerprint')}, graph {T.fingerprint(part)})")
            if c.get("target", "").split(" (")[0] != part.get("target"):
                problems.append(f"{path}: the card was checked as {c.get('target')!r}, the part says {part.get('target')!r}")
    if k != len(hand):
        problems.append(f"{HAND_BUILT} has {len(hand)} hits but {TEXT_DIR}/ has {k} hand-built .orb files")
    for path in want:
        if not os.path.exists(path):
            problems.append(f"{path}: missing (run write)")
    return problems


def main(argv=None):
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] not in ("write", "check", "show"):
        print(__doc__)
        return 2
    if argv[0] == "write":
        for line in write_all():
            print(line)
        return 0
    if argv[0] == "check":
        problems = check_all()
        for p in problems:
            print(p)
        print("all .orb files agree with their JSON" if not problems else f"{len(problems)} problems")
        return 1 if problems else 0
    path = argv[1]
    hits = hits_of(path)
    for i in ([int(argv[2])] if len(argv) > 2 else range(len(hits))):
        print(f"# {path} hit {i}")
        print(T.write(hits[i]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
