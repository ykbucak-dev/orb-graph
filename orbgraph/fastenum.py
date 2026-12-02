"""Listing graphs fast (compiled with numba), with the meaningful skips.

A graph is kept only if it is the canonical (smallest-code) member of its renaming
family, like graphs.py, and also passes these "meaningful" checks, each of which only
throws away graphs whose behaviour is already covered by smaller graphs:

- some node gives to the exit (otherwise nothing can ever come out);
- the nodes are connected (ignoring edge direction). A graph in two separate pieces
  is two smaller machines side by side: an input reaches only its own piece, and the
  output is just the two pieces' outputs added up;
- at most one node with threshold 0. Such a node never fires and never pushes back:
  it just swallows orbs, like ground. Two of them behave like one with the weights
  added, so a second one adds nothing new (apart from weights above K).

Each check can be switched off, to measure how much it saves.
"""

from itertools import permutations

import numpy as np
from numba import njit, prange



@njit(cache=True)
def _connected(M, N):
    parent = np.arange(N)
    for i in range(N):
        for j in range(N):
            if M[i, j] > 0 or M[j, i] > 0:
                a, b = i, j
                while parent[a] != a:
                    a = parent[a]
                while parent[b] != b:
                    b = parent[b]
                if a != b:
                    parent[a] = b
    r0 = 0
    while parent[r0] != r0:
        r0 = parent[r0]
    for i in range(1, N):
        r = i
        while parent[r] != r:
            r = parent[r]
        if r != r0:
            return False
    return True


@njit(cache=True)
def _is_canonical(M, N, C, perms, inv):
    # The matrix is read row by row as digits. For each renaming, compare its digits with
    # ours from the front; if a renaming is smaller anywhere first, we are not canonical.
    for p in range(perms.shape[0]):
        q = inv[p]
        smaller = False
        for i in range(N):
            decided = False
            for j in range(C):
                jj = q[j] if j < N else j
                d = M[q[i], jj]
                if d != M[i, j]:
                    smaller = d < M[i, j]
                    decided = True
                    break
            if decided:
                break
        if smaller:
            return False
    return True


@njit(cache=True)
def _passes(M, N, C, flags):
    if flags[0]:  # some node gives to the exit
        ok = False
        for i in range(N):
            if M[i, N] > 0:
                ok = True
        if not ok:
            return False
    if flags[2]:  # at most one threshold-0 node
        zeros = 0
        for i in range(N):
            t = 0
            for j in range(C):
                t += M[i, j]
            if t == 0:
                zeros += 1
        if zeros > 1:
            return False
    if flags[1] and not _connected(M, N):
        return False
    return True


@njit(parallel=True, cache=True)
def _scan(N, C, K, prefix_len, perms, inv, flags, count_only, out, out_n):
    L = N * C
    rest = L - prefix_len
    n_prefix = (K + 1) ** prefix_len
    n_rest = (K + 1) ** rest
    counts = np.zeros(n_prefix, np.int64)
    for pi in prange(n_prefix):
        M = np.zeros((N, C), np.int64)
        digits = np.zeros(L, np.int64)
        x = pi * 1
        for k in range(prefix_len - 1, -1, -1):
            digits[k] = x % (K + 1)
            x //= K + 1
        for k in range(L):
            M[k // C, k % C] = digits[k]
        c = 0
        base = pi * n_rest
        for r in range(n_rest):
            if _passes(M, N, C, flags) and (flags[3] == 0 or _is_canonical(M, N, C, perms, inv)):
                if not count_only:
                    out[pi, c] = base + r
                c += 1
            # odometer: add one to the last `rest` digits
            k = L - 1
            while k >= prefix_len:
                v = M[k // C, k % C] + 1
                if v <= K:
                    M[k // C, k % C] = v
                    break
                M[k // C, k % C] = 0
                k -= 1
        counts[pi] = c
    out_n[:] = counts


def scan(N, K, E=1, connected=True, output_edge=True, one_ground=True, canonical=True,
         prefix_len=None, keep=True):
    """Every kept graph code (or only the count, keep=False). Codes read the N x (N+E)
    matrix row by row in base K+1, as in graphs.py."""
    C = N + E
    L = N * C
    if prefix_len is None:
        prefix_len = min(L, max(1, int(np.ceil(np.log(64) / np.log(K + 1)))))
    perms = np.array(list(permutations(range(N)))[1:], dtype=np.int64)
    inv = np.array([np.argsort(p) for p in perms], dtype=np.int64)
    inv_full = np.zeros((len(perms), C), np.int64)
    inv_full[:, :N] = inv
    inv_full[:, N:] = np.arange(N, C)
    flags = np.array([output_edge, connected, one_ground, canonical], dtype=np.int64)
    n_prefix = (K + 1) ** prefix_len
    out_n = np.zeros(n_prefix, np.int64)
    if not keep:
        _scan(N, C, K, prefix_len, perms, inv_full, flags, True, np.zeros((1, 1), np.int64), out_n)
        return int(out_n.sum())
    # first pass counts, second pass fills (keeps memory to what is really kept)
    _scan(N, C, K, prefix_len, perms, inv_full, flags, True, np.zeros((1, 1), np.int64), out_n)
    width = int(out_n.max()) if len(out_n) else 0
    out = np.zeros((n_prefix, max(width, 1)), np.int64)
    _scan(N, C, K, prefix_len, perms, inv_full, flags, False, out, out_n)
    return np.concatenate([out[i, : out_n[i]] for i in range(n_prefix)])
