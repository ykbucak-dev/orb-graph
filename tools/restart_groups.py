"""Count a restarts run in groups, to compare it with one long run per group (Kayra, 2026-11-30).

A growing-search run of R generations can be replaced by g shorter runs of R / g generations each
(restarts, each with its own seed). This tool reads a run_grow.py result made with g x n runs and puts
runs 0..g-1 in group 0, g..2g-1 in group 1, and so on. A group counts as one "attempt": it has a ready
part if any of its runs found a hit whose library candidate is ready to chain (and the same for the NOT
recipe). Duplicates across runs were already merged by run_grow.py (found_in_runs). It reads results
only: the search itself is unchanged.

    python tools/restart_groups.py results/grow-base-rate-restarts 4
"""
import json
import os
import sys


def groups(path, g):
    with open(os.path.join(path, "hits.json")) as f:
        data = json.load(f)
    runs = data["meta"]["settings"]["runs"]
    n = runs // g
    out = {}
    for t in data["meta"]["settings"]["targets"].split(","):
        out[t] = {"groups": n, "ready": set(), "recipe": set(), "hit": set(), "distinct_hits": 0}
    for h in data["hits"]:
        t = out[h["target"]]
        t["distinct_hits"] += 1
        std = h.get("standard") or {}
        for run in h.get("found_in_runs", [h["run"]]):
            t["hit"].add(run // g)
            if std.get("ready_to_chain"):
                t["ready"].add(run // g)
            if std.get("not_recipe_ready"):
                t["recipe"].add(run // g)
    return data["meta"], {k: {"groups": v["groups"], "distinct_hits": v["distinct_hits"],
                              "groups_with_a_hit": len(v["hit"]), "groups_with_a_ready_part": len(v["ready"]),
                              **({"groups_with_a_ready_not_recipe": len(v["recipe"])} if k == "NOT" else {})}
                          for k, v in out.items()}


def main(argv):
    path, g = argv[0], int(argv[1])
    meta, res = groups(path, g)
    s = meta["settings"]
    lines = [f"{path}: {s['runs']} runs of {s['gens']} generations (seed {s['seed']} + run), "
             f"counted as {s['runs'] // g} groups of {g} restarts ({g * s['gens']} generations per group)"]
    for t, v in res.items():
        lines.append(f"{t}: {v['groups_with_a_ready_part']} of {v['groups']} groups gave a part ready to chain "
                     f"({v['groups_with_a_hit']} gave a hit, {v['distinct_hits']} distinct hits)"
                     + (f"; {v['groups_with_a_ready_not_recipe']} of {v['groups']} gave a NOT that passes with the NOT recipe"
                        if "groups_with_a_ready_not_recipe" in v else ""))
    text = "\n".join(lines)
    print(text)
    with open(os.path.join(path, f"groups-of-{g}.json"), "w") as f:
        json.dump({"groups_of": g, "per_target": res, "search": s, "rules": s.get("rules"),
                   "protocol": meta.get("protocol"), "standard_protocol": meta.get("standard_protocol")}, f, indent=1)
    with open(os.path.join(path, f"groups-of-{g}.txt"), "w") as f:
        f.write(text + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
