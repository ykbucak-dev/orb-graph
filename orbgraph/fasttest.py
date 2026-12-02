"""Gates, NOT and memory tests, compiled with numba, one graph at a time.

Same rules as sim.py and same scripts as experiments.py, but each test stops the moment
a machine gives a wrong answer. Most graphs are wrong within the first event or two, so
this does far less work than running every graph to the end in a numpy batch.
`tests/test_fast.py` checks it finds exactly the same machines as experiments.py.

Row-level skip ("reach", on by default): a test is skipped when some node can't be
reached from the test's input nodes (it would never receive an orb, so the graph acts
exactly like a smaller one), or when an input goes into a node with threshold 0 (that
input would do nothing at all).
"""

from itertools import permutations

import numpy as np
from numba import njit, prange

from . import experiments as X
from .sim import join_graph, keep_code, push_code

GATE, NOT, MEMORY = 0, 1, 2
KIND_NAMES = ["gate", "not", "memory"]
GATE_LABELS = list(X.GATE_NAMES)


def graph_of(h):
    """A part file (or hit) as the array the compiled tick reads, refusing a part with more than one
    exit with a clear error (Kayra, 2026-11-30): fasttest reads exit 0 only, so it must never count
    several exits as one. Counted from the weights (N x (N + E)), so it is exact even where a
    several-exit array has the same width as a one-exit form (for example E = N + 1, weights only)."""
    N = len(h["weights"])
    E = len(h["weights"][0]) - N
    if E != 1:
        raise ValueError(f"fasttest takes parts with one exit only; this one has {E} exits "
                         "(check it with tools/check_parts.py, which handles several)")
    W = np.array(h["weights"], np.int64)
    R = np.array(h["rears"], np.int64) if "rears" in h else None
    wells = np.array(h["wells"], np.int64) if "wells" in h else None
    D = np.array(h["delays"], np.int64) if "delays" in h else None
    return np.ascontiguousarray(join_graph(W, R, wells, D))


@njit(cache=True)
def _send_back(M, N, i, j, n, BF, RT, q):
    """n orbs of i's batch pushed back from j go to i's rear (sim.py): back into i, onto a
    node as a bounce, into the exit, or into a drain. The rears are M's extra columns
    M[i, N + 1 + j] when M has them, else every rear is the sender. Returns orbs for the exit."""
    r = M[i, N + 1 + j] if M.shape[1] >= 2 * N + 1 else 0
    if r == 0:
        RT[q, i] += n
    elif r > 0:
        BF[q, i, r - 1] += n
    elif r == -1:
        return n
    return 0


@njit(cache=True)
def _tick(M, N, T, stored, Q, FL, BF, RT, p, inp, push, code, t):
    """One tick in place. FL[p], BF[p], RT[p] are this tick's arrivals (flights, bounces and
    returned orbs); FL[1-p], BF[1-p], RT[1-p] receive the next tick's. Returns the orbs reaching
    exit 0. (Two buffers flipped by p, so nothing is allocated or swapped while running.)
    push = sim.push_code(rules): low two bits 0 no pushback, 1 shares, 2 fit; + 4 = inputs land
    as inlet packets. code = sim.keep_code(rules): keep_excess and the leak; Q holds the quiet
    counts. t = the tick number since the run started (wells pump on it).
    M is the graph in sim.split_graph's form: weights, then rears (if any), then wells (if any),
    with ONE exit: N + 1, 2N + 1 or 2N + 3 columns. Any other width is refused (a graph with several
    exits would be misread: exit 1 taken for a rear, or simply lost), never counted as one exit.
    Give a part file through graph_of(h), which counts its exits exactly.
    A graph with edge delays (3N + 4 columns) goes to _tick_delays instead (kept apart so this, the
    search's busiest function, stays as fast as before: one branch more measured about 10% slower)."""
    C = M.shape[1]
    if C != N + 1 and C != 2 * N + 1 and C != 2 * N + 3:
        raise ValueError("fasttest reads graphs with one exit only (N + 1, 2N + 1 or 2N + 3 columns); "
                         "use sim.Batch or reference.step for a graph with several exits, "
                         "and _tick_delays for a graph with edge delays")
    keep = code & 1
    one = (code >> 1) & 1
    leak = code >> 2
    inlet = push >> 2
    push = push & 3
    has_wells = M.shape[1] == 2 * N + 3
    q = 1 - p
    out = 0
    for i in range(N):
        if leak:
            Q[i] = 0 if inp[i] > 0 else Q[i] + 1
        if not inlet:
            stored[i] += inp[i]
        RT[q, i] = 0
        for j in range(N):
            FL[q, i, j] = 0
            BF[q, i, j] = 0
    for j in range(N):
        # packets from outside: the inlet input (inlet rule only) and the well's pump
        ex1 = inp[j] if inlet else 0
        ex2 = 0
        if has_wells:
            wn = M[j, 2 * N + 1]
            wk = M[j, 2 * N + 2]
            if wn > 0 and wk > 0 and (t + 1) % wk == 0:
                ex2 = wn
                if leak:
                    Q[j] = 0
        ret = RT[p, j]
        arr = ret + ex1 + ex2
        for i in range(N):
            arr += FL[p, i, j] + BF[p, i, j]
        if arr == 0:
            continue
        if leak:
            Q[j] = 0
        if push and T[j] > 0:
            room = T[j] - stored[j]
            if room < 0:
                room = 0
            if push == 1:
                if arr >= room:
                    excess = arr - room
                    kept = arr
                    for i in range(N):
                        f = FL[p, i, j]
                        if f > 0:
                            back = excess * f // arr
                            if back > 0:
                                kept -= back
                                out += _send_back(M, N, i, j, back, BF, RT, q)
                        f = BF[p, i, j]
                        if f > 0:
                            back = excess * f // arr
                            RT[q, i] += back
                            kept -= back
                    kept -= excess * ex1 // arr + excess * ex2 // arr  # back to the reservoir
                    arr = kept
            elif arr > room and arr > ret:
                # fit: whole packets, biggest size first; a size goes in only if all its packets fit
                left = room - ret
                kept = ret
                size = ex1 if ex1 > ex2 else ex2
                for i in range(N):
                    if FL[p, i, j] > size:
                        size = FL[p, i, j]
                    if BF[p, i, j] > size:
                        size = BF[p, i, j]
                while size > 0:
                    n = 0
                    nxt = 0
                    if ex1 == size:
                        n += 1
                    elif nxt < ex1 < size:
                        nxt = ex1
                    if ex2 == size:
                        n += 1
                    elif nxt < ex2 < size:
                        nxt = ex2
                    for i in range(N):
                        f = FL[p, i, j]
                        if f == size:
                            n += 1
                        elif nxt < f < size:
                            nxt = f
                        f = BF[p, i, j]
                        if f == size:
                            n += 1
                        elif nxt < f < size:
                            nxt = f
                    if size * n <= left:
                        left -= size * n
                        kept += size * n
                    else:  # all of this size go back; outside packets go back to the reservoir
                        for i in range(N):
                            if FL[p, i, j] == size:
                                out += _send_back(M, N, i, j, size, BF, RT, q)
                            if BF[p, i, j] == size:
                                RT[q, i] += size
                    size = nxt
                arr = kept
        stored[j] += arr
    for i in range(N):
        if T[i] > 0 and stored[i] >= T[i]:
            for j in range(N):
                FL[q, i, j] = M[i, j]
            out += M[i, N]
            stored[i] -= T[i]
            if not push and not keep:
                stored[i] = 0
            if leak:
                Q[i] = 0
    if leak:
        # Q went up by one at the start for everyone; arrivals and firing set it back to 0
        for i in range(N):
            if T[i] > 0 and stored[i] > 0 and Q[i] >= leak:
                if one:
                    stored[i] -= 1
                    Q[i] = 0
                else:
                    stored[i] = 0
    return out


@njit(cache=True)
def _back_d(M, N, i, j, n, BF, RT, p, L):
    """_send_back with edge delays: the echo travels max(d, 1) ticks to i's rear. Into the exit it
    counts one tick sooner, like an exit edge (at once for delay 0 and 1); a drain is not tracked
    here (the compiled tick keeps no reservoir)."""
    r = M[i, N + 1 + j]
    d = M[i, 2 * N + 3 + j]
    e = d if d > 1 else 1
    s = (p + e) % L
    if r == 0:
        RT[s, i] += n
    elif r > 0:
        BF[s, i, r - 1] += n
    elif r == -1:
        if e == 1:
            return n
        RT[(p + e - 1) % L, N] += n
    return 0


@njit(cache=True)
def _land_d(M, N, T, stored, j, F, Bv, ret, ex1, ex2, push, BF, RT, p, L):
    """Packets landing on node j with edge delays: F[i] fired batches and Bv[i] bounces from each
    sender i, ret returned orbs, ex1 and ex2 the inlet and well packets. The same landing rules as
    _tick. Adds what j keeps to stored[j]; returns the orbs that went to the exit."""
    q = (p + 1) % L
    out = 0
    arr = ret + ex1 + ex2
    for i in range(N):
        arr += F[i] + Bv[i]
    if push and T[j] > 0:
        room = T[j] - stored[j]
        if room < 0:
            room = 0
        if push == 1:
            if arr >= room:
                excess = arr - room
                kept = arr
                for i in range(N):
                    if F[i] > 0:
                        back = excess * F[i] // arr
                        if back > 0:
                            kept -= back
                            out += _back_d(M, N, i, j, back, BF, RT, p, L)
                    if Bv[i] > 0:
                        back = excess * Bv[i] // arr
                        RT[q, i] += back
                        kept -= back
                kept -= excess * ex1 // arr + excess * ex2 // arr
                arr = kept
        elif arr > room and arr > ret:
            left = room - ret
            kept = ret
            size = ex1 if ex1 > ex2 else ex2
            for i in range(N):
                if F[i] > size:
                    size = F[i]
                if Bv[i] > size:
                    size = Bv[i]
            while size > 0:
                n = 0
                nxt = 0
                if ex1 == size:
                    n += 1
                elif nxt < ex1 < size:
                    nxt = ex1
                if ex2 == size:
                    n += 1
                elif nxt < ex2 < size:
                    nxt = ex2
                for i in range(N):
                    if F[i] == size:
                        n += 1
                    elif nxt < F[i] < size:
                        nxt = F[i]
                    if Bv[i] == size:
                        n += 1
                    elif nxt < Bv[i] < size:
                        nxt = Bv[i]
                if size * n <= left:
                    left -= size * n
                    kept += size * n
                else:
                    for i in range(N):
                        if F[i] == size:
                            out += _back_d(M, N, i, j, size, BF, RT, p, L)
                        if Bv[i] == size:
                            RT[q, i] += size
                size = nxt
            arr = kept
    stored[j] += arr
    return out


@njit(cache=True)
def _tick_delays(M, N, T, stored, Q, FL, BF, RT, p, inp, push, code, t):
    """_tick for a graph with edge delays (M has 3N + 4 columns: weights, rears, wells, delays;
    sim.py point 5 has the rule). FL, BF and RT are rings of L slots (L = FL.shape[0], more than
    the longest delay): slot p holds this tick's arrivals and slot (p + d) % L what lands d ticks
    from now, so the caller moves p on by one each tick, (p + 1) % L. RT has N + 1 columns: the
    last one holds orbs reaching the exit on that tick (exit edges with delay > 1)."""
    if RT.shape[1] < N + 1:
        raise ValueError("with edge delays RT needs N + 1 columns (the last one is the exit)")
    L = FL.shape[0]
    keep = code & 1
    one = (code >> 1) & 1
    leak = code >> 2
    inlet = push >> 2
    push = push & 3
    out = RT[p, N]
    for i in range(N):
        if leak:
            Q[i] = 0 if inp[i] > 0 else Q[i] + 1
        if not inlet:
            stored[i] += inp[i]
    for j in range(N):
        ex1 = inp[j] if inlet else 0
        ex2 = 0
        wn = M[j, 2 * N + 1]
        wk = M[j, 2 * N + 2]
        if wn > 0 and wk > 0 and (t + 1) % wk == 0:
            ex2 = wn
            if leak:
                Q[j] = 0
        arr = RT[p, j] + ex1 + ex2
        for i in range(N):
            arr += FL[p, i, j] + BF[p, i, j]
        if arr == 0:
            continue
        if leak:
            Q[j] = 0
        out += _land_d(M, N, T, stored, j, FL[p, :, j], BF[p, :, j], RT[p, j], ex1, ex2, push, BF, RT, p, L)
    for i in range(N + 1):
        RT[p, i] = 0
    for i in range(N):
        for j in range(N):
            FL[p, i, j] = 0
            BF[p, i, j] = 0
    # firing in waves: a node fires at most once per tick, so at most N waves
    fired = np.zeros(N, np.bool_)
    new = np.zeros(N, np.bool_)
    wave = np.zeros((N, N), np.int64)
    none = np.zeros(N, np.int64)
    while True:
        more = False
        for i in range(N):
            new[i] = (not fired[i]) and T[i] > 0 and stored[i] >= T[i]
            more = more or new[i]
        if not more:
            break
        for i in range(N):
            for j in range(N):
                wave[i, j] = 0
        for i in range(N):
            if not new[i]:
                continue
            fired[i] = True
            for j in range(N):
                w = M[i, j]
                if w > 0:
                    d = M[i, 2 * N + 3 + j]
                    if d == 0:
                        wave[i, j] = w
                    else:
                        FL[(p + d) % L, i, j] += w
            w = M[i, N]
            if w > 0:
                d = M[i, 3 * N + 3]
                if d <= 1:
                    out += w
                else:
                    RT[(p + d - 1) % L, N] += w
            stored[i] -= T[i]
            if not push and not keep:
                stored[i] = 0
            if leak:
                Q[i] = 0
        for j in range(N):
            arr = 0
            for i in range(N):
                arr += wave[i, j]
            if arr > 0:
                if leak:
                    Q[j] = 0
                out += _land_d(M, N, T, stored, j, wave[:, j], none, 0, 0, 0, push, BF, RT, p, L)
    if leak:
        for i in range(N):
            if T[i] > 0 and stored[i] > 0 and Q[i] >= leak:
                if one:
                    stored[i] -= 1
                    Q[i] = 0
                else:
                    stored[i] = 0
    return out


def ring_size(M):
    """How many slots the rings FL, BF and RT need for this graph: 2 without delays (the two
    buffers flipped by p), else the longest delay + 1 (at least 2)."""
    M = np.asarray(M)
    N = M.shape[0]
    if M.shape[1] != 3 * N + 4:
        return 2
    return max(2, int(M[:, 2 * N + 3:].max()) + 1)


@njit(cache=True)
def _run_scripts(M, N, T, pushback, keep, slot_nodes, n_slots, m, power, warm,
                 ev_slots, ev_waits, want, quiet, window, n_labels, start_mask,
                 stored, FL, BF, RT, base, x, s0, f0, b0, r0, Q, q0):
    """Play every script; return the bitmask of labels that passed them all.
    ev_slots[s, k]: bitmask of slots hit by event k of script s. want[s, l, k]: 1 if
    label l wants output in event k's window. quiet: waits must be silent.
    The arrays after start_mask are scratch space, reused between calls."""
    mask = start_mask
    if mask == 0:
        return 0
    for i in range(N):
        stored[i] = 0
        Q[i] = 0
        base[i] = 0
        RT[0, i] = 0
        for j in range(N):
            FL[0, i, j] = 0
            BF[0, i, j] = 0
    if power >= 0:
        base[power] = 1
    p = 0
    t = 0
    # every script starts from the same moment: after `warm` ticks of power alone
    for _ in range(warm):
        _tick(M, N, T, stored, Q, FL, BF, RT, p, base, pushback, keep, t)
        p = 1 - p
        t += 1
    t0 = t
    for i in range(N):
        s0[i] = stored[i]
        q0[i] = Q[i]
        r0[i] = RT[p, i]
        for j in range(N):
            f0[i, j] = FL[p, i, j]
            b0[i, j] = BF[p, i, j]
    for s in range(ev_slots.shape[0]):
        p = 0
        t = t0
        for i in range(N):
            stored[i] = s0[i]
            Q[i] = q0[i]
            RT[0, i] = r0[i]
            for j in range(N):
                FL[0, i, j] = f0[i, j]
                BF[0, i, j] = b0[i, j]
        for k in range(ev_slots.shape[1]):
            for i in range(N):
                x[i] = base[i]
            for sl in range(n_slots):
                if ev_slots[s, k] & (1 << sl):
                    x[slot_nodes[sl]] += m
            o = _tick(M, N, T, stored, Q, FL, BF, RT, p, x, pushback, keep, t)
            p = 1 - p
            t += 1
            for _ in range(window - 1):
                o += _tick(M, N, T, stored, Q, FL, BF, RT, p, base, pushback, keep, t)
                p = 1 - p
                t += 1
            on = 1 if o > 0 else 0
            for lab in range(n_labels):
                if want[s, lab, k] != on:
                    mask &= ~(1 << lab)
            if mask == 0:
                return 0
            for _ in range(ev_waits[s, k]):
                w = _tick(M, N, T, stored, Q, FL, BF, RT, p, base, pushback, keep, t)
                p = 1 - p
                t += 1
                if quiet and w > 0:
                    return 0
    return mask


@njit(cache=True)
def _reach_ok(M, N, T, starts, n_starts):
    seen = 0
    for a in range(n_starts):
        if T[starts[a]] == 0:
            return False
        seen |= 1 << starts[a]
    grew = True
    while grew:
        grew = False
        for i in range(N):
            if seen & (1 << i):
                for j in range(N):
                    if M[i, j] > 0 and not (seen & (1 << j)):
                        seen |= 1 << j
                        grew = True
    return seen == (1 << N) - 1


def _make_chunk(N, K):
    """Builds the chunk loop for one N and K. With N and K fixed when numba compiles it,
    every small loop over the nodes is unrolled, which measured 5 times faster."""

    @njit
    def _test_chunk(codes, lo, hi, pushback, keep, reach, sizes, roles, power_slot, warm,
                    ev_slots, ev_waits, want, quiet, window, n_labels, start_mask, hits, ch):
        """The codes lo..hi of one chunk, in a plain loop (numba runs a plain function much
        faster than the same code written inside the parallel loop)."""
        C = N + 1
        M = np.zeros((N, C), np.int64)
        T = np.zeros(N, np.int64)
        st = np.zeros(4, np.int64)
        sn = np.zeros(4, np.int64)
        stored = np.zeros(N, np.int64)
        FL = np.zeros((2, N, N), np.int64)
        BF = np.zeros((2, N, N), np.int64)
        RT = np.zeros((2, N), np.int64)
        base = np.zeros(N, np.int64)
        x = np.zeros(N, np.int64)
        s0 = np.zeros(N, np.int64)
        f0 = np.zeros((N, N), np.int64)
        b0 = np.zeros((N, N), np.int64)
        r0 = np.zeros(N, np.int64)
        Q = np.zeros(N, np.int64)
        q0 = np.zeros(N, np.int64)
        c = 0
        for gi in range(lo, hi):
            code = codes[gi]
            for k in range(N * C - 1, -1, -1):
                M[k // C, k % C] = code % (K + 1)
                code //= K + 1
            for i in range(N):
                T[i] = 0
                for j in range(C):
                    T[i] += M[i, j]
            for r in range(roles.shape[0]):
                for a in range(roles.shape[1]):
                    st[a] = roles[r, a]
                if reach and not _reach_ok(M, N, T, st, roles.shape[1]):
                    continue
                power = roles[r, power_slot] if power_slot >= 0 else -1
                ns = 0
                for a in range(roles.shape[1]):
                    if a != power_slot:
                        sn[ns] = roles[r, a]
                        ns += 1
                for si in range(len(sizes)):
                    mask = _run_scripts(M, N, T, pushback, keep, sn, ns, sizes[si], power, warm,
                                        ev_slots, ev_waits, want, quiet, window, n_labels, start_mask,
                                        stored, FL, BF, RT, base, x, s0, f0, b0, r0, Q, q0)
                    if mask:
                        if c < hits.shape[1]:
                            hits[ch, c, 0] = gi
                            hits[ch, c, 1] = r
                            hits[ch, c, 2] = si
                            hits[ch, c, 3] = mask
                        c += 1
        return c

    @njit(parallel=True)
    def _test_codes(codes, pushback, keep, reach, sizes, roles, power_slot, warm,
                    ev_slots, ev_waits, want, quiet, window, n_labels, start_mask, hits, hit_n):
        """For every code and every role assignment (rows of `roles`: node per slot; slot
        `power_slot` is the power node, or -1) and pulse size, run the scripts and store
        hits: (code index, role row, size index, label mask)."""
        n_chunks = hits.shape[0]
        per = (len(codes) + n_chunks - 1) // n_chunks
        for ch in prange(n_chunks):
            lo = min(len(codes), ch * per)
            hi = min(len(codes), (ch + 1) * per)
            hit_n[ch] = _test_chunk(codes, lo, hi, pushback, keep, reach, sizes, roles, power_slot,
                                    warm, ev_slots, ev_waits, want, quiet, window, n_labels,
                                    start_mask, hits, ch)

    return _test_codes


_COMPILED = {}


def _compiled(N, K):
    if (N, K) not in _COMPILED:
        _COMPILED[(N, K)] = _make_chunk(N, K)
    return _COMPILED[(N, K)]


# ---- the three protocols as arrays ------------------------------------------------------------
def _pack(scripts, slot_bits, labels_want, n_labels):
    S, L = len(scripts), len(scripts[0])
    ev = np.zeros((S, L), np.int64)
    wt = np.zeros((S, L), np.int64)
    want = np.zeros((S, n_labels, L), np.int64)
    for s, sc in enumerate(scripts):
        bit = 0
        for k, (e, w) in enumerate(sc):
            ev[s, k] = slot_bits[e]
            wt[s, k] = w
            bit = 1 if e == "S" else 0 if e == "R" else bit
            for lab in range(n_labels):
                want[s, lab, k] = labels_want(lab, e, bit)
    return ev, wt, want


def protocol(kind, N, boot=None, not_test=None):
    """(roles, power_slot, warm, ev, waits, want, quiet, window, labels) for a kind.
    warm is the boot (PROTOCOL["boot"] quiet ticks); with the old NOT test (not_test "power") the
    power warm-up. boot=0 repeats results made before the boot existed."""
    sc = X.SCRIPT
    if boot is None:
        boot = X.PROTOCOL["boot"]
    if kind == GATE:
        roles = np.array([(a, b) for a in range(N) for b in range(N) if a != b], np.int64)
        ev, wt, want = _pack(X.PROTOCOL["gate_scripts"], {"A": 1, "B": 2, "AB": 3},
                             lambda lab, e, bit: int(X.GATE_NAMES[GATE_LABELS[lab]][e]), len(GATE_LABELS))
        return roles, -1, boot, ev, wt, want, True, sc["window"], GATE_LABELS
    if kind == NOT:
        ev, wt, want = _pack(X.PROTOCOL["not_scripts"], {"A": 1, "-": 0}, lambda lab, e, bit: int(e == "-"), 1)
        if _not_test(not_test) == "quiet":
            roles = np.arange(N, dtype=np.int64)[:, None]
            return roles, -1, boot, ev, wt, want, False, sc["not_window"], ["NOT"]
        roles = np.array([(p, a) for p in range(N) for a in range(N) if a != p], np.int64)
        return roles, 0, sc["power_warm"], ev, wt, want, False, sc["not_window"], ["NOT"]
    roles = np.array(list(permutations(range(N), 3)), np.int64)
    ev, wt, want = _pack(X.PROTOCOL["memory_scripts"], {"S": 1, "R": 2, "Rd": 4},
                         lambda lab, e, bit: int(e == "Rd" and bit == 1), 1)
    return roles, -1, boot, ev, wt, want, True, sc["window"], ["memory"]


def _not_test(not_test):
    t = X.PROTOCOL["not_test"] if not_test is None else not_test
    if t not in ("quiet", "power"):
        raise ValueError(f"not_test must be 'quiet' or 'power', not {t!r}")
    return t


def test_codes(codes, N, K, rules, kind, reach=True, chunks=256, cap=4096, skip=(), boot=None, not_test=None):
    """Run one protocol on graph codes. Returns hits as dicts (like experiments.py, with
    `code` instead of `g`) and the number of hits. skip: label names not to look for
    (for example "OR": ORs pass every script, so they are the slowest thing to confirm)."""
    roles, power_slot, warm, ev, wt, want, quiet, window, labels = protocol(kind, N, boot, not_test)
    if kind == MEMORY and N < 3:
        return [], 0
    start_mask = sum(1 << i for i, nm in enumerate(labels) if nm not in skip)
    sizes = np.array(X.PROTOCOL["pulse_sizes"], np.int64)
    codes = np.asarray(codes, np.int64)
    chunks = max(1, min(chunks, len(codes)))
    while True:
        hits = np.zeros((chunks, cap, 4), np.int64)
        hit_n = np.zeros(chunks, np.int64)
        _compiled(N, K)(codes, push_code(rules), keep_code(rules), reach, sizes, roles,
                        power_slot, warm, ev, wt, want, quiet, window, len(labels), start_mask, hits, hit_n)
        if hit_n.max() <= cap:
            break
        cap = int(hit_n.max()) + 1
    rows = np.concatenate([hits[c, : hit_n[c]] for c in range(chunks)]) if hit_n.sum() else np.zeros((0, 4), np.int64)
    out = []
    quiet_not = kind == NOT and _not_test(not_test) == "quiet"
    names = {GATE: ("A", "B"), NOT: ("A",) if quiet_not else ("P", "A"), MEMORY: ("S", "R", "Rd")}[kind]
    for gi, r, si, mask in rows.tolist():
        for lab in range(len(labels)):
            if mask & (1 << lab):
                h = {"kind": KIND_NAMES[kind], "code": int(codes[gi]),
                     "inputs": {n: int(v) for n, v in zip(names, roles[r])}, "pulse": int(sizes[si])}
                if kind == GATE:
                    h["name"] = labels[lab]
                if kind == NOT:
                    h["not_test"] = _not_test(not_test)
                out.append(h)
    return out, int(hit_n.sum())
