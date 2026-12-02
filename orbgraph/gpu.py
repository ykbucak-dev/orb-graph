"""The evolutionary search's score, run on the graphics card (GPU) with numba.cuda.

Same rules and same scripts as `evolve._score_one`, written again as a GPU kernel: one GPU
thread plays every script for one graph. A graphics card has thousands of small cores, so it
can score thousands of graphs at the same time, but each core is much slower than a CPU core.
It only wins when the population is big enough to keep the cores busy.

What the kernel returns is not the score itself but, for every graph, how many moments it got
right in each group and how many there were (`g_ok`, `g_n`). The score is then worked out on
the CPU from those counts, in exactly the same order of additions and divisions as the CPU
version, so the two give the very same number, not just a close one. `tests/test_gpu.py`
checks that.

Orb counts are kept as 32-bit numbers on the GPU (faster there than 64-bit). That is safe:
orbs are never created inside a graph, so no count can exceed the orbs fed in during one
script (a few hundred at most).

Without a graphics card the tests can still run with numba's CUDA simulator
(set NUMBA_ENABLE_CUDASIM=1): the same kernel, run slowly in plain Python.
"""

import math

import numpy as np
from numba import cuda, int32

THREADS = 128  # GPU threads per block


def _make_kernel(N):
    """The kernel compiled for one graph size (like evolve._make_scorer, N is fixed when it is
    compiled so the per-thread arrays can have a fixed size)."""
    C = N + 1
    # local array sizes must be plain numbers fixed before compiling (CUDA refuses N * C inside)
    NC, NN, NN2, N2 = N * C, N * N, 2 * N * N, 2 * N

    @cuda.jit(device=True, inline=True)
    def tick(M, T, stored, FL, RT, p, inp, pushback, keep):
        # the same steps as fasttest._tick, line for line
        q = 1 - p
        for i in range(N):
            stored[i] += inp[i]
            RT[q * N + i] = 0
            for j in range(N):
                FL[(q * N + i) * N + j] = 0
        for j in range(N):
            arr = RT[p * N + j]
            for i in range(N):
                arr += FL[(p * N + i) * N + j]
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
                        f = FL[(p * N + i) * N + j]
                        if f > 0:
                            back = excess * f // arr
                            RT[q * N + i] += back
                            kept -= back
                    arr = kept
            stored[j] += arr
        out = 0
        for i in range(N):
            if T[i] > 0 and stored[i] >= T[i]:
                for j in range(N):
                    FL[(q * N + i) * N + j] = M[i * C + j]
                out += M[i * C + N]
                stored[i] -= T[i]
                if not pushback and not keep:
                    stored[i] = 0
        return out

    @cuda.jit
    def kernel(Ms, pulses, pushback, keep, use_power, warm, ev, wt, want, grp, n_groups, quiet, window,
               g_ok, g_n):
        g_idx = cuda.grid(1)
        if g_idx >= Ms.shape[0]:
            return
        M = cuda.local.array(NC, int32)
        T = cuda.local.array(N, int32)
        stored = cuda.local.array(N, int32)
        FL = cuda.local.array(NN2, int32)
        RT = cuda.local.array(N2, int32)
        base = cuda.local.array(N, int32)
        x = cuda.local.array(N, int32)
        s0 = cuda.local.array(N, int32)
        f0 = cuda.local.array(NN, int32)
        r0 = cuda.local.array(N, int32)
        m = pulses[g_idx]
        for i in range(N):
            T[i] = 0
            for j in range(C):
                M[i * C + j] = Ms[g_idx, i, j]
                T[i] += M[i * C + j]
            stored[i] = 0
            base[i] = 0
            RT[i] = 0
            for j in range(N):
                FL[i * N + j] = 0
        first = 0
        if use_power:
            base[0] = 1
            first = 1
        p = 0
        for _ in range(warm):
            tick(M, T, stored, FL, RT, p, base, pushback, keep)
            p = 1 - p
        for i in range(N):
            s0[i] = stored[i]
            r0[i] = RT[p * N + i]
            for j in range(N):
                f0[i * N + j] = FL[(p * N + i) * N + j]
        G = n_groups
        for g in range(G):
            g_ok[g_idx, g] = 0
            g_n[g_idx, g] = 0
        for s in range(ev.shape[0]):
            p = 0
            for i in range(N):
                stored[i] = s0[i]
                RT[i] = r0[i]
                for j in range(N):
                    FL[i * N + j] = f0[i * N + j]
            for k in range(ev.shape[1]):
                for i in range(N):
                    x[i] = base[i]
                for sl in range(3):
                    if ev[s, k] & (1 << sl):
                        x[first + sl] += m
                o = tick(M, T, stored, FL, RT, p, x, pushback, keep)
                p = 1 - p
                for _ in range(window - 1):
                    o += tick(M, T, stored, FL, RT, p, base, pushback, keep)
                    p = 1 - p
                on = 1 if o > 0 else 0
                g = grp[s, k]
                g_n[g_idx, g] += 1
                if on == want[s, k]:
                    g_ok[g_idx, g] += 1
                w = 0
                for _ in range(wt[s, k]):
                    w += tick(M, T, stored, FL, RT, p, base, pushback, keep)
                    p = 1 - p
                if quiet and wt[s, k] > 0:
                    g_n[g_idx, G - 1] += 1
                    if w == 0:
                        g_ok[g_idx, G - 1] += 1

    return kernel


_KERNELS = {}
_ON_DEVICE = {}  # the scripts of each packed target, copied to the GPU once


def _kernel(N):
    if N not in _KERNELS:
        _KERNELS[N] = _make_kernel(N)
    return _KERNELS[N]


def _scripts_on_device(pk):
    key = id(pk)
    if key not in _ON_DEVICE:
        _ON_DEVICE[key] = (pk, tuple(cuda.to_device(np.ascontiguousarray(pk[k], np.int32))
                                     for k in ("ev", "wt", "want", "grp")))
    return _ON_DEVICE[key][1]


def available():
    """True if numba can see a CUDA graphics card (or the simulator is on)."""
    try:
        return cuda.is_available()
    except Exception:
        return False


def counts(Ms, pulses, rules, pk):
    """Right answers and moments per group for every graph: two arrays of shape (P, groups)."""
    if rules.get("leak"):
        raise NotImplementedError("the GPU score has no leak yet; use the CPU score")
    if pk.get("gradual"):
        raise NotImplementedError("the GPU score has no gradual score yet; use the CPU score")
    if rules.get("overflow", "share") != "share" or rules.get("inputs", "drop") != "drop" \
            or Ms.shape[2] != Ms.shape[1] + 1:
        raise NotImplementedError("the GPU score has no rears, wells, 'fit' overflow or inlets yet; use the CPU score")
    Ms = np.ascontiguousarray(Ms, np.int32)
    P, N = Ms.shape[0], Ms.shape[1]
    G = len(pk["gwant"])
    ev, wt, want, grp = _scripts_on_device(pk)
    d_M = cuda.to_device(Ms)
    d_p = cuda.to_device(np.ascontiguousarray(pulses, np.int32))
    d_ok = cuda.device_array((P, G), np.int32)
    d_n = cuda.device_array((P, G), np.int32)
    blocks = max(1, math.ceil(P / THREADS))
    _kernel(N)[blocks, THREADS](d_M, d_p, bool(rules["pushback"]), bool(rules["keep_excess"]), bool(pk["power"]),
                                int(pk["warm"]), ev, wt, want, grp, G, bool(pk["quiet"]), int(pk["window"]), d_ok, d_n)
    return d_ok.copy_to_host(), d_n.copy_to_host()


def score_from_counts(g_ok, g_n, gwant):
    """The balanced accuracy, in the same order of operations as evolve._score_one, so the
    result is bit for bit the same as the CPU score."""
    P = g_ok.shape[0]
    a = np.zeros(P)
    na = np.zeros(P, np.int64)
    b = np.zeros(P)
    nb = np.zeros(P, np.int64)
    for g in range(len(gwant)):
        has = g_n[:, g] > 0
        share = np.zeros(P)
        share[has] = g_ok[has, g] / g_n[has, g]
        if gwant[g]:
            a[has] += share[has]
            na[has] += 1
        else:
            b[has] += share[has]
            nb[has] += 1
    a = np.where(na > 0, a / np.maximum(na, 1), 1.0)
    b = np.where(nb > 0, b / np.maximum(nb, 1), 1.0)
    return 0.5 * (a + b)


def score(Ms, pulses, rules, pk):
    """Drop-in replacement for evolve.score, run on the GPU."""
    g_ok, g_n = counts(Ms, pulses, rules, pk)
    return score_from_counts(g_ok, g_n, pk["gwant"])
