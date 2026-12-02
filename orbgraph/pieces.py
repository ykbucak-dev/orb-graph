"""Small useful pieces that a search can start from (the growing search's `seeds` setting).

A piece is a small hand-made graph: its first `n_in` nodes are its inputs, the others are its
own inner nodes, and the last column is the exit, as everywhere else. `place` copies a piece
into a bigger graph: the piece's inputs go onto some of the graph's input nodes, its inner nodes
onto fresh nodes after the inputs, and its exit onto the graph's exit.

Why (2026-11-26): the growing search never climbs past A AND NOT B's 0.833 "ignore B" trap, but a
hand-built 7-node "B blocks A" graph passes A AND NOT B once idle orbs leak away
(results/block-hand/REPORT.md). Starting some graphs from that piece asks: can the search use a
known part, and can it repair or reuse it when the part is damaged or the target is different?
"""

import numpy as np

# "B blocks A" (tools/hand_block.py has the explanation): answers A, stays silent on A and B.
#                     A  B  X  Q  R  Y  Z  exit
BLOCKER = np.array([[0, 0, 1, 1, 1, 0, 0, 0],   # A
                    [0, 0, 1, 0, 0, 0, 0, 0],   # B
                    [0, 0, 0, 0, 0, 2, 0, 0],   # X
                    [0, 0, 1, 0, 0, 0, 0, 0],   # Q
                    [0, 0, 0, 0, 0, 1, 0, 0],   # R
                    [0, 0, 0, 0, 0, 0, 1, 0],   # Y
                    [0, 0, 0, 0, 0, 0, 0, 2]],  # Z
                   np.int64)

PIECES = {"blocker": {"weights": BLOCKER, "n_in": 2, "pulse": 3}}


def size_with(name, n_in):
    """Nodes a graph with n_in inputs needs to hold this piece."""
    p = PIECES[name]
    return n_in + len(p["weights"]) - p["n_in"]


def place(name, n_in, s, max_n, inputs=None):
    """A padded graph (max_n, max_n + 1) of size s holding the piece and nothing else.
    inputs: which of the graph's input nodes the piece's inputs sit on (default 0, 1, ...)."""
    p = PIECES[name]
    Wp, k = p["weights"], p["n_in"]
    inner = len(Wp) - k
    if s < n_in + inner:
        raise ValueError(f"piece {name!r} needs {n_in + inner} nodes, the graph has {s}")
    where = list(inputs if inputs is not None else range(k)) + list(range(n_in, n_in + inner))
    W = np.zeros((max_n, max_n + 1), np.int64)
    for a, i in enumerate(where):
        for b, j in enumerate(where):
            W[i, j] = Wp[a, b]
        W[i, max_n] = Wp[a, -1]
    return W
