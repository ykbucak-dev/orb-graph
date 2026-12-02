"""Turn a Persistent World machine (a grid of cells) into an orb graph with "rears", and run it.

Every cell with gives becomes a node; a give towards a neighbour cell becomes an edge with that
weight; the rear of that edge (where pushback lands in the game) is the cell on the opposite side
of the sender. Off the box: the named output becomes the exit, everything else a drain.
A study only (see tools/bounce_study.py); nothing in orbgraph/ changes.

Run: python tools/bounce_grid.py
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from bounce_study import step_mode  # noqa: E402

MODE = [0]  # which pushback rule play() uses (see bounce_study.step_mode)
from orbgraph import experiments as X  # noqa: E402

# grid cells are "udlr" gives (up, down, left, right), as in the game's tools/discover files
DIRS = {"u": (-1, 0), "d": (1, 0), "l": (0, -1), "r": (0, 1)}
ORDER = "udlr"
OPP = {"u": "d", "d": "u", "l": "r", "r": "l"}


def to_graph(grid, output):
    """grid: list of rows of cell strings ('.' = empty). output: ((row, col), dir) of the exit.
    Returns W (N x N+1), BT (N x N), names {(r, c): node}. A drain node is added last."""
    rows = [r.split() for r in grid]
    cells = {(r, c): s for r, row in enumerate(rows) for c, s in enumerate(row) if s != "."}
    names = {rc: k for k, rc in enumerate(sorted(cells))}
    N = len(names) + 1  # + one drain node (threshold 0) for orbs fired off the box
    drain = N - 1
    W = np.zeros((N, N + 1), np.int64)
    BT = -np.ones((N, N), np.int64)

    def target(rc, d):
        nb = (rc[0] + DIRS[d][0], rc[1] + DIRS[d][1])
        if nb in names:
            return names[nb]
        if (rc, d) == output:
            return N  # the exit
        return drain

    for rc, s in cells.items():
        i = names[rc]
        for k, d in enumerate(ORDER):
            g = int(s[k])
            if g:
                j = target(rc, d)
                if j == N:
                    W[i, N] += g
                else:
                    W[i, j] += g
                    rear = target(rc, OPP[d])
                    BT[i, j] = N + 1 if rear == drain else rear
    return W, BT, names


def play(W, BT, inputs, pulses, script, window=X.SCRIPT["window"]):
    """Play a script; inputs/pulses: event name -> list of (node, orbs). Returns per event
    (orbs out in its window, orbs out during its wait)."""
    N = len(W)
    T = W.sum(1)
    st = np.zeros(N, np.int64)
    FL, BF, nFL, nBF = (np.zeros((N, N), np.int64) for _ in range(4))
    RT, nRT = np.zeros(N, np.int64), np.zeros(N, np.int64)
    zero = np.zeros(N, np.int64)
    res = []
    for ev, wait in script:
        inp = np.zeros(N, np.int64)
        for node, m in inputs[ev]:
            inp[node] += m
        ans = quiet = 0
        for t in range(window + wait):
            o = step_mode(W, BT, T, N, st, FL, BF, RT, nFL, nBF, nRT, inp if t == 0 else zero, MODE[0])
            FL, nFL, BF, nBF, RT, nRT = nFL, FL, nBF, BF, nRT, RT
            if t < window:
                ans += o
            else:
                quiet += o
        res.append((ans, quiet))
    return res


# The game's 5x5 one-bit memory (tools/discover/memory-hand.js, MEM5), cells as up/down/left/right.
MEM5 = [
    ".    0200 0021 0100 .   ",
    ".    0200 0000 0100 0010",
    "0000 0002 0200 0010 1000",
    ".    0000 0020 1000 1210",
    ".    .    2000 0020 0020",
]
# The game's 1x3 AND gate (tools/discover/and-hand.js): XA fires 2 right, XB 2 left, G 2 down.
AND3 = ["0002 0200 0020"]


def grade_memory(W, BT, names, rear_rule=True):
    S, R, Rd = names[(0, 2)], names[(0, 1)], names[(3, 4)]
    inputs = {"S": [(S, 3)], "R": [(R, 2)], "Rd": [(Rd, 4)]}
    if not rear_rule:
        BT = -np.ones_like(BT)
    right = total = stray = 0
    scripts = X.PROTOCOL["memory_scripts"] + X._make_scripts(["S", "R", "Rd"], 200, 14, 24, 99, X._memory_ok)
    for script in scripts:
        bit = 0
        for (ev, _), (ans, quiet) in zip(script, play(W, BT, inputs, None, script)):
            bit = 1 if ev == "S" else 0 if ev == "R" else bit
            want = ev == "Rd" and bit == 1
            total += 1
            right += (ans > 0) == want and (ev != "Rd" or ans <= 1)
            stray += quiet > 0
    return right, total, stray


def grade_and(W, BT, names, rear_rule=True):
    A, B = names[(0, 0)], names[(0, 2)]
    inputs = {"A": [(A, 2)], "B": [(B, 2)], "AB": [(A, 2), (B, 2)]}
    if not rear_rule:
        BT = -np.ones_like(BT)
    right = total = stray = 0
    scripts = X.PROTOCOL["gate_scripts"] + X._make_scripts(["A", "B", "AB"], 200, 14, 24, 98,
                                                          lambda e: min(e.count(k) for k in ("A", "B", "AB")) >= 3)
    for script in scripts:
        for (ev, _), (ans, quiet) in zip(script, play(W, BT, inputs, None, script)):
            total += 1
            right += (ans > 0) == (ev == "AB")
            stray += quiet > 0
    return right, total, stray


if __name__ == "__main__":
    W, BT, names = to_graph(AND3, (((0, 2), "r")))  # Q = XB's back (its right side)
    print("AND gate from the game, as a graph:", len(W) - 1, "nodes + a drain")
    print("  W =", W.tolist(), "\n  rears =", BT.tolist())
    for rr in (True, False):
        r, t, s = grade_and(W, BT, names, rr)
        print(f"  {'pushback to the rear  ' if rr else 'pushback to the sender'}: {r}/{t} answers right, {s} stray outputs in waits")
    W, BT, names = to_graph(MEM5, ((4, 2), "d"))  # Q = T's down side
    print("Memory from the game, as a graph:", len(W) - 1, "nodes + a drain,",
          int((W[:, :-1] > 0).sum()), "edges")
    for rr in (True, False):
        r, t, s = grade_memory(W, BT, names, rr)
        print(f"  {'pushback to the rear  ' if rr else 'pushback to the sender'}: {r}/{t} answers right, {s} stray outputs in waits")


def anotb():
    """The 4-node A AND NOT B the sample search found (results/bounce-study/REPORT.md)."""
    #             A  Bn G  Y  exit
    W = np.array([[0, 1, 1, 2, 0], [0, 0, 2, 0, 0], [0, 0, 0, 0, 0], [0, 2, 0, 0, 0]], np.int64)
    N = 4
    inputs = {"A": [(0, 4)], "B": [(1, 4)], "AB": [(0, 4), (1, 4)]}
    scripts = X.PROTOCOL["gate_scripts"] + X._make_scripts(["A", "B", "AB"], 300, 14, 24, 97,
                                                          lambda e: min(e.count(k) for k in ("A", "B", "AB")) >= 3)
    print("A AND NOT B found by the sample search, 4 nodes:")
    for label, rear_a, rear_y in (("pushback to the rear  ", 2, N), ("pushback to the sender", -1, -1)):
        BT = -np.ones((N, N), np.int64)
        BT[0, 1], BT[3, 1] = rear_a, rear_y  # A -> Bn lands in the ground node, Y -> Bn in the exit
        ok = tot = stray = 0
        for s in scripts:
            for (ev, _), (a, q) in zip(s, play(W, BT, inputs, None, s)):
                tot += 1
                ok += (a > 0) == (ev == "A")
                stray += q > 0
        print(f"  {label}: {ok}/{tot} answers right, {stray} stray outputs in waits")


if __name__ == "__main__":
    anotb()
