"""The growing search (orbgraph/grow.py), from the command line.

    python tools/run_grow.py OR --runs 3 --gens 100                     # quick check: it should find ORs
    python tools/run_grow.py "A AND NOT B",AND,XOR,NOT,memory --runs 6   # the targets the long run missed
    python tools/run_grow.py AND --max-n 10 --patience 40 --rules pushback
    python tools/run_grow.py memory --seeds blocker --rules no-pushback-spill+leak4-all   # start half from the blocker
    python tools/run_grow.py "A AND NOT B" --rules pushback+fit --rears 0.3   # exact overflow, with rears
    python tools/run_grow.py "A AND NOT B" --rules pushback+fit+inlet --rears 0.3 --wells 0.3   # graphs may place wells
    python tools/run_grow.py XOR --rules pushback+fit+inlet --rears 0.3 --wells 0.3 --delays 0,1,2   # and edge delays

Each run is --restarts shorter runs (default 4, Kayra 2026-11-30: restarts tie or beat one long run
on every target), each of --gens / --restarts generations, from fresh small random graphs (seed =
--seed + restart number, counting through every run's restarts); --restarts 1 is one long run, as
before. A run counts as one attempt: it has a hit (or a ready part) if any of its restarts found one.
Each restart grows its graphs when the best score stops improving, and stops at the first
generation that holds a perfect graph (--stop-at exact, the default), or with --stop-at ready only
at one that holds a hit ready to chain (Kayra, 2026-11-30; the score is unchanged), or after its
generations. Writes results/grow-<tag>/hits.json (every hit with its rules,
protocol and settings, and every run's curves) and summary.txt.

At the end, every hit goes through the signal standard (orbgraph/standard.py, Kayra 2026-11-30):
as found, and as its library candidate (output port if it answers by a bounce, scaled to m = 3,
gain k if it puts out k x m), on a system clock of --clock ticks. The result and the part cards are
saved with each hit (hits.json, "standard"), in cards.json / cards.txt and in summary.txt. Nothing
about the search changes; --no-standard skips the check.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import check_parts as CP  # noqa: E402  (tools/check_parts.py)
from orbgraph import evolve as E  # noqa: E402
from orbgraph import fileformat as F  # noqa: E402
from orbgraph import experiments as X  # noqa: E402
from orbgraph import grow as G  # noqa: E402
from orbgraph.sim import BASE_RULE_SETS, can_ever_pass, rule_set  # noqa: E402
from orbgraph.sim import rules as make_rules  # noqa: E402

RULE_SETS = {name: make_rules(*v) for name, v in BASE_RULE_SETS.items()}  # any name works with rule_set(),
# for example no-pushback-spill+leak4-one (a leak, see orbgraph/sim.py)


REAR_NAMES = {0: "sender", -1: "exit", -2: "drain"}


def write_graph(f, g):
    """One line per node: its weights, and its rears and well when the graph has them."""
    for i, row in enumerate(g["weights"]):
        line = f"  node {i}: to nodes {row[:-1]}, to exit {row[-1]}"
        if "rears" in g:
            rears = [REAR_NAMES.get(r, f"node {r - 1}") for r in g["rears"][i]]
            line += f", rears {rears}"
        if "wells" in g and g["wells"][i][0] > 0:
            n, k = g["wells"][i]
            line += f", well {n} orb{'s' if n > 1 else ''} every {k} tick{'s' if k > 1 else ''}"
        if "delays" in g and any(dl != 1 for dl in g["delays"][i]):
            line += f", delays {g['delays'][i]}"
        f.write(line + "\n")


def help_line(h):
    """The label in plain words: what the outside did, and whether the graph also runs on its own wells."""
    s = f"label={h['label']} (orbs fed: {h['outside']['orbs_fed']}, settings edited: {h['outside']['settings_edited']}"
    if "runs_on_wells" in h:
        s += ("; it also runs on its own wells, but the test still feeds its inputs in, so it is not self-sustained"
              if h["runs_on_wells"] else "; it uses no wells")
    return s + ")"


def main(argv=None):
    d = G.DEFAULTS
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", help="comma list from: " + ", ".join(E.TARGETS))
    ap.add_argument("--K", type=int, default=2, help="largest weight")
    ap.add_argument("--rules", default=",".join(RULE_SETS))
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--restarts", type=int, default=4,
                    help="shorter runs per run, each of gens / restarts generations (1 = one long run, as before 2026-11-30)")
    ap.add_argument("--stop-at", choices=["exact", "ready"], default="exact",
                    help="a restart stops at its first exact hit (exact), or only at a hit ready to chain (ready)")
    ap.add_argument("--credit", action="store_true",
                    help="partial credit: exact graphs score 1 + credit-step x the share of the six checks their library "
                         "candidate meets (official scripts); implies --stop-at ready")
    ap.add_argument("--credit-step", type=float, default=d["credit_step"])
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--pop", type=int, default=d["pop"])
    ap.add_argument("--gens", type=int, default=d["gens"])
    ap.add_argument("--start-n", type=int, default=None, help="start size (default: input nodes + 1)")
    ap.add_argument("--max-n", type=int, default=d["max_n"])
    ap.add_argument("--patience", type=int, default=d["patience"])
    ap.add_argument("--p-grow", type=float, default=d["p_grow"])
    ap.add_argument("--levels", type=int, default=d["levels"])
    ap.add_argument("--max-species", type=int, default=d["max_species"])
    ap.add_argument("--pressure", type=float, default=d["pressure"])
    ap.add_argument("--seeds", default="", help="comma list of pieces to start from (orbgraph/pieces.py), e.g. blocker")
    ap.add_argument("--seed-share", type=float, default=d["seed_share"])
    ap.add_argument("--seed-noise", type=int, default=d["seed_noise"])
    ap.add_argument("--immigrants", type=float, default=d["immigrants"], help="share of newcomers per generation")
    ap.add_argument("--gradual", action="store_true", help="the gradual score (orbgraph/evolve.py, GRADUAL)")
    ap.add_argument("--rears", type=float, default=d["rears"],
                    help="chance a child changes one rear (0 = no rears, every pushback goes to its sender)")
    ap.add_argument("--wells", type=float, default=d["wells"],
                    help="chance a child changes one node's well (0 = no wells)")
    ap.add_argument("--well-k", type=int, default=d["well_k"], help="a well pumps at most every this many ticks")
    ap.add_argument("--delays", default="",
                    help="comma list of the edge delays allowed, e.g. 0,1,2 (must hold 1); empty = no delays")
    ap.add_argument("--p-delay", type=float, default=d["p_delay"], help="chance a child changes one edge's delay")
    ap.add_argument("--out", default=None)
    ap.add_argument("--quiet", action="store_true")
    ap.add_argument("--boot", type=int, default=None,
                    help="quiet ticks before every script (default: the protocol's boot, 64; 0 repeats results from before 2026-11-26)")
    ap.add_argument("--not-test", choices=["quiet", "power"], default="quiet",
                    help="NOT's test: quiet (64 quiet ticks, no power; the default since 2026-11-30) or power (the old test)")
    ap.add_argument("--no-standard", action="store_true", help="skip the signal-standard check of the hits")
    ap.add_argument("--clock", type=int, default=12, help="the system clock period P for the standard check")
    ap.add_argument("--standard-fresh", type=int, default=20,
                    help="fresh scripts (on top of official and held-out) for the standard check")
    ap.add_argument("--workers", type=int, default=os.cpu_count(), help="processes for the standard check")
    a = ap.parse_args(argv)
    X.PROTOCOL["not_test"] = a.not_test
    a.boot = E.boot_of(a.boot)
    if a.credit:
        a.stop_at = "ready"
    if a.restarts < 1 or a.gens % a.restarts:
        ap.error(f"--gens ({a.gens}) must split evenly into --restarts ({a.restarts})")

    settings = {"pop": a.pop, "gens": a.gens // a.restarts, "start_n": a.start_n, "max_n": a.max_n, "patience": a.patience,
                "p_grow": a.p_grow, "levels": a.levels, "max_species": a.max_species, "pressure": a.pressure,
                "seeds": [x for x in a.seeds.split(",") if x], "seed_share": a.seed_share, "seed_noise": a.seed_noise,
                "gradual": a.gradual, "immigrants": a.immigrants,
                "rears": a.rears, "wells": a.wells, "well_k": a.well_k, "boot": a.boot,
                "credit_step": a.credit_step}
    if a.delays:  # left out without delays, so settings saved before delays stay the same
        settings.update(delays=[int(x) for x in a.delays.split(",")], p_delay=a.p_delay)
    targets = a.targets.split(",")
    log = None if a.quiet else print
    hits, report = [], []
    t_all = time.time()
    tag = a.out or os.path.join("results", f"grow-{'-'.join(t.replace(' ', '') for t in targets)}-n{a.max_n}k{a.K}")
    os.makedirs(tag, exist_ok=True)
    for target in targets:
        for rname in a.rules.split(","):
            r = rule_set(rname)
            if not can_ever_pass(target, r):
                print(f"skipping {target} on {rname}: impossible on these rules (see results/block-hand/REPORT.md)")
                continue
            found_runs, scored, best, top, runs = 0, 0, [], None, []
            ready = credit = None
            if a.credit:
                def credit(h, r=r, rname=rname):
                    return CP.standard_credit(dict(h, rules=r, rule_set=rname), fresh=a.standard_fresh, P=a.clock)
            elif a.stop_at == "ready":
                def ready(h, r=r, rname=rname):
                    return CP.is_ready(dict(h, rules=r, rule_set=rname), fresh=a.standard_fresh, P=a.clock)
            t0 = time.time()
            for run in range(a.runs):
                run_best, run_hit = 0.0, False
                for k in range(a.restarts):
                    restart = run * a.restarts + k
                    if log:
                        log(f"{target}, K={a.K}, {rname}, run {run}" + (f", restart {k}" if a.restarts > 1 else ""))
                    out = G.grow(target, r, a.K, seed=a.seed + restart, log=log, ready=ready, credit=credit, **settings)
                    scored += out["scored"]
                    run_best = max(run_best, max(out["curves"]["best"]))
                    runs.append({"run": run, "restart": restart, "seed": a.seed + restart, "grew_at": out["grew_at"],
                                 "stopped_at_ready": out["stopped_at_ready"], "ready_asked": out["ready_asked"],
                                 "curves": out["curves"]})
                    if top is None or out["best"]["score"] > top["score"]:
                        top = dict(out["best"], run=run, restart=restart)
                    run_hit |= bool(out["hits"])
                    for h in out["hits"]:
                        h.update(rules=r, rule_set=rname, run=run, restart=restart, seed=a.seed + restart)
                    hits += out["hits"]
                found_runs += run_hit
                best.append(round(run_best, 3))
            el = time.time() - t0
            n_wells = sum(1 for h in hits if h.get("rule_set") == rname and h["target"] == target and h.get("runs_on_wells"))
            report.append({"target": target, "K": a.K, "rules": rname, "runs": a.runs, "restarts": a.restarts,
                           "stop_at": a.stop_at, "credit": a.credit, "runs_with_a_hit": found_runs,
                           "restarts_stopped_at_ready": sum(1 for x in runs if x["stopped_at_ready"]),
                           "hits_running_on_wells": n_wells,
                           "best_per_run": best, "graphs_scored": scored, "seconds": round(el, 1),
                           "us_per_graph": round(el / max(scored, 1) * 1e6, 1), "closest": top, "run_curves": runs})
            print(f"== {target} {rname}: hit in {found_runs}/{a.runs} runs, best {best}, "
                  f"{scored:,} graphs in {el:.0f} s", flush=True)

    n_raw = len(hits)
    hits = CP.merge_duplicates(hits)  # the same graph found by several runs is one hit (found_in_runs)
    if len(hits) < n_raw:
        print(f"{n_raw - len(hits)} duplicate hit(s) across runs merged: {len(hits)} distinct graphs")
    std_lines, std_protocol, per_target = [], None, None
    if hits and not a.no_standard:
        t_std = time.time()
        records, std_protocol = CP.hits_against_standard(hits, os.path.join(tag, "hits.json"), fresh=a.standard_fresh,
                                                         P=a.clock, workers=a.workers)
        for h, rec in zip(hits, records):
            h["standard"] = rec
        std_lines = CP.standard_lines(hits, records)
        per_target = CP.runs_with_ready(hits, records, a.runs)
        std_lines += [f"{t}: {v['runs_with_a_ready_part']} of {v['runs']} runs gave a part ready to chain "
                      f"({v['distinct_hits']} distinct hits)"
                      + (f"; {v['runs_with_a_ready_not_recipe']} of {v['runs']} gave a NOT that passes with the NOT recipe"
                         if "runs_with_a_ready_not_recipe" in v else "") for t, v in per_target.items()]
        print("\n".join(["signal standard (clock %d), %.0f s:" % (a.clock, time.time() - t_std)] + std_lines))
        cards = [c for rec in records for c in (rec.get("as_found"), rec.get("library"), rec.get("not_recipe")) if c]
        with open(os.path.join(tag, "cards.json"), "w") as f:
            json.dump(cards, f, indent=1)
        with open(os.path.join(tag, "cards.txt"), "w") as f:
            f.write("\n".join(CP.card_line(c) for c in cards) + "\n")
    meta = {"search": "grow", "settings": {**vars(a), **G.DEFAULTS, **settings, "gens_per_run": a.gens,
                                         "gens_per_restart": a.gens // a.restarts}, "protocol": dict(X.PROTOCOL, boot=a.boot),
            "held_out": E.HELD_OUT, "standard_protocol": std_protocol,
            "standard_per_target": per_target, "duplicates_merged": n_raw - len(hits), "report": report, "seconds": round(time.time() - t_all, 1)}
    with open(os.path.join(tag, "hits.json"), "w") as f:
        json.dump({"meta": F.stamp(meta), "hits": hits}, f, indent=1)
    with open(os.path.join(tag, "summary.txt"), "w") as f:
        f.write(f"Growing search, {time.strftime('%Y-%m-%d')}: {meta['settings']}\n\n")
        for line in report:
            grew = [rc["grew_at"] for rc in line["run_curves"]]
            line_note = (f" ({line['restarts']} restarts per run, stop at {line['stop_at']}"
                         + (", partial credit" if line.get("credit") else "")
                         + (f", {line['restarts_stopped_at_ready']} restarts stopped at a ready hit"
                            if line["stop_at"] == "ready" else "") + ")")
            f.write(f"{line['target']:12s} {line['rules']:18s} hit in {line['runs_with_a_hit']}/{line['runs']} runs, "
                    f"best scores {line['best_per_run']}, {line['graphs_scored']:,} graphs, {line['seconds']} s "
                    f"({line['us_per_graph']} us/graph){line_note}; grew at generations {grew}\n")
        f.write("\nClosest graph per search where nothing passed (right answers per kind of moment):\n")
        for line in report:
            if line["runs_with_a_hit"]:
                continue
            c = line["closest"]
            f.write(f"\n{line['target']} {line['rules']}: score {c['score']:.3f}, {c['N']} nodes, pulse {c['pulse']}\n")
            for name, (ok, n) in c["groups"].items():
                f.write(f"  {name}: {ok}/{n}\n")
            write_graph(f, c)
        if std_lines:
            f.write(f"\nThe signal standard (clock {a.clock}; library candidate = output port if needed, scaled to "
                    f"m = 3, gain k if seen; cards in cards.txt):\n" + "\n".join(std_lines) + "\n")
        f.write("\nHits (pruned to the smallest weights that still pass):\n")
        for h in hits:
            f.write(f"\n{h['target']} N={h['N']} {h['rule_set']} pulse {h['pulse']} inputs {h['inputs']} "
                    f"official={h['exact_official']} held_out={h['exact_held_out']} boot {h['boot']} "
                    f"(orbs out during it: {h['boot_out']}) {help_line(h)}\n")
            write_graph(f, h)
    print(f"wrote {tag}/")


if __name__ == "__main__":
    main()
