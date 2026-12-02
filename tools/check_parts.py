"""The part checker: how far each part is from the signal standard (orbgraph/standard.py), and a part
card for each one.

    python tools/check_parts.py parts/derived.json --out results/part-check/catalogue.txt   (the catalogue)
    python tools/check_parts.py results/grow-wells-small/on/hits.json --clock 12

For every part (gates, memory, and NOT made with the quiet NOT test; NOT hits made with the old
power test are listed as skipped) it reports:
- the six checks (right answers, exactly m out (a gain-k part: k x m), in one tick, one fixed delay,
  a clean reset within the clock period, drain outputs) with events on a system clock of `--clock`
  ticks, on the official scripts, the held-out scripts and `--fresh` new scripts (waits up to
  `--wait-max`, moved onto the clock), plus the settle time;
- the cycle time (the rated speed: the larger of the shortest gap with every answer right, gaps 1
  to 40, and the settle time);
- every clock period from 1 to 24 at which the part meets the six checks (official and held-out
  scripts);
- whether every input is taken at rest (information only: refused inputs are allowed);
- whether it is a library part: meets the six checks and uses the library's m (3).

A part file may say "gain": k (a gain-k part), and "clock": P (a part made for one clock, like the
NOT family with its well matched to P: it is checked on its own clock instead of `--clock`). With --out it writes the report, a .json next to it
with every number, and part cards: one JSON entry and one readable line per part
(<out>-cards.json, <out>-cards.txt).

`hits_against_standard` is the same check for the growing search (tools/run_grow.py calls it at the
end of every run, Kayra 2026-11-30): each hit is checked as found, and its library candidate (output
port if it answers by a bounce, scaled to m = 3, gain k if it puts out k x m) is checked too.
"""

import argparse
import copy
import json
import os
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import controllers as C  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402
from orbgraph import evolve as E  # noqa: E402
from orbgraph import experiments as X  # noqa: E402
from orbgraph import standard as S  # noqa: E402
from orbgraph import text as T  # noqa: E402

PERIODS = list(range(1, 25))  # the clock periods tried for every part


def scripts_for(h, fresh, wait_max, seed):
    nt = E.hit_not_test(h)
    official = E._scripts_for(h["target"], True, not_test=nt)[0]
    held = E._scripts_for(h["target"], False, not_test=nt)[0]
    new = E.fresh_scripts(h["target"], fresh, wait_max, seed) if fresh else []
    return official, held, new


def rest_accepts(h):
    """S.accepts_at_rest, or {} when a sink left its state while it ran (the six checks already fail
    such a part on its sink)."""
    try:
        return S.accepts_at_rest(h)
    except ValueError as err:
        if "sink left its state" not in str(err):
            raise
        return {}


def sink_names(h, sinks):
    names = h.get("nodes")
    return [str(names[k]) if names else f"n{k}" for k in sinks]


def drained_text(c):
    """'A 9, B 9, AB 18; idle 0' from a card (each event kind's usual count, with the others if any)."""
    if c.get("drained") is None:
        return None
    def one_kind(d):
        if not d:
            return "none"
        vals = list(d)
        return str(vals[0]) if len(vals) == 1 else "/".join(str(v) for v in vals)
    parts = [f"{e} {one_kind(d)}" for e, d in c["drained"].items()]
    return ", ".join(parts) + f"; idle {one_kind(c.get('drained_idle') or {0: 0})} per period"


def one(job):
    key, h, fresh, wait_max, seed, P = job
    off, held, new = scripts_for(h, fresh, wait_max, seed)
    gain = int(h.get("gain", 1))
    r = S.check_part(h, off + held + new, P=P, gain=gain)
    gap, bad = S.cycle_time(h)
    acc = rest_accepts(h)
    return key, {"standard": r, "gap_time": gap, "cycle_bad_gaps": bad,
                 "cycle_time": S.rated_cycle(gap, r["settle_time"]), "accepts": acc,
                 "accepts_all": S.accepts_all(acc), "clocks": S.clocks_that_work(h, off + held, PERIODS, gain=gain),
                 "orbs_spent": S.orbs_spent(h, P)}


def one_hit(job):
    """The standard for one search hit, lighter than `one`: the hit as found gets the six checks on
    the clock (and inputs at rest); its library candidate gets the six checks too, and only when it
    meets them the cycle time and the clocks that work (the slow part)."""
    key, h, fresh, wait_max, seed, P = job
    off, held, new = scripts_for(h, fresh, wait_max, seed)
    gain = int(h.get("gain", 1))
    r = S.check_part(h, off + held + new, P=P, gain=gain)
    acc = rest_accepts(h)
    got = {"standard": r, "gap_time": None, "cycle_bad_gaps": None, "cycle_time": None,
           "accepts": acc, "accepts_all": S.accepts_all(acc), "clocks": None}
    if r["meets"]:
        gap, bad = S.cycle_time(h)
        got.update(gap_time=gap, cycle_bad_gaps=bad, cycle_time=S.rated_cycle(gap, r["settle_time"]),
                   clocks=S.clocks_that_work(h, off + held, PERIODS, gain=gain), orbs_spent=S.orbs_spent(h, P))
    return key, got


def is_ready(h, fresh=20, wait_max=99, seed=9_000, P=12, src="results/search/hits.json"):
    """True when a hit's library candidate meets the six checks at m = 3: the same verdict as
    "ready_to_chain" in hits_against_standard (same scripts, same clock), for the search's stop rule
    (Kayra, 2026-11-30). A quick screen first: the hit and its candidate on the official scripts only
    (a part that fails on some scripts fails on more); only a candidate that passes it gets the full
    scripts. NOT hits made with the old power test are never ready."""
    if E.hit_not_test(h) == "power":
        return False
    off, held, new = scripts_for(h, fresh, wait_max, seed)
    for scripts in (off, off + held + new):
        found = S.check_part(h, scripts, P=P)
        d, _ = library_candidate(src, 0, h, found["gain_seen"])
        if d is None:
            return False
        r = S.check_part(d, scripts, P=P, gain=int(d.get("gain", 1)))
        if not (r["meets"] and int(d["pulse"]) == S.LIBRARY_M):
            return False
    return True


def standard_credit(h, fresh=20, wait_max=99, seed=9_000, P=12, src="results/search/hits.json"):
    """Partial credit for the search (Kayra, 2026-11-30): (share, ready). share = how many of the six
    checks the hit's library candidate meets on the official scripts, out of 6 (0 when there is no
    candidate: m can't be scaled to 3, or a NOT made with the old power test). ready = is_ready(h), asked
    only when the share is 1, so it is the same verdict as "ready_to_chain" at the end of the run."""
    if E.hit_not_test(h) == "power":
        return 0.0, False
    off, _, _ = scripts_for(h, 0, wait_max, seed)
    d, _ = library_candidate(src, 0, h, S.check_part(h, off, P=P)["gain_seen"])
    if d is None:
        return 0.0, False
    r = S.check_part(d, off, P=P, gain=int(d.get("gain", 1)))
    share = sum(r["checks"].values()) / len(r["checks"])
    if share < 1 or int(d["pulse"]) != S.LIBRARY_M:
        return share, False
    return share, is_ready(h, fresh, wait_max, seed, P, src)


def library_candidate(src, n, h, gain_seen):
    """The hit made ready for the library the way tools/derive_parts.py does it, with no hand step:
    an output port when it answers by a bounce, scaled to m = 3 when 3 / m is whole, gain k when the
    hit as found already puts out k x m. None when m can't be scaled to 3 (the reason is returned)."""
    import derive_parts as D  # in this folder; imported here so this file's own command line needs nothing new
    m = int(h["pulse"])
    if m != S.LIBRARY_M and S.LIBRARY_M % m != 0:
        return None, f"m = {m} can't be scaled to m = {S.LIBRARY_M} (3 / {m} isn't whole)"
    return D.derive(src, n, h, {"gain": gain_seen} if gain_seen else {}), None


def not_recipe(src, n, h, P):
    """The NOT recipe (Kayra, 2026-11-30), a labelled attempt of its own, tried only on NOT hits whose
    library version fails: an output port of room m, the input node's room set to m, every well 1 orb
    every P / 3 ticks, pulse m (m = 3). A quiet NOT answers with 1-orb bounces from its well and the
    port adds them up, so the port's room sets the pulse and the well's period sets the clock.
    Returns (part, None), or (None, reason) when the recipe doesn't apply."""
    m = S.LIBRARY_M
    if P % 3:
        return None, f"the clock {P} isn't a multiple of 3"
    if not any(w[0] for w in h.get("wells", [])):
        return None, "it has no well"
    k_in = h["inputs"]["A"]
    row = [w for w in h["weights"][k_in] if w]
    if len(row) != 1:
        return None, f"its input node has {len(row)} out-edges (the recipe sizes one)"
    d = copy.deepcopy(h)
    d["weights"][k_in] = [m if w else 0 for w in d["weights"][k_in]]  # the input node's room: m
    d["wells"] = [[1, P // 3] if w[0] else [0, 0] for w in d["wells"]]
    d["pulse"] = m
    d.pop("gain", None)
    d = S.with_output_port(d, room=m) if S.bounce_outputs(d) else d
    d["origin"] = "derived by the NOT recipe"
    d["steps"] = ["NOT recipe"]
    d["recipe"] = {"input_room": m, "port_room": m, "wells": f"1 orb every {P // 3} ticks", "pulse": m, "clock": P}
    d["derived_from"] = {"file": src, "hit": n, "origin": h.get("origin", "found by search")}
    d["name"] = f"{part_name(src, n, h)}, NOT recipe for P = {P}"
    return d, None


def hits_against_standard(hits, src, protocol_extra=None, fresh=20, wait_max=99, seed=9_000, P=12, workers=1):
    """Every hit of a search through the signal standard: returns one record per hit,
    {"as_found": card, "library": card or None, "library_part": the candidate's graph or None,
    "library_skipped": reason or None, "ready_to_chain": the candidate is a library part}, and for NOT
    hits whose library version fails, the NOT recipe as its own attempt ("not_recipe" card,
    "not_recipe_part", "not_recipe_ready", or "not_recipe_skipped"): it never counts as ready_to_chain.
    NOT hits made with the old power test are skipped (as in the checker)."""
    protocol = {"boot": X.PROTOCOL["boot"], "window": X.SCRIPT["window"], "not_window": X.SCRIPT["not_window"],
                "scripts": f"official + held-out {E.HELD_OUT['count']} + {fresh} fresh (waits up to {wait_max}, seed {seed})",
                "clock": P, "boot_on_clock": S.clock_boot(X.PROTOCOL["boot"], P), "grounds_in_twin": S.GROUNDS_IN_TWIN,
                "cycle": f"gaps 1 to {S.CYCLE_MAX}, 24 sequences per gap; only for parts that meet the checks",
                "orbs_spent": S.SPENT_HOW + " Only for parts that meet the checks.",
                "clocks_tried": f"1 to {PERIODS[-1]}, official + held-out scripts; only for parts that meet the checks",
                "rest_phases": 64, "library_m": S.LIBRARY_M, "reading": S.READING, **(protocol_extra or {})}
    out = [None] * len(hits)
    todo = [n for n, h in enumerate(hits) if E.hit_not_test(h) != "power"]
    for n, h in enumerate(hits):
        if n not in todo:
            out[n] = {"skipped": "NOT made with the old power test", "ready_to_chain": False}

    def run(jobs):
        if workers > 1 and len(jobs) > 1:
            with Pool(min(workers, len(jobs))) as pool:
                return dict(pool.map(one_hit, jobs))
        return dict(map(one_hit, jobs))
    first = run([(n, hits[n], fresh, wait_max, seed, P) for n in todo])
    cands, skipped = {}, {}
    for n in todo:
        d, why = library_candidate(src, n, hits[n], first[n]["standard"]["gain_seen"])
        if d is None:
            skipped[n] = why
        else:
            cands[n] = d
    second = run([(n, d, fresh, wait_max, seed, P) for n, d in cands.items()])
    # the NOT recipe: its own attempt, only for NOT hits whose library version is missing or fails
    recipes, recipe_skipped = {}, {}
    for n in todo:
        if hits[n]["target"] != "NOT" or (n in second and second[n]["standard"]["meets"]
                                           and int(cands[n]["pulse"]) == S.LIBRARY_M):
            continue
        d, why = not_recipe(src, n, hits[n], P)
        if d is None:
            recipe_skipped[n] = why
        else:
            recipes[n] = d
    third = run([(n, d, fresh, wait_max, seed, P) for n, d in recipes.items()])
    for n in todo:
        rec = {"as_found": card(src, n, hits[n], first[n], protocol), "library": None,
               "library_part": None, "library_skipped": skipped.get(n)}
        if n in cands:
            rec["library"] = card(src, n, cands[n], second[n], protocol)
            rec["library_part"] = {k: cands[n][k] for k in ("N", "pulse", "weights", "rears", "wells", "delays", "gain",
                                                              "steps", "derived_from", "origin", "name")
                                   if k in cands[n]}
        rec["ready_to_chain"] = bool(rec["library"] and rec["library"]["library_part"])
        if n in recipes:
            rec["not_recipe"] = card(src, n, recipes[n], third[n], protocol)
            rec["not_recipe_part"] = {k: recipes[n][k] for k in ("N", "pulse", "weights", "rears", "wells", "delays", "steps",
                                                                 "recipe", "derived_from", "origin", "name")
                                      if k in recipes[n]}
            rec["not_recipe_ready"] = bool(rec["not_recipe"]["library_part"])
        elif n in recipe_skipped:
            rec["not_recipe_skipped"] = recipe_skipped[n]
        out[n] = rec
    return out, protocol


def standard_lines(hits, records):
    """Plain-words lines for summary.txt: one per hit, then the tally."""
    lines = []
    for n, (h, rec) in enumerate(zip(hits, records)):
        if "skipped" in rec:
            lines.append(f"hit {n} ({h['target']}): skipped, {rec['skipped']}")
            continue
        a, lib = rec["as_found"], rec["library"]
        failed = [S.CHECK_NAMES[k] for k in S.CHECKS if not a["checks"][k]]
        line = (f"hit {n} ({h['target']}, {h['N']} nodes, m {a['m']}): as found "
                + ("meets all six checks" if a["meets"] else "misses " + ", ".join(failed)))
        if lib is None:
            line += f"; no library candidate: {rec['library_skipped']}"
        else:
            lf = [S.CHECK_NAMES[k] for k in S.CHECKS if not lib["checks"][k]]
            line += (f"; library candidate ({', '.join(lib['steps']) or 'unchanged'}"
                     + (f", {lib['kind']}" if lib["kind"] != "plain" else "") + "): "
                     + (f"READY TO CHAIN, delay {lib['delay']}, cycle {lib['cycle_time']}, clocks that work "
                        f"{_ranges(lib['clocks_that_work']) or 'none'}" if rec["ready_to_chain"]
                        else "misses " + ", ".join(lf)))
        if "not_recipe" in rec:
            nr = rec["not_recipe"]
            line += ("; NOT recipe: " + (f"PASSES, delay {nr['delay']}, settle {nr['settle_time']}, clocks that work "
                                         f"{_ranges(nr['clocks_that_work']) or 'none'}" if rec["not_recipe_ready"]
                                         else "misses " + ", ".join(S.CHECK_NAMES[k] for k in S.CHECKS
                                                                    if not nr["checks"][k])))
        elif "not_recipe_skipped" in rec:
            line += f"; NOT recipe doesn't apply: {rec['not_recipe_skipped']}"
        if len(h.get("found_in_runs", [])) > 1:
            line += f" (same graph found in runs {', '.join(map(str, h['found_in_runs']))})"
        lines.append(line)
    n_ready = sum(r["ready_to_chain"] for r in records)
    n_found = sum(1 for r in records if "as_found" in r and r["as_found"]["meets"])
    lines.append(f"{n_ready} of {len(records)} hits are ready to chain (their library candidate meets the "
                 f"standard at m = {S.LIBRARY_M}); {n_found} meet the six checks as found")
    recipe = [r for r in records if "not_recipe" in r]
    if recipe:
        lines.append(f"NOT recipe (its own attempt, not counted above): {sum(r['not_recipe_ready'] for r in recipe)} "
                     f"of {len(recipe)} NOT hits pass")
    return lines


def runs_with_ready(hits, records, runs_per_target):
    """Per target and rule set: how many runs produced at least one ready part (library version), and separately how
    many produced a NOT that passes with the NOT recipe. Hits are counted once each, after duplicates
    across runs were merged (a merged hit counts for every run that found it)."""
    out = {}
    for h, rec in zip(hits, records):
        t = out.setdefault(f"{h['target']} {h.get('rule_set')}", {"runs": runs_per_target, "hits": 0, "ready": set(), "recipe": set()})
        t["hits"] += 1
        for run in h.get("found_in_runs", [h.get("run")]):
            if rec.get("ready_to_chain"):
                t["ready"].add(run)
            if rec.get("not_recipe_ready"):
                t["recipe"].add(run)
    return {k: {"runs": v["runs"], "distinct_hits": v["hits"], "runs_with_a_ready_part": len(v["ready"]),
                **({"runs_with_a_ready_not_recipe": len(v["recipe"])} if k.startswith("NOT ") else {})}
            for k, v in out.items()}


def part_name(src, n, h):
    if h.get("name"):
        return h["name"]
    d = os.path.relpath(os.path.dirname(src), "results") if src.startswith("results") else src
    return f"{h['target']} {d} #{n}"


def card(src, n, h, got, protocol):
    r = got["standard"]
    rec = {k: h[k] for k in ("label", "outside") if k in h} or C.record(orbs_fed=True)
    gain = int(h.get("gain", 1))
    c = {
        "name": part_name(src, n, h), "target": h["target"], "kind": f"gain {gain}" if gain > 1 else "plain",
        "origin": h.get("origin", "found by search"), "source": {"file": src, "hit": n},
        "nodes": h["N"], "exits": r["exits"], "outputs": r["outputs"], "m": int(h["pulse"]), "clock": r["clock"], "delay": r["delay"],
        "settle_time": r["settle_time"], "cycle_time": got["cycle_time"],
        "orbs_spent": got.get("orbs_spent"),  # information only (Kayra, 2026-12-01); None: not measured
        "clocks_that_work": got["clocks"],  # None: not measured (the search hook measures it only for parts that meet the checks)
        "checks": r["checks"], "meets": r["meets"],
        "waste_sinks": sink_names(h, r.get("waste_sinks", [])), "sink_filled": r.get("sink_filled", 0),
        "busy_sinks": [f"{n} (rhythm {w})" for n, (_, w) in zip(sink_names(h, [k for k, _ in r.get("busy_sinks", [])]),
                                                                  r.get("busy_sinks", []))],
        "drained": r.get("drained"), "drained_idle": r.get("drained_idle"),
        "library_part": bool(r["meets"] and int(h["pulse"]) == S.LIBRARY_M),
        "inputs_taken_at_rest": got["accepts_all"],
        "runs_on_wells": bool(h.get("runs_on_wells", False) or any(w[0] for w in h.get("wells", []))),
        "label": rec["label"], "outside": rec["outside"],
        "rule_set": h.get("rule_set"), "rules": h["rules"], "protocol": protocol,
        "fingerprint": T.fingerprint(h),  # the graph this card was measured on (orbgraph/text.py)
    }
    for k in ("derived_from", "steps", "composed_of", "found_as"):  # found_as: one design found more than once
        if k in h:
            c[k] = h[k]
    if h["target"] == "NOT":
        c["not_test"] = E.hit_not_test(h)
    notes = []
    if r["gain_seen"] and gain == 1:
        notes.append(f"gain candidate: puts out {r['gain_seen']} x m in one tick (a gain-{r['gain_seen']} part)")
    if not r["checks"]["right"]:
        notes.append(f"wrong answers on the clock of {r['clock']}")
    if r["bounce_outputs"]:
        notes.append("answers with a bounce out of the exit: needs an output port to drain")
    if r["meets"] and int(h["pulse"]) != S.LIBRARY_M:
        notes.append(f"meets the checks, but at m = {h['pulse']}, not the library's m = {S.LIBRARY_M}")
    if r.get("sink_filled"):
        notes.append(f"a sink left its state on {r['sink_filled']} ticks (a waste sink took orbs, or a busy sink "
                     "left its rhythm): the sink design doesn't hold here")
    if not r["checks"]["clean"] and r.get("ground_nodes"):
        notes.append(f"ground nodes {sink_names(h, r['ground_nodes'])} keep orbs: fails the no-ground check "
                     "(Kayra, 2026-12-02); a waste sink would drain them")
    notes += list(h.get("notes", []))  # notes the part file carries (a stopgap, say)
    if notes:
        c["notes"] = notes
    return c


def card_line(c):
    passed = [S.CHECK_NAMES[k] for k in S.CHECKS if c["checks"][k]]
    checks = "all six" if c["meets"] else (", ".join(passed) if passed else "none")
    cl = c["clocks_that_work"]
    line = (f"{c['name']} | {c['target']}{' (' + c['kind'] + ')' if c['kind'] != 'plain' else ''} | {c['origin']} | "
            f"{c['nodes']} nodes | "
            + (f"{c['exits']} exits: {', '.join(c['outputs'])} | " if c.get("exits", 1) > 1 else "")
            + f"m {c['m']} | clock {c['clock']} | "
            f"delay {c['delay'] if c['delay'] is not None else 'varies'} | settle "
            f"{c['settle_time'] if c['settle_time'] is not None else 'never'} | cycle "
            f"{c['cycle_time'] if c['cycle_time'] is not None else 'unknown' if cl is not None else 'not measured'} | clocks that work: "
            f"{'not measured' if cl is None else _ranges(cl) if cl else 'none'} | checks: {checks} | library part: {'yes' if c['library_part'] else 'no'} | "
            f"inputs at rest: {'all taken' if c['inputs_taken_at_rest'] else 'some refused (allowed)'} | {c['label']} ("
            + ", ".join(k.replace('_', ' ') for k, v in c["outside"].items() if v) + f") | {c['rule_set']}"
            + (f" | NOT test {c['not_test']}" if "not_test" in c else ""))
    if c.get("waste_sinks") or c.get("busy_sinks"):
        line += (f" | sinks: {', '.join(c.get('waste_sinks', []) + c.get('busy_sinks', []))} ("
                 + ("kept their state" if not c.get("sink_filled") else f"LEFT their state on {c['sink_filled']} ticks")
                 + ")")
    if drained_text(c):
        line += f" | drained per event: {drained_text(c)}"
    if c.get("orbs_spent"):
        line += " | orbs spent: " + S.spent_text(c["orbs_spent"])
    if c.get("steps"):
        line += " | steps: " + ", ".join(c["steps"])
    if c.get("found_as"):
        line += " | one design, found as: " + "; ".join(c["found_as"])
    if c.get("notes"):
        line += " | " + "; ".join(c["notes"])
    return line


def _ranges(xs):
    out, i = [], 0
    while i < len(xs):
        j = i
        while j + 1 < len(xs) and xs[j + 1] == xs[j] + 1:
            j += 1
        out.append(str(xs[i]) if i == j else f"{xs[i]}-{xs[j]}")
        i = j + 1
    return ", ".join(out)


def short(d):
    """{1: 16, 6: 13} -> '1 (16x), 6 (13x)'."""
    return ", ".join(f"{k} ({v}x)" for k, v in d.items())


def describe(c, got):
    r = got["standard"]
    head = (f"{c['name']}: {c['target']}" + (f" ({c['kind']})" if c["kind"] != "plain" else "")
            + (f", {c['exits']} exits ({', '.join(c['outputs'])})" if c.get("exits", 1) > 1 else "")
            + f", {c['nodes']} nodes, m {c['m']}, rules {c['rule_set']}, {c['origin']}, runs on wells: {c['runs_on_wells']}")
    k = r["checks"]
    lines = [head]
    if c.get("steps"):
        lines.append(f"  derived from {c['derived_from']['name']}: " + ", ".join(c["steps"]))
    if c.get("found_as"):
        lines.append("  one design, found as: " + "; ".join(c["found_as"]))
    lines.append(f"  on a clock of {r['clock']} ticks: right answers {r['scripts_right']}/{r['scripts']} scripts"
                 + ("" if k["right"] else f" ({r['wrong_answers']} wrong answers, {r['loud_waits']} noisy waits)"))
    want = r["gain"] * r["pulse"]
    lines.append(f"  'on' answers: {r['on_answers']}" + (" (counted per exit)" if r["exits"] > 1 else "")
                 + f" (each should be {want} orbs); sizes out: "
                 + (", ".join(f"{s} orbs ({v}x)" for s, v in r["out_sizes"].items()) or "none")
                 + f"; spread over more than one tick: {r['spread']}")
    lines.append("  delay of the first orb out: "
                 + ("; ".join(f"{e}: {short(d)}" for e, d in r["delays"].items()) or "none"))
    st = r["settle_time"]
    lines.append(f"  clean reset within the clock period: {r['events'] - r['unclean']}/{r['events']} events; settle time "
                 + (str(st) if st is not None else f"never ({r['never_settled']} events never settled)")
                 + ("; keeps orbs in ground nodes " + ", ".join(f"n{k}" for k in r["ground_nodes"]) + " (the no-ground check)"
                    if r["unclean"] and r.get("ground_nodes") else ""))
    lines.append("  drain outputs: " + ("yes" if k["drain_out"] else f"no, answers by a bounce on edges {r['bounce_outputs']}"))
    bad = got["cycle_bad_gaps"]
    lines.append(f"  cycle time: {got['cycle_time'] if got['cycle_time'] is not None else 'unknown'} (all answers right from "
                 f"a gap of {got['gap_time'] if got['gap_time'] is not None else 'more than ' + str(S.CYCLE_MAX)}"
                 + (f"; wrong at gaps {_ranges(bad)}" if bad else "") + ")")
    lines.append("  clocks that work (1-24): " + (_ranges(got["clocks"]) if got["clocks"] else "none"))
    if c.get("waste_sinks") or c.get("busy_sinks"):
        kinds = ([f"waste sinks {', '.join(c['waste_sinks'])} (must stay empty)"] if c.get("waste_sinks") else []) + \
                ([f"busy sinks {', '.join(c['busy_sinks'])} (must keep their rhythm)"] if c.get("busy_sinks") else [])
        lines.append(f"  sinks: {'; '.join(kinds)}; left their state on {r['sink_filled']} ticks (must be 0)")
    if r.get("drained") is not None:
        lines.append("  drained orbs per event (in its clock period): "
                     + ("; ".join(f"{e}: {short(d)}" for e, d in r["drained"].items()) or "none")
                     + "; per empty period of a wait: " + (short(r["drained_idle"]) or "no empty periods"))
    if got.get("orbs_spent"):
        lines.append(f"  orbs spent per event (clock {got['orbs_spent']['clock']}, information only): "
                     + S.spent_text(got["orbs_spent"]))
    acc = "; ".join(f"{state}: " + ", ".join(f"{nm} {a}/{n}" for nm, (a, n) in per.items())
                    for state, per in got["accepts"].items()) or "not measured (a sink left its state)"
    lines.append(f"  inputs taken at rest (phases): {acc}; refused during the scripts: {r['refused_inputs']} (allowed)")
    failed = [S.CHECK_NAMES[x] for x in S.CHECKS if not k[x]] + (["a sink left its state"] if r.get("sink_filled") else [])
    lines.append("  verdict: " + (f"MEETS the standard, delay {r['delay']}" if r["meets"] else "misses: " + ", ".join(failed))
                 + ("; LIBRARY PART (m = 3)" if c["library_part"] else ""))
    for note in c.get("notes", []):
        lines.append("  note: " + note)
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--fresh", type=int, default=100, help="fresh scripts on top of official and held-out")
    ap.add_argument("--wait-max", type=int, default=99)
    ap.add_argument("--seed", type=int, default=9_000)
    ap.add_argument("--only", default="", help="comma list of hit numbers (applies to every file)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--clock", type=int, default=12,
                    help="the system clock period P: events only on multiples of P (12 is the default; the library works on P = 3k from 12)")
    a = ap.parse_args(argv)
    keep = {int(x) for x in a.only.split(",")} if a.only else None
    jobs, skipped = [], []
    for f in a.files:
        for n, h in enumerate(F.load(f)["hits"]):
            if keep is not None and n not in keep:
                continue
            if E.hit_not_test(h) == "power":
                skipped.append(f"{f} hit {n}")
                continue
            jobs.append(((f, n), h, a.fresh, a.wait_max, a.seed, int(h.get("clock", a.clock))))
    own = sorted({int(h["clock"]) for _, h, *_ in jobs if "clock" in h})
    if a.workers == 1:  # in this process (tests use it)
        got = dict(map(one, jobs))
    else:
        with Pool(a.workers) as pool:
            got = dict(pool.map(one, jobs))
    protocol = {"boot": X.PROTOCOL["boot"], "window": X.SCRIPT["window"], "not_window": X.SCRIPT["not_window"],
                "scripts": f"official + held-out {E.HELD_OUT['count']} + {a.fresh} fresh (waits up to {a.wait_max}, seed {a.seed})",
                "clock": a.clock, "boot_on_clock": S.clock_boot(X.PROTOCOL["boot"], a.clock), "grounds_in_twin": S.GROUNDS_IN_TWIN,
                "cycle": f"gaps 1 to {S.CYCLE_MAX}, 24 sequences per gap", "rest_phases": 64,
                "clocks_tried": f"1 to {PERIODS[-1]}, official + held-out scripts", "library_m": S.LIBRARY_M, "reading": S.READING,
                "orbs_spent": S.SPENT_HOW}
    if own:
        protocol["own_clocks"] = own
    lines = [f"check_parts: events on a system clock of {a.clock} ticks; official + held-out + {a.fresh} fresh scripts "
             f"(waits up to {a.wait_max}, seed {a.seed}, moved onto the clock), after a boot of "
             f"{S.clock_boot(X.PROTOCOL['boot'], a.clock)} ticks"
             + (f"; parts with a clock of their own use it ({', '.join(map(str, own))}), with the boot rounded up "
                "to their clock" if own else ""), ""]
    cards, meets = [], []
    for (f, n), h, *_ in jobs:
        c = card(f, n, h, got[(f, n)], protocol)
        cards.append(c)
        lines += describe(c, got[(f, n)]) + [""]
        if c["meets"]:
            meets.append(c["name"])
    if skipped:
        lines.append("Skipped (NOT hits made with the old power test; they count only when found again "
                     "with the quiet test): " + ", ".join(skipped))
    tally = {k: sum(got[(f, n)]["standard"]["checks"][k] for (f, n), *_ in jobs) for k in S.CHECKS}
    lines.append(f"{len(meets)} of {len(jobs)} parts meet the standard" + (": " + "; ".join(meets) if meets else ""))
    lines.append("parts passing each check: " + ", ".join(f"{S.CHECK_NAMES[k]} {v}" for k, v in tally.items()))
    lib = [c for c in cards if c["library_part"]]
    lines.append(f"library parts (all six checks, m = {S.LIBRARY_M}): {len(lib)} of {len(cards)}"
                 + (": " + "; ".join(c["name"] for c in lib) if lib else ""))
    if lib and own:
        lines.append("no clock common to every part is reported: some parts are made for one clock each")
    elif lib:
        common = sorted(set.intersection(*(set(c["clocks_that_work"]) for c in lib)))
        lines.append("clock periods (1-24) that work for every library part: " + (_ranges(common) if common else "none"))
    lines.append(f"inputs taken at rest by every input: {sum(c['inputs_taken_at_rest'] for c in cards)} of {len(cards)} "
                 "(information only)")
    gains = [c["name"] for c in cards if any("gain candidate" in x for x in c.get("notes", []))]
    if gains:
        lines.append("gain candidates: " + "; ".join(gains))
    text = "\n".join(lines)
    print(text)
    if a.out:
        base = os.path.splitext(a.out)[0]
        with open(a.out, "w") as fh:
            fh.write(text + "\n")
        with open(base + ".json", "w") as fh:
            json.dump({"protocol": protocol, "parts": [
                {"file": f, "hit": n, "rule_set": h.get("rule_set"), "rules": h["rules"], **got[(f, n)]}
                for (f, n), h, *_ in jobs]}, fh, indent=1, default=str)
        with open(base + "-cards.json", "w") as fh:
            json.dump(cards, fh, indent=1)
        with open(base + "-cards.txt", "w") as fh:
            fh.write("\n".join(card_line(c) for c in cards) + "\n")
    return got


if __name__ == "__main__":
    main()


def merge_duplicates(hits):
    """One hit per distinct graph (same target, rule set, weights, rears and wells; Kayra, 2026-11-30):
    the first one found is kept, with "found_in_runs" listing every run that found that graph."""
    keep, index = [], {}
    for h in hits:
        key = json.dumps([h["target"], h.get("rule_set"), h["weights"], h.get("rears"), h.get("wells"), h.get("delays")])
        if key in index:
            index[key].setdefault("found_in_runs", [index[key].get("run")])
            if h.get("run") not in index[key]["found_in_runs"]:
                index[key]["found_in_runs"].append(h.get("run"))
            continue
        h = dict(h, found_in_runs=[h.get("run")])
        index[key] = h
        keep.append(h)
    return keep
