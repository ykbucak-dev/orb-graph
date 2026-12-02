"""Every graph up to N nodes with weights 0..K, without relabelled copies.

A graph is an N x (N + E) weight matrix (see sim.py). Two graphs are the same
machine if one is the other with its nodes renamed (rows and the first N
columns shuffled the same way). Exits keep their names: exit 0 is the output.

We write each matrix as one number in base K + 1 (its digits read row by row)
and keep a matrix only if no renaming of it gives a smaller number. That
smallest number is its "canonical code", so each machine is kept exactly once.
"""

from itertools import permutations

import numpy as np


def count_all(N, K, E=1):
    return (K + 1) ** (N * (N + E))


def decode(codes, N, K, E=1):
    """Codes (array of ints) -> weight matrices (len, N, N + E)."""
    L = N * (N + E)
    codes = np.asarray(codes, dtype=np.int64)
    digits = np.zeros((len(codes), L), dtype=np.int64)
    c = codes.copy()
    for k in range(L - 1, -1, -1):
        digits[:, k] = c % (K + 1)
        c //= K + 1
    return digits.reshape(len(codes), N, N + E)


def encode(W, K):
    W = np.asarray(W, dtype=np.int64)
    flat = W.reshape(len(W), -1)
    code = np.zeros(len(W), dtype=np.int64)
    for k in range(flat.shape[1]):
        code = code * (K + 1) + flat[:, k]
    return code


def relabel(W, perm):
    """Node perm[i] of the new graph is node i of the old one... written the
    simple way: new[p, q] = old[perm^-1 p, perm^-1 q] for node columns."""
    N = W.shape[-2]
    inv = np.argsort(perm)
    cols = list(inv) + list(range(N, W.shape[-1]))
    return W[..., inv, :][..., cols]


def canonical_codes(W, K):
    """Smallest code over all renamings, for each matrix."""
    N = W.shape[-2]
    best = None
    for p in permutations(range(N)):
        c = encode(relabel(W, np.array(p)), K)
        best = c if best is None else np.minimum(best, c)
    return best


def all_canonical(N, K, E=1, chunk=1 << 20):
    """Every machine once: returns (codes, matrices), codes sorted ascending."""
    total = count_all(N, K, E)
    if total > 2 * 10**8:
        raise ValueError(f"{total} matrices is too many to list one by one")
    keep = []
    for start in range(0, total, chunk):
        codes = np.arange(start, min(total, start + chunk), dtype=np.int64)
        W = decode(codes, N, K, E)
        keep.append(codes[canonical_codes(W, K) == codes])
    codes = np.concatenate(keep)
    return codes, decode(codes, N, K, E)
