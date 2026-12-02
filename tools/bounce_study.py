"""A study, not a rule: what if pushback landed where the game's bounce lands?

In Persistent World a pushed-back batch does not go back into its sender. It swings around
the sender and lands in the sender's REAR cell (the cell behind it, opposite the receiver).
The rear takes it like any arrival; if the rear's own explosion pushes it back, it returns
to the sender; a bounce never chains. In orb graph today, pushback goes straight back into
the sender.

This file is a scratch copy of the tick with one extra table, BT, the "rear" of every edge:
  BT[i, j] = -1       : pushback from j lands back in i (today's orb graph rule)
  BT[i, j] = 0..N-1   : it lands in node BT[i, j] as a "bounce" (the game's rule)
  BT[i, j] = N        : it lands in the output exit (counted)
  BT[i, j] = N + 1    : it lands in a drain (back to the reservoir, not counted)
A bounce that the rear pushes back returns to its sender; returned orbs are never pushed
back. With every BT = -1 this is exactly today's pushback rule (checked below).

Nothing here changes orbgraph/. Run: python tools/bounce_study.py [samples]
"""
import os
import sys
import time

import numpy as np
from numba import njit, prange

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from orbgraph import experiments as X  # noqa: E402
from orbgraph import reference as ref  # noqa: E402

GATES = ["AND", "OR", "XOR", "A AND NOT B", "B AND NOT A"]
WANT = np.array([[X.GATE_NAMES[g][e] for e in ("A", "B", "AB")] for g in GATES], np.bool_)


def _pack(scripts, names):
    ev = np.array([[names.index(e) for e, _ in s] for s in scripts], np.int64)
    wt = np.array([[w for _, w in s] for s in scripts], np.int64)
    return ev, wt


GEV, GWT = _pack(X.PROTOCOL["gate_scripts"], ["A", "B", "AB"])
MEV, MWT = _pack(X.PROTOCOL["memory_scripts"], ["S", "R", "Rd"])
WINDOW = X.SCRIPT["window"]


MODE = 0  # 0 = the game's shares (rounded down), 1 = all or nothing, 2 = equal shares, 3-7: see step_mode


@njit(cache=True)
def _send_back(i, j, b, back, N, nRT, nBF):
    """Route `back` orbs of i's fired batch into j to i's rear b. Returns orbs for the exit."""
    if b < 0:
        nRT[i] += back
    elif b < N:
        nBF[i, b] += back
    elif b == N:
        return back
    return 0


@njit(cache=True)
def step_mode(W, BT, T, N, st, FL, BF, RT, nFL, nBF, nRT, inp, mode):
    """One tick. st stored, FL[i,j] fired batch i->j landing now, BF[i,j] bounce from
    sender i landing on j now, RT returned (always taken, never sent back).
    mode 0: room = T - stored; if arrivals fill it, each batch gets back
            floor(excess x batch / all arrivals), to the sender's rear (the game's rule).
    mode 1: all or nothing: if all arrivals fit the room they all go in; otherwise every
            fired or bounced batch goes back whole (fired -> sender's rear, bounce -> sender).
    mode 2: equal shares: every batch gives 1 orb per round, all at once, until the room is
            filled (the last round may go past it; that extra is kept). The rest of each
            batch goes back (fired -> sender's rear, bounce -> sender).
    Modes 3 to 7 (2026-11-26) treat every batch as a whole packet; equal packets share one fate:
    mode 3: heavy first: sizes from the biggest down go in while they fit; the first size that
            doesn't fit and every smaller one go back (the big packet jams the door).
    mode 4: light first: the same from the smallest size up.
    mode 5: misfits bounce, heavy first among the rest (Kayra's rule, now the official
            overflow "fit" in orbgraph/sim.py): sizes from the biggest down; a size that
            doesn't fit goes back and the next smaller size still gets its turn.
    mode 6: mode 3, but the first size that doesn't fit, if it is a single packet, squeezes in
            to fill the room (the game's valve); the rest goes back.
    mode 7: mode 3, with that squeeze only for a packet that arrives alone.
    Returns the orbs reaching the output exit this tick."""
    out = 0
    for i in range(N):
        st[i] += inp[i]
        nRT[i] = 0
        for j in range(N):
            nFL[i, j] = 0
            nBF[i, j] = 0
    for j in range(N):
        ret = RT[j]
        arr = ret
        for i in range(N):
            arr += FL[i, j] + BF[i, j]
        if arr == 0:
            continue
        if T[j] > 0:
            room = T[j] - st[j]
            if room < 0:
                room = 0
            if mode == 0:
                if arr >= room:
                    excess = arr - room
                    kept = arr
                    for i in range(N):
                        f = FL[i, j]
                        if f > 0:
                            back = excess * f // arr
                            if back > 0:
                                kept -= back
                                out += _send_back(i, j, BT[i, j], back, N, nRT, nBF)
                        f = BF[i, j]
                        if f > 0:
                            back = excess * f // arr
                            if back > 0:
                                kept -= back
                                nRT[i] += back
                    arr = kept
            else:
                if arr > room and arr > ret:
                    k = 0  # orbs taken from each batch
                    if mode == 2:
                        left = room - ret
                        taken = 0
                        while taken < left:
                            more = 0
                            for i in range(N):
                                if FL[i, j] > k:
                                    more += 1
                                if BF[i, j] > k:
                                    more += 1
                            if more == 0:
                                break
                            k += 1
                            taken += more
                    adm = np.zeros(64, np.bool_)
                    psize = -1
                    ptake = 0
                    if mode >= 3:
                        mx = 0
                        for i in range(N):
                            if FL[i, j] > mx:
                                mx = FL[i, j]
                            if BF[i, j] > mx:
                                mx = BF[i, j]
                        left = room - ret
                        nb = 0
                        for i in range(N):
                            if FL[i, j] > 0:
                                nb += 1
                            if BF[i, j] > 0:
                                nb += 1
                        for q in range(1, mx + 1):
                            s = mx + 1 - q if (mode == 3 or mode == 5) else q
                            c = 0
                            for i in range(N):
                                if FL[i, j] == s:
                                    c += 1
                                if BF[i, j] == s:
                                    c += 1
                            if c == 0:
                                continue
                            if s * c <= left:
                                adm[s] = True
                                left -= s * c
                            elif mode != 5:
                                if c == 1 and (mode == 6 or (mode == 7 and nb == 1)):
                                    psize = s
                                    ptake = left
                                break
                        k = 1 << 40
                    kept = ret
                    for i in range(N):
                        f = FL[i, j]
                        if f > 0:
                            take = f if f < k else k
                            if mode >= 3 and not adm[f]:
                                take = ptake if f == psize else 0
                            kept += take
                            if f > take:
                                out += _send_back(i, j, BT[i, j], f - take, N, nRT, nBF)
                        f = BF[i, j]
                        if f > 0:
                            take = f if f < k else k
                            if mode >= 3 and not adm[f]:
                                take = ptake if f == psize else 0
                            kept += take
                            if f > take:
                                nRT[i] += f - take
                    arr = kept
        st[j] += arr
    for i in range(N):
        if T[i] > 0 and st[i] >= T[i]:
            for j in range(N):
                nFL[i, j] = W[i, j]
            out += W[i, N]
            st[i] -= T[i]
    return out


@njit(cache=True)
def step(W, BT, T, N, st, FL, BF, RT, nFL, nBF, nRT, inp):
    return step_mode(W, BT, T, N, st, FL, BF, RT, nFL, nBF, nRT, inp, 0)


@njit(cache=True)
def play(W, BT, N, slots, m, ev, wt, kind, mode=0):
    """Play every script; kind 0 = gate (returns a bitmask of GATES passed),
    kind 1 = memory (returns 1 if it passes)."""
    T = np.zeros(N, np.int64)
    for i in range(N):
        for j in range(N + 1):
            T[i] += W[i, j]
    ok = 31 if kind == 0 else 1
    for s in range(ev.shape[0]):
        st = np.zeros(N, np.int64)
        A = [np.zeros((N, N), np.int64) for _ in range(4)]
        FL, BF, nFL, nBF = A[0], A[1], A[2], A[3]
        RT = np.zeros(N, np.int64)
        nRT = np.zeros(N, np.int64)
        inp = np.zeros(N, np.int64)
        zero = np.zeros(N, np.int64)
        bit = 0
        for k in range(ev.shape[1]):
            e = ev[s, k]
            inp[:] = 0
            if kind == 0:
                if e == 0 or e == 2:
                    inp[slots[0]] += m
                if e == 1 or e == 2:
                    inp[slots[1]] += m
            else:
                inp[slots[e]] += m
            ans = 0
            for t in range(WINDOW + wt[s, k]):
                o = step_mode(W, BT, T, N, st, FL, BF, RT, nFL, nBF, nRT, inp if t == 0 else zero, mode)
                FL, nFL = nFL, FL
                BF, nBF = nBF, BF
                RT, nRT = nRT, RT
                if t < WINDOW:
                    ans += o
                elif o > 0:
                    return 0  # spoke during a wait
            on = ans > 0
            if kind == 0:
                for g in range(5):
                    if on != WANT[g, e]:
                        ok &= ~(1 << g)
            else:
                if e == 0:
                    bit = 1
                elif e == 1:
                    bit = 0
                if on != (e == 2 and bit == 1):
                    return 0
            if ok == 0:
                return 0
    return ok


@njit(cache=True)
def rand_graph(N, K, p_bounce, rng_seed):
    np.random.seed(rng_seed)
    W = np.zeros((N, N + 1), np.int64)
    for i in range(N):
        for j in range(N + 1):
            if np.random.random() < 0.45:
                W[i, j] = np.random.randint(1, K + 1)
    BT = -np.ones((N, N), np.int64)
    for i in range(N):
        for j in range(N):
            if W[i, j] > 0 and np.random.random() < p_bounce:
                BT[i, j] = np.random.randint(0, N + 2)  # a node, the exit, or a drain
    return W, BT


@njit(parallel=True, cache=True)
def search(N, K, n, p_bounce, seed0, kind, mode=0):
    """Random graphs; for each, every input choice and pulse 1..4. Returns per sample
    the best mask found (gates) or 1 (memory)."""
    res = np.zeros(n, np.int64)
    for r in prange(n):
        W, BT = rand_graph(N, K, p_bounce, seed0 + r)
        best = 0
        for m in range(1, 5):
            if kind == 0:
                for a in range(N):
                    for b in range(N):
                        if a != b:
                            sl = np.array([a, b, 0])
                            best |= play(W, BT, N, sl, m, GEV, GWT, 0, mode)
            else:
                for a in range(N):
                    for b in range(N):
                        for c in range(N):
                            if a != b and b != c and a != c:
                                sl = np.array([a, b, c])
                                best |= play(W, BT, N, sl, m, MEV, MWT, 1, mode)
        res[r] = best
    return res


def check_matches_reference():
    """With every BT = -1 the study tick is today's pushback rule, tick for tick."""
    rng = np.random.default_rng(1)
    for _ in range(300):
        N = int(rng.integers(2, 6))
        W = rng.integers(0, 3, (N, N + 1)) * (rng.random((N, N + 1)) < 0.5)
        BT = -np.ones((N, N), np.int64)
        T = W.sum(1)
        st = np.zeros(N, np.int64)
        FL, BF, nFL, nBF = (np.zeros((N, N), np.int64) for _ in range(4))
        RT, nRT = np.zeros(N, np.int64), np.zeros(N, np.int64)
        rs = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**6}
        rules = {"pushback": True, "keep_excess": True}
        for t in range(60):
            inp = rng.integers(0, 3, N) * (rng.random(N) < 0.2)
            o = step(W, BT, T, N, st, FL, BF, RT, nFL, nBF, nRT, inp)
            FL, nFL, BF, nBF, RT, nRT = nFL, FL, nBF, BF, nRT, RT
            o2 = ref.step(W.tolist(), rules, rs, inp.tolist())[0]
            assert o == o2 and st.tolist() == rs["stored"], (W, t)
    print("BT = -1 everywhere matches today's pushback rule: 300 random graphs x 60 ticks")


def hand_and():
    """The game's 1x3 AND gate as a graph: XA -> G <- XB, G -> drain. The rear of
    XB -> G is the exit (the game's Q); the rear of XA -> G is a drain."""
    #             XA XB G  exit
    W = np.array([[0, 0, 2, 0],
                  [0, 0, 2, 0],
                  [0, 0, 0, 0]], np.int64)
    # G needs to fire somewhere uncounted: give it a 4th node that is a pure drain (threshold 0)
    W = np.array([[0, 0, 2, 0, 0],
                  [0, 0, 2, 0, 0],
                  [0, 0, 0, 2, 0],
                  [0, 0, 0, 0, 0]], np.int64)
    N = 4
    for name, bt_xb in (("game bounce (rear of XB = exit)", N), ("today's rule (back into XB)", -1)):
        BT = -np.ones((N, N), np.int64)
        BT[0, 2] = N + 1
        BT[1, 2] = bt_xb
        mask = play(W, BT, N, np.array([0, 1, 0]), 2, GEV, GWT, 0)
        print(f"  AND gate, {name}: passes {[g for k, g in enumerate(GATES) if mask >> k & 1] or 'nothing'}")


def compare_modes(n, modes, kinds=(0,)):
    """The overflow comparison (2026-11-26): the same random sample as the study (N = 3, 4, 5,
    weights up to 2, 60% of edges get a random rear, every input choice and pulse 1 to 4),
    n gate graphs (and n // 4 memory graphs with kind 1) per size, for each mode."""
    for mode in modes:
        tot = {}
        t0 = time.time()
        for kind in kinds:
            for N in (3, 4, 5):
                nn = n if kind == 0 else n // 4
                res = search(N, 2, nn, 0.6, 7_000_000 * N + 2000 + 6, kind, mode)
                if kind == 0:
                    for k, g in enumerate(GATES):
                        tot[g] = tot.get(g, 0) + int(((res >> k) & 1).sum())
                else:
                    tot["memory"] = tot.get("memory", 0) + int(res.sum())
        keep = [g for g in ("AND", "XOR", "A AND NOT B", "memory") if g in tot]
        print(f"mode {mode}: {dict((g, tot[g]) for g in keep)} ({time.time() - t0:.0f} s)", flush=True)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "modes":
    # python tools/bounce_study.py modes 200000 3,5 [memory]
    compare_modes(int(sys.argv[2]), [int(m) for m in sys.argv[3].split(",")],
                  (0, 1) if "memory" in sys.argv[4:] else (0,))
    sys.exit()

if __name__ == "__main__":
    check_matches_reference()
    hand_and()
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 200_000
    for kind, label in ((0, "gates"), (1, "memory")):
        for N, K in ((3, 2), (4, 2), (5, 2)):
            for p in (0.0, 0.6):
                t0 = time.time()
                nn = n if kind == 0 else n // 4
                res = search(N, K, nn, p, 7_000_000 * N + 1000 * K + int(p * 10), kind)
                if kind == 0:
                    counts = {g: int(((res >> k) & 1).sum()) for k, g in enumerate(GATES)}
                else:
                    counts = {"memory": int(res.sum())}
                rule = "today (back to sender)" if p == 0 else "game bounce (rears)"
                print(f"{label} N={N} K={K} {rule}: {nn} graphs, {time.time() - t0:.0f}s -> {counts}")
