"""Can B block A at all? A one-shot search, from an empty graph.

For every graph (node 0 = input A, node 1 = input B, last column = exit), and every
pulse size m, three runs from rest:
  A alone : m orbs into A at tick 0       -> must reach the exit within WINDOW ticks
  A and B : m orbs into A and into B      -> must stay silent for SILENT ticks
  B alone : m orbs into B                 -> must stay silent for SILENT ticks
This is far easier than the real script test (no history, no reset needed), so if
nothing passes here, nothing can pass the real A AND NOT B test either.

Usage: python tools/block_search.py N K [sample]
"""
import sys
import time

import numpy as np
from numba import njit, prange

import os
WINDOW = 12
SILENT = int(os.environ.get('SILENT', 36))
PRIME = int(os.environ.get('PRIME', 0))  # 1 = also try every quiet starting state


@njit(cache=True)
def run(W, N, T, a, b, m, ticks, pushback, keep, s0):
    stored = s0.copy()
    FL = np.zeros((2, N, N), np.int64)
    RT = np.zeros((2, N), np.int64)
    first = -1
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
        out = 0
        for i in range(N):
            if T[i] > 0 and stored[i] >= T[i]:
                for j in range(N):
                    FL[q, i, j] = W[i, j]
                out += W[i, N]
                stored[i] -= T[i]
                if not pushback and not keep:
                    stored[i] = 0
        if out > 0 and first < 0:
            first = t
        p = q
    return first


@njit(parallel=True, cache=True)
def search(N, K, codes, pushback, keep, prime, silent):
    C = N * (N + 1)
    hits = np.zeros((len(codes), 4), np.bool_)
    for g in prange(len(codes)):
        W = np.zeros((N, N + 1), np.int64)
        c = codes[g]
        for k in range(C):
            W[k // (N + 1), k % (N + 1)] = c % (K + 1)
            c //= K + 1
        T = W.sum(1)
        if W[0, N] > 0 or W[1, N] > 0:  # an input wired to the exit answers at once
            continue
        # quiet starting states: every node below its threshold, nothing in flight
        nq = 1
        for i in range(N):
            if T[i] > 0:
                nq *= T[i]
        if not prime:
            nq = 1
        s0 = np.zeros(N, np.int64)
        for qs in range(min(nq, 4096)):
            x = qs
            for i in range(N):
                if T[i] > 0 and prime:
                    s0[i] = x % T[i]
                    x //= T[i]
            for m in range(1, 5):
                if hits[g, m - 1]:
                    continue
                fa = run(W, N, T, 1, 0, m, WINDOW, pushback, keep, s0)
                if fa < 0:
                    continue
                if run(W, N, T, 1, 1, m, silent, pushback, keep, s0) >= 0:
                    continue
                if run(W, N, T, 0, 1, m, silent, pushback, keep, s0) >= 0:
                    continue
                hits[g, m - 1] = True
    return hits


def decode(code, N, K):
    W = np.zeros((N, N + 1), np.int64)
    for k in range(N * (N + 1)):
        W[k // (N + 1), k % (N + 1)] = code % (K + 1)
        code //= K + 1
    return W


if __name__ == "__main__":
    N, K = int(sys.argv[1]), int(sys.argv[2])
    total = (K + 1) ** (N * (N + 1))
    if len(sys.argv) > 3:
        codes = np.random.default_rng(0).integers(0, total, int(sys.argv[3]), dtype=np.int64)
    else:
        codes = np.arange(total, dtype=np.int64)
    for name, pb, keep in [("pushback", 1, 1), ("no-pushback-keep", 0, 1), ("no-pushback-spill", 0, 0)]:
        t0 = time.time()
        h = search(N, K, codes, pb, keep, PRIME, SILENT)
        rows = np.nonzero(h.any(1))[0]
        print(f"N={N} K={K} {name}: {len(codes):,} graphs, {len(rows):,} block, {time.time()-t0:.1f}s")
        for r in rows[:3]:
            print("  pulses", (np.nonzero(h[r])[0] + 1).tolist())
            print("  " + str(decode(codes[r], N, K)).replace("\n", "\n  "))
