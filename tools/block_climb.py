"""Hill-climb towards a one-shot "B blocks A" graph, from an empty graph.

Same three runs as block_search.py (A alone must answer within 12 ticks; A+B and B
alone must stay silent for 36), but instead of listing graphs it changes one weight at a
time and keeps changes that don't make a graded score worse. Restarts many times.

Usage: python tools/block_climb.py RULES N K RESTARTS STEPS
       RULES = pushback | keep | spill
"""
import sys
import time

import numpy as np
from numba import njit, prange

from block_search import run

WINDOW, SILENT = 12, 36


@njit(cache=True)
def score(W, N, pushback, keep):
    T = W.sum(1)
    s0 = np.zeros(N, np.int64)
    best = -1e9
    for m in range(1, 5):
        a = outs(W, N, T, 1, 0, m, WINDOW, pushback, keep, s0)
        ab = outs(W, N, T, 1, 1, m, SILENT, pushback, keep, s0)
        b = outs(W, N, T, 0, 1, m, SILENT, pushback, keep, s0)
        s = (1.0 if a > 0 else 0.0) * 3 + (3.0 if ab == 0 else 1.0 / (1 + ab)) + (2.0 if b == 0 else 1.0 / (1 + b))
        if W[0, N] or W[1, N]:
            s -= 5
        if s > best:
            best = s
    return best


@njit(cache=True)
def outs(W, N, T, a, b, m, ticks, pushback, keep, s0):
    # total orbs out over the run (run() in block_search gives only the first tick)
    stored = s0.copy()
    FL = np.zeros((2, N, N), np.int64)
    RT = np.zeros((2, N), np.int64)
    tot = 0
    p = 0
    for t in range(ticks):
        q = 1 - p
        if t == 0:
            stored[0] += a * m
            stored[1] += b * m
        for i in range(N):
            RT[q, i] = 0
            for j in range(N):
                FL[q, i, j] = 0
        for j in range(N):
            arr = RT[p, j]
            for i in range(N):
                arr += FL[p, i, j]
            if arr == 0:
                continue
            if pushback and T[j] > 0:
                room = T[j] - stored[j]
                if room < 0:
                    room = 0
                if arr >= room:
                    excess = arr - room
                    kept = arr
                    for i in range(N):
                        f = FL[p, i, j]
                        if f > 0:
                            back = excess * f // arr
                            RT[q, i] += back
                            kept -= back
                    arr = kept
            stored[j] += arr
        for i in range(N):
            if T[i] > 0 and stored[i] >= T[i]:
                for j in range(N):
                    FL[q, i, j] = W[i, j]
                tot += W[i, N]
                stored[i] -= T[i]
                if not pushback and not keep:
                    stored[i] = 0
        p = q
    return tot


@njit(parallel=True, cache=True)
def climb(N, K, restarts, steps, pushback, keep, seed):
    found = np.zeros((restarts, N, N + 1), np.int64)
    best = np.zeros(restarts)
    for r in prange(restarts):
        np.random.seed(seed + r)
        W = np.random.randint(0, K + 1, (N, N + 1)).astype(np.int64)
        s = score(W, N, pushback, keep)
        for _ in range(steps):
            i = np.random.randint(0, N)
            j = np.random.randint(0, N + 1)
            old = W[i, j]
            W[i, j] = np.random.randint(0, K + 1)
            s2 = score(W, N, pushback, keep)
            if s2 >= s:
                s = s2
            else:
                W[i, j] = old
            if s >= 8.0:
                break
        found[r] = W
        best[r] = s
    return found, best


if __name__ == "__main__":
    name, N, K, R, S = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    pb, kp = {"pushback": (1, 1), "keep": (0, 1), "spill": (0, 0)}[name]
    t0 = time.time()
    Ws, best = climb(N, K, R, S, pb, kp, 1)
    ok = np.nonzero(best >= 8.0)[0]
    print(f"{name} N={N} K={K}: {len(ok)} of {R} climbs reached a blocker, best {best.max():.2f}, {time.time()-t0:.0f}s")
    for r in ok[:2]:
        print(Ws[r])
