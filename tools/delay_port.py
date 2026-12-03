"""Edge delays, first measurement (2026-11-30): does a delay-0 edge win back the output port's tick?

    python tools/delay_port.py        # writes results/edge-delays/port.txt and port.json

Every part with an output port (parts/derived.json and parts/not-family.json) is checked twice on
its system clock (its own `clock`, else 12), on the official and held-out scripts: as it is, and
with every edge into the port given delay 0 (all other delays 1). The port then fires in the same
tick as the node feeding it. An answer that reaches the port as a bounce (through a rear) gains
nothing: an echo always takes at least one tick (docs/how-it-works.md "Edge delays").
"""

import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import evolve as E  # noqa: E402
from orbgraph import standard as S  # noqa: E402

OUT = "results/edge-delays"


def port_fed_by_delay0(h):
    """The part with every edge into its port (the last node) given delay 0."""
    W = np.array(h["weights"], np.int64)
    N = W.shape[0]
    D = np.ones((N, N + 1), np.int64)
    D[W[:, N - 1] > 0, N - 1] = 0
    return dict(h, delays=D.tolist())


def main():
    parts = json.load(open("parts/derived.json"))["hits"] + json.load(open("parts/not-family.json"))["hits"]
    parts = [h for h in parts if "output port" in h.get("steps", [])]
    rows = []
    for h in parts:
        P = h.get("clock", 12)
        nt = E.hit_not_test(h) if h["target"] == "NOT" else None
        scripts = E._scripts_for(h["target"], True, None, nt)[0] + E._scripts_for(h["target"], False, None, nt)[0]
        h0 = port_fed_by_delay0(h)
        N = len(h["weights"])
        fed = [i for i in range(N) if h["weights"][i][N - 1] > 0]
        a, b = S.check_part(h, scripts, P=P), S.check_part(h0, scripts, P=P)
        rows.append({"name": h["name"], "clock": P, "edges_into_port": fed,
                     "before": {"meets": a["meets"], "delay": a["delay"], "settle": a["settle_time"]},
                     "after": {"meets": b["meets"], "delay": b["delay"], "settle": b["settle_time"],
                               "failed": [c for c, ok in b["checks"].items() if not ok]}})
    meta = {"rules": "each part's own (pushback+fit+inlet)", "scripts": "official + held-out",
            "change": "every edge into the output port (last node) gets delay 0, every other delay 1"}
    os.makedirs(OUT, exist_ok=True)
    json.dump({"meta": meta, "parts": rows}, open(os.path.join(OUT, "port.json"), "w"), indent=1)
    lines = ["Output ports with a delay-0 edge in (tools/delay_port.py, 2026-11-30)", ""]
    for r in rows:
        bf, af = r["before"], r["after"]
        how = "fed by a bounce only" if not r["edges_into_port"] else f"edges in from {r['edges_into_port']}"
        lines.append(f"{r['name']} (clock {r['clock']}, {how}):")
        lines.append(f"  before: meets {bf['meets']}, delay {bf['delay']}, settle {bf['settle']}")
        lines.append(f"  after:  meets {af['meets']}, delay {af['delay']}, settle {af['settle']}"
                     + (f", fails {', '.join(af['failed'])}" if af["failed"] else ""))
    open(os.path.join(OUT, "port.txt"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
