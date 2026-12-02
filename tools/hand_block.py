"""A hand-built "B blocks A" piece, checked on every rule switch.

Run: python tools/hand_block.py

Nodes: A and B (inputs), X, Q, R, Y, Z. Pulse 3 into each input that fires.

        A --1--> X --2--> Y --1--> Z --2--> exit
        A --1--> Q --1--> X
        A --1--> R --1--> Y
        B --1--> X

How it blocks (spill rules: a node that fires throws away what it still holds):
  A alone: X gets 1 orb from A (tick 1) and 1 from Q (tick 2), so X fires at tick 2.
           Y gets R's orb at tick 2 and X's at tick 3: two separate arrivals, so Y
           fires twice, Z collects 2 and fires into the exit.
  A and B: B's orb reaches X at tick 1 together with A's, so X fires one tick early.
           Now X's batch reaches Y at tick 2, the same tick as R's orb: Y fires once
           and spills the extra orb. Z only collects 1 and stays silent.
  B alone: X gets 1 orb and waits. Silent.

What breaks it on the real test: the orbs left waiting (1 in X, 1 in Z) change how
the next event behaves. The last part shows that if waiting orbs leaked away after a
few quiet ticks (a rule the simulator does NOT have), it passes every script.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from orbgraph import evolve as E  # noqa: E402
from orbgraph import experiments as X  # noqa: E402
from orbgraph import reference as ref  # noqa: E402
from orbgraph.pieces import BLOCKER  # noqa: E402
from orbgraph.sim import Batch, rules  # noqa: E402

W = BLOCKER  # the matrix lives in orbgraph/pieces.py, so the growing search can start from it
PULSE = 3
RULES = {"pushback": rules(True, True), "no-pushback-keep": rules(False, True),
         "no-pushback-spill": rules(False, False)}

def one_shot(W, r, m, ticks=36):
    """Output per tick from an empty graph after one pulse: A alone, A and B, B alone."""
    res = {}
    for name, (a, b) in {"A": (1, 0), "AB": (1, 1), "B": (0, 1)}.items():
        bt = Batch(W, r)
        outs = []
        for t in range(ticks):
            x = np.zeros((1, len(W)), np.int64)
            if t == 0:
                x[0, 0], x[0, 1] = a * m, b * m
            outs.append(int(bt.step(x)[0, 0]))
        res[name] = outs
    return res

def play_with_leak(W, r, m, script, leak):
    """The gate script on the plain reference tick, plus a pretend rule: a node with a
    threshold that has received nothing for `leak` ticks drops its stored orbs to the
    reservoir (leak 0 = off, the real rules)."""
    Wl = W.tolist()
    N = len(Wl)
    T = [sum(row) for row in Wl]
    st = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**9}
    idle = [0] * N

    def tick(inp):
        got = [st["returned"][j] + inp[j] + sum(n for (i, k), n in st["flight"].items() if k == j)
               for j in range(N)]
        out = ref.step(Wl, r, st, inp)[0]
        if leak:
            for j in range(N):
                idle[j] = 0 if got[j] else idle[j] + 1
                if T[j] > 0 and idle[j] >= leak and st["stored"][j] > 0:
                    st["reservoir"] += st["stored"][j]
                    st["stored"][j] = 0
        return out

    right = total = 0
    want = X.GATE_NAMES["A AND NOT B"]
    for ev, wait in script:
        inp = [0] * N
        inp[0] = m if "A" in ev else 0
        inp[1] = m if "B" in ev else 0
        ans = tick(inp) + sum(tick([0] * N) for _ in range(X.SCRIPT["window"] - 1))
        quiet = sum(tick([0] * N) for _ in range(wait))
        total += 1
        right += (ans > 0) == want[ev] and quiet == 0
    return right, total

if __name__ == "__main__":
    pk = E.packed("A AND NOT B")
    for name, r in RULES.items():
        o = one_shot(W, r, PULSE)
        first = {k: (v.index(next(x for x in v if x)) if any(v) else None) for k, v in o.items()}
        print(f"{name}: one pulse from empty, first output tick: A {first['A']}, AB {first['AB']}, B {first['B']}")
        print(f"   official script test: score {E.score_single(W, PULSE, r, pk):.3f} {E.groups(W, PULSE, r, pk)}")
    held = E._scripts_for("A AND NOT B", official=False)[0]
    print("\nPretend leak rule (not in the simulator), spill rules:")
    for leak in (0, 2, 4, 8, 11):
        a = [sum(x) for x in zip(*(play_with_leak(W, RULES["no-pushback-spill"], PULSE, s, leak)
                                   for s in X.PROTOCOL["gate_scripts"]))]
        b = [sum(x) for x in zip(*(play_with_leak(W, RULES["no-pushback-spill"], PULSE, s, leak) for s in held))]
        label = f"after {leak} quiet ticks" if leak else "off (real rules)"
        print(f"   leak {label:>20}: official {a[0]}/{a[1]} events right, held-out {b[0]}/{b[1]}")
