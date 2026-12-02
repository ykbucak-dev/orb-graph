"""Evolutionary search: breed graphs towards a machine instead of listing every graph.

Listing every graph stops being possible past 4 nodes (5 nodes, weights 0..2 is 3^30 = 2e14
matrices). So instead we keep a population of random graphs, score each one, keep the better
ones, and make new graphs from them by small random changes (mutation) and by mixing two
parents (crossover). Repeat for many generations.

The scoring is the existing one (experiments.py, Kayra's choice 2026-11-25): the same random
scripts with random waits. A machine passes only if it answers every event of every script right
and (for gates and memory) stays silent in every wait. Evolution needs a score that can get a
little better, not just pass/fail, so each graph gets a *balanced accuracy*:

    half x (share of "should answer" events it answered)
  + half x (share of "should stay silent" moments it stayed silent in)

Each kind of moment is a *group*, scored on its own share of right answers: for AND the groups
are "A alone" (should be silent), "B alone" (silent), "A and B" (should answer) and "the waits"
(silent); for memory "Set", "Reset", "Read while the bit is 0", "Read while the bit is 1" and
"the waits". The score is

    half x (average share right over the groups that should answer)
  + half x (average share right over the groups that should stay silent)

Grouping matters: the waits are by far the most common moment, and without groups a graph that
answers every Read (no memory at all) already scored 0.93 out of 1 and the search never moved.
A graph that never answers gets 0.5, and only a graph that passes the exact test gets 1.0.

The input nodes are fixed (gates: A = node 0, B = node 1; NOT: signal A = node 0, or with the
old power test power P = node 0 and A = node 1; memory: S = 0, R = 1, Read = 2): renaming nodes makes any other choice the same graph.
The pulse size (1 to 4 orbs) is part of each graph's genes.

Every hit is checked again, outside the compiled code, with the plain numpy simulator on the
official scripts, and then on HELD_OUT fresh scripts it was never bred on, so a machine that only
learned the official scripts by heart is caught.
"""

import numpy as np
from numba import njit, prange

from . import experiments as X
from . import sinks as SK
from .fasttest import _tick, _tick_delays, _pack, ring_size, GATE_LABELS
from .sim import Batch, keep_code, push_code, split_graph

TARGETS = GATE_LABELS + ["NOT", "memory"]  # AND, OR, XOR, A AND NOT B, B AND NOT A, NOT, memory

# fresh scripts for the final check, never used while breeding
HELD_OUT = {"count": 20, "seed": 2026_11_25 + 100}


# the events of each kind of test and the rule a random script must meet (enough of each event)
SCRIPT_EVENTS = {
    "gate": (["A", "B", "AB"], lambda e: min(e.count(k) for k in ("A", "B", "AB")) >= 3),
    "NOT": (["A", "-"], lambda e: min(e.count(k) for k in ("A", "-")) >= 4),
    "memory": (["S", "R", "Rd"], X._memory_ok),
    "copy": (["A", "-"], lambda e: min(e.count(k) for k in ("A", "-")) >= 4),  # NOT's events
    "adder3": (X.ADDER3_EVENTS, lambda e: all(k in e for k in X.ADDER3_EVENTS)),
}

# Targets only the part checker uses (orbgraph/standard.py), not the searches (2026-11-30):
# "copy" answers A with a pulse and stays silent otherwise (a buffer; with gain 2, the fan-out part).
# It uses NOT's scripts (events A and "-", the empty period) with the gates' window and silent waits.
# "SUM3" and "CARRY3" (2026-12-02) are the two outputs of a full adder: three inputs A, B, C (C the carry
# in), events A, B, C, AB, AC, BC, ABC, the gates' window and silent waits.
CHECK_TARGETS = ["copy", "SUM3", "CARRY3"]


def kind_of(target):
    return "gate" if target in GATE_LABELS else "adder3" if target in X.ADDER3_NAMES else target


def fresh_scripts(target, count, wait_max, seed):
    """`count` random scripts for a target (14 events each, waits 0..wait_max), from `seed`."""
    events, ok = SCRIPT_EVENTS[kind_of(target)]
    return X._make_scripts(events, count, X.SCRIPT["events"], wait_max, seed, ok)


def boot_of(boot=None):
    """The boot length to use: PROTOCOL["boot"] unless given (0 repeats results from before the boot)."""
    return X.PROTOCOL["boot"] if boot is None else int(boot)


def not_test_of(not_test=None):
    """NOT's test: "quiet" (the default since 2026-11-30, PROTOCOL["not_test"]) or "power" (the old one)."""
    t = X.PROTOCOL["not_test"] if not_test is None else not_test
    if t not in ("quiet", "power"):
        raise ValueError(f"not_test must be 'quiet' or 'power', not {t!r}")
    return t


def hit_not_test(h):
    """The NOT test a saved hit was made with: hits made before 2026-11-30 have no "not_test" and
    used the power test. None for other targets."""
    return h.get("not_test", "power") if h.get("target") == "NOT" else None


def _scripts_for(target, official=True, boot=None, not_test=None):
    """(scripts, slot_bits, want(e, bit) -> 0/1, power, warm, quiet, window, slot names).
    warm = the ticks run before every script: the boot (quiet, nothing fed) for every test; with
    the old NOT test (not_test "power") the power warm-up instead (power on, no signal)."""
    sc = X.SCRIPT
    boot = boot_of(boot)
    if target in GATE_LABELS:
        table = X.GATE_NAMES[target]
        scripts = X.PROTOCOL["gate_scripts"] if official else fresh_scripts(
            target, HELD_OUT["count"], sc["wait_max"], HELD_OUT["seed"])
        return (scripts, {"A": 1, "B": 2, "AB": 3}, lambda e, bit: int(table[e]), False, boot, True,
                sc["window"], ("A", "B"))
    if target == "NOT":
        scripts = X.PROTOCOL["not_scripts"] if official else fresh_scripts(
            target, HELD_OUT["count"], sc["not_wait_max"], HELD_OUT["seed"] + 1)
        if not_test_of(not_test) == "quiet":
            return (scripts, {"A": 1, "-": 0}, lambda e, bit: int(e == "-"), False, boot, False,
                    sc["not_window"], ("A",))
        return (scripts, {"A": 1, "-": 0}, lambda e, bit: int(e == "-"), True, sc["power_warm"], False,
                sc["not_window"], ("P", "A"))
    if target == "memory":
        scripts = X.PROTOCOL["memory_scripts"] if official else fresh_scripts(
            target, HELD_OUT["count"], sc["wait_max"], HELD_OUT["seed"] + 2)
        return (scripts, {"S": 1, "R": 2, "Rd": 4}, lambda e, bit: int(e == "Rd" and bit == 1), False, boot, True,
                sc["window"], ("S", "R", "Rd"))
    if target == "copy":
        scripts = X.PROTOCOL["not_scripts"] if official else fresh_scripts(
            target, HELD_OUT["count"], sc["not_wait_max"], HELD_OUT["seed"] + 3)
        return (scripts, {"A": 1, "-": 0}, lambda e, bit: int(e == "A"), False, boot, True,
                sc["window"], ("A",))
    if target in X.ADDER3_NAMES:
        table = X.ADDER3_NAMES[target]
        scripts = X.PROTOCOL["adder3_scripts"] if official else fresh_scripts(
            target, HELD_OUT["count"], sc["wait_max"], HELD_OUT["seed"] + 4)
        bits = {e: sum({"A": 1, "B": 2, "C": 4}[c] for c in e) for e in X.ADDER3_EVENTS}
        return (scripts, bits, lambda e, bit: int(table[e]), False, boot, True, sc["window"], ("A", "B", "C"))
    raise ValueError(f"unknown target {target!r}; choose from {TARGETS + CHECK_TARGETS}")


def packed(target, official=True, gradual=False, boot=None, not_test=None):
    """The scripts packed for the compiled score. gradual=True turns on the gradual score (see
    GRADUAL below); it rides in bit 1 of "quiet", so every scorer that takes a pk can use it.
    The boot runs once, before the snapshot every script starts from ("warm" in the scorers)."""
    scripts, bits, want_fn, power, warm, quiet, window, names = _scripts_for(target, official, boot, not_test)
    if gradual:
        quiet = int(quiet) | 2
    ev, wt, want = _pack(scripts, bits, lambda lab, e, bit: want_fn(e, bit), 1)
    n_slots = len(names) - (1 if power else 0)
    want = want[:, 0, :].copy()
    # group of each event: (event bits, wanted answer), numbered in order of appearance
    keys = sorted({(int(e), int(w)) for e, w in zip(ev.ravel(), want.ravel())})
    grp = np.array([[keys.index((int(e), int(w))) for e, w in zip(er, wr)] for er, wr in zip(ev, want)], np.int64)
    gwant = np.array([w for _, w in keys] + [0], np.int64)  # the last group is the waits
    bit_names = {b: e for e, b in bits.items()}
    gnames = [bit_names[e] + (" (should answer)" if w else " (should be silent)") for e, w in keys] + ["waits (should be silent)"]
    return {"ev": ev, "wt": wt, "want": want, "grp": grp, "gwant": gwant, "gnames": gnames, "power": power, "warm": warm,
            "quiet": quiet, "window": window, "names": names, "n_slots": n_slots, "gradual": bool(gradual),
            "boot": boot_of(boot), "not_test": not_test_of(not_test) if target == "NOT" else None}


GRADUAL = """The gradual score (2026-11-26, off unless asked for): the plain score gives a "should be
silent" moment 0 for any output at all, so a graph that half-blocks B (answers A and B with fewer
orbs than A alone) scores exactly like one that ignores B. With gradual on, each silent group's
share right is replaced by

    half x (share of its moments with no output at all)          (the plain share)
  + half x max(0, 1 - (its mean output) / (mean output of the events that should answer))

so outputting less where silence is wanted earns credit step by step. Only a graph with no output
in any silent moment and an answer to every should-answer event reaches 1.0, so a 1.0 is still an
exact pass and hits are found exactly as before. A graph that never answers: the second half is 1
for a silent group with no output and 0 otherwise."""


# ---- the compiled score ------------------------------------------------------------------------
@njit(cache=True)
def _balanced(g_ok, g_n, g_out, gwant, gradual):
    """The balanced accuracy from the counts per group (see the top of the file and GRADUAL)."""
    G = gwant.shape[0]
    ans_out = 0.0
    ans_n = 0
    for g in range(G):
        if gwant[g]:
            ans_out += g_out[g]
            ans_n += g_n[g]
    ans_mean = ans_out / ans_n if ans_n else 0.0
    a = 0.0
    na = 0
    b = 0.0
    nb = 0
    for g in range(G):
        if g_n[g] == 0:
            continue
        if gwant[g]:
            a += g_ok[g] / g_n[g]
            na += 1
        else:
            share = g_ok[g] / g_n[g]
            if gradual:
                mean = g_out[g] / g_n[g]
                if mean == 0.0:
                    less = 1.0
                elif ans_mean > 0.0:
                    less = max(0.0, 1.0 - mean / ans_mean)
                else:
                    less = 0.0
                share = 0.5 * share + 0.5 * less
            b += share
            nb += 1
    a = a / na if na else 1.0
    b = b / nb if nb else 1.0
    return 0.5 * (a + b)


@njit(cache=True)
def _score_one(M, N, pushback, keep, m, use_power, warm, ev, wt, want, grp, gwant, quiet, window,
               T, stored, FL, BF, RT, base, x, s0, f0, b0, r0, g_ok, g_n, Q, q0):
    """Balanced accuracy of one graph on every script (see the top of the file).
    Node 0 is the power node when use_power, and the input slots are the next nodes."""
    for i in range(N):
        T[i] = 0
        for j in range(N + 1):
            T[i] += M[i, j]
        stored[i] = 0
        Q[i] = 0
        base[i] = 0
        RT[0, i] = 0
        for j in range(N):
            FL[0, i, j] = 0
            BF[0, i, j] = 0
    first = 0
    if use_power:
        base[0] = 1
        first = 1
    p = 0
    t = 0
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
    G = gwant.shape[0]
    gradual = quiet & 2
    g_out = np.zeros(G)
    for g in range(G):
        g_ok[g] = 0
        g_n[g] = 0
    for s in range(ev.shape[0]):
        p = 0
        t = t0
        for i in range(N):
            stored[i] = s0[i]
            Q[i] = q0[i]
            RT[0, i] = r0[i]
            for j in range(N):
                FL[0, i, j] = f0[i, j]
                BF[0, i, j] = b0[i, j]
        for k in range(ev.shape[1]):
            for i in range(N):
                x[i] = base[i]
            for sl in range(3):
                if ev[s, k] & (1 << sl):
                    x[first + sl] += m
            o = _tick(M, N, T, stored, Q, FL, BF, RT, p, x, pushback, keep, t)
            p = 1 - p
            t += 1
            for _ in range(window - 1):
                o += _tick(M, N, T, stored, Q, FL, BF, RT, p, base, pushback, keep, t)
                p = 1 - p
                t += 1
            on = 1 if o > 0 else 0
            g = grp[s, k]
            g_n[g] += 1
            g_out[g] += o
            if on == want[s, k]:
                g_ok[g] += 1
            w = 0
            for _ in range(wt[s, k]):
                w += _tick(M, N, T, stored, Q, FL, BF, RT, p, base, pushback, keep, t)
                p = 1 - p
                t += 1
            if (quiet & 1) and wt[s, k] > 0:
                g_n[G - 1] += 1
                g_out[G - 1] += w
                if w == 0:
                    g_ok[G - 1] += 1
    return _balanced(g_ok, g_n, g_out, gwant, gradual)


@njit(cache=True)
def _score_one_d(M, N, pushback, keep, m, use_power, warm, ev, wt, want, grp, gwant, quiet, window,
               T, stored, FL, BF, RT, base, x, s0, f0, b0, r0, g_ok, g_n, Q, q0):
    """_score_one for a graph with edge delays (3N + 4 columns): the same score, on
    fasttest._tick_delays. FL, BF, RT, f0, b0 and r0 are rings of L slots (L = FL.shape[0], more
    than the longest delay; RT and r0 have N + 1 columns), and every script starts from the whole
    ring as it was after the boot."""
    L = FL.shape[0]
    for i in range(N):
        T[i] = 0
        for j in range(N + 1):
            T[i] += M[i, j]
        stored[i] = 0
        Q[i] = 0
        base[i] = 0
    for sl in range(L):
        for i in range(N + 1):
            RT[sl, i] = 0
        for i in range(N):
            for j in range(N):
                FL[sl, i, j] = 0
                BF[sl, i, j] = 0
    first = 0
    if use_power:
        base[0] = 1
        first = 1
    p = 0
    t = 0
    for _ in range(warm):
        _tick_delays(M, N, T, stored, Q, FL, BF, RT, p, base, pushback, keep, t)
        p = (p + 1) % L
        t += 1
    t0 = t
    for i in range(N):
        s0[i] = stored[i]
        q0[i] = Q[i]
    for sl in range(L):  # the whole ring, the current slot first
        src = (p + sl) % L
        for i in range(N + 1):
            r0[sl, i] = RT[src, i]
        for i in range(N):
            for j in range(N):
                f0[sl, i, j] = FL[src, i, j]
                b0[sl, i, j] = BF[src, i, j]
    G = gwant.shape[0]
    gradual = quiet & 2
    g_out = np.zeros(G)
    for g in range(G):
        g_ok[g] = 0
        g_n[g] = 0
    for s in range(ev.shape[0]):
        p = 0
        t = t0
        for i in range(N):
            stored[i] = s0[i]
            Q[i] = q0[i]
        for sl in range(L):
            for i in range(N + 1):
                RT[sl, i] = r0[sl, i]
            for i in range(N):
                for j in range(N):
                    FL[sl, i, j] = f0[sl, i, j]
                    BF[sl, i, j] = b0[sl, i, j]
        for k in range(ev.shape[1]):
            for i in range(N):
                x[i] = base[i]
            for sl in range(3):
                if ev[s, k] & (1 << sl):
                    x[first + sl] += m
            o = _tick_delays(M, N, T, stored, Q, FL, BF, RT, p, x, pushback, keep, t)
            p = (p + 1) % L
            t += 1
            for _ in range(window - 1):
                o += _tick_delays(M, N, T, stored, Q, FL, BF, RT, p, base, pushback, keep, t)
                p = (p + 1) % L
                t += 1
            on = 1 if o > 0 else 0
            g = grp[s, k]
            g_n[g] += 1
            g_out[g] += o
            if on == want[s, k]:
                g_ok[g] += 1
            w = 0
            for _ in range(wt[s, k]):
                w += _tick_delays(M, N, T, stored, Q, FL, BF, RT, p, base, pushback, keep, t)
                p = (p + 1) % L
                t += 1
            if (quiet & 1) and wt[s, k] > 0:
                g_n[G - 1] += 1
                g_out[G - 1] += w
                if w == 0:
                    g_ok[G - 1] += 1
    return _balanced(g_ok, g_n, g_out, gwant, gradual)


def _make_scorer(N, L=0):
    """The scoring loops compiled for one graph size. With N fixed when numba compiles them,
    the small loops over the nodes are unrolled (the same trick as fasttest.py). L = 0: graphs
    without delays (the two flight buffers, as always); L > 0: graphs with edge delays, rings of L
    slots (more than the longest delay in the population)."""

    if L == 0:
        @njit
        def part(Ms, pulses, lo, hi, out, pushback, keep, use_power, warm, ev, wt, want, grp, gwant, quiet, window):
            T = np.zeros(N, np.int64)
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
            g_ok = np.zeros(gwant.shape[0], np.int64)
            g_n = np.zeros(gwant.shape[0], np.int64)
            for g in range(lo, hi):
                out[g] = _score_one(Ms[g], N, pushback, keep, pulses[g], use_power, warm, ev, wt, want, grp, gwant,
                                    quiet, window, T, stored, FL, BF, RT, base, x, s0, f0, b0, r0, g_ok, g_n, Q, q0)
    else:
        @njit
        def part(Ms, pulses, lo, hi, out, pushback, keep, use_power, warm, ev, wt, want, grp, gwant, quiet, window):
            T = np.zeros(N, np.int64)
            stored = np.zeros(N, np.int64)
            FL = np.zeros((L, N, N), np.int64)
            BF = np.zeros((L, N, N), np.int64)
            RT = np.zeros((L, N + 1), np.int64)
            base = np.zeros(N, np.int64)
            x = np.zeros(N, np.int64)
            s0 = np.zeros(N, np.int64)
            f0 = np.zeros((L, N, N), np.int64)
            b0 = np.zeros((L, N, N), np.int64)
            r0 = np.zeros((L, N + 1), np.int64)
            Q = np.zeros(N, np.int64)
            q0 = np.zeros(N, np.int64)
            g_ok = np.zeros(gwant.shape[0], np.int64)
            g_n = np.zeros(gwant.shape[0], np.int64)
            for g in range(lo, hi):
                out[g] = _score_one_d(Ms[g], N, pushback, keep, pulses[g], use_power, warm, ev, wt, want, grp,
                                      gwant, quiet, window, T, stored, FL, BF, RT, base, x, s0, f0, b0, r0, g_ok,
                                      g_n, Q, q0)

    @njit(parallel=True)
    def every(Ms, pulses, out, pushback, keep, use_power, warm, ev, wt, want, grp, gwant, quiet, window, parts):
        n = Ms.shape[0]
        per = (n + parts - 1) // parts
        for c in prange(parts):
            part(Ms, pulses, min(n, c * per), min(n, (c + 1) * per), out, pushback, keep, use_power,
                 warm, ev, wt, want, grp, gwant, quiet, window)

    return part, every


_SCORERS = {}


def ring_of(Ms):
    """0 for graphs without delay columns, else the ring size the delay scorer needs: the longest
    delay among them + 1 (at least 2). Graphs of shape (..., N, 3N + 4) carry delays."""
    Ms = np.asarray(Ms)
    N = Ms.shape[-2]
    if Ms.shape[-1] != 3 * N + 4:
        return 0
    return max(2, int(Ms[..., 2 * N + 3:].max(initial=0)) + 1)


def _scorer(N, L=0):
    if (N, L) not in _SCORERS:
        _SCORERS[(N, L)] = _make_scorer(N, L)
    return _SCORERS[(N, L)]


def score_single(M, pulse, rules, pk):
    """The score of one graph, without starting the parallel threads (much faster for one)."""
    Ms = np.ascontiguousarray(M[None], np.int64)
    out = np.zeros(1)
    _scorer(M.shape[0], ring_of(M))[0](Ms, np.array([pulse], np.int64), 0, 1, out, push_code(rules),
                                       keep_code(rules), pk["power"], pk["warm"], pk["ev"], pk["wt"], pk["want"],
                                       pk["grp"], pk["gwant"], pk["quiet"], pk["window"])
    return out[0]


def groups(M, pulse, rules, pk):
    """Share right per group for one graph, as {group name: [right, total]} (to see what a
    near miss gets wrong)."""
    N = M.shape[0]
    z = lambda *sh: np.zeros(sh, np.int64)  # noqa: E731
    G = len(pk["gwant"])
    g_ok, g_n = z(G), z(G)
    L = ring_of(M)
    args = (np.ascontiguousarray(M, np.int64), N, push_code(rules), keep_code(rules), pulse,
            pk["power"], pk["warm"], pk["ev"], pk["wt"], pk["want"], pk["grp"], pk["gwant"], pk["quiet"], pk["window"])
    if L:
        _score_one_d(*args, z(N), z(N), z(L, N, N), z(L, N, N), z(L, N + 1), z(N), z(N), z(N), z(L, N, N),
                     z(L, N, N), z(L, N + 1), g_ok, g_n, z(N), z(N))
    else:
        _score_one(*args, z(N), z(N), z(2, N, N), z(2, N, N), z(2, N), z(N), z(N), z(N), z(N, N), z(N, N), z(N),
                   g_ok, g_n, z(N), z(N))
    return {name: [int(a), int(b)] for name, a, b in zip(pk["gnames"], g_ok, g_n) if b}


def score(Ms, pulses, rules, pk):
    """Balanced accuracy of every graph (array of shape (P, N, N+1), or any one-exit form
    sim.split_graph reads, delays included) with its pulse size."""
    Ms = np.ascontiguousarray(Ms, np.int64)
    pulses = np.ascontiguousarray(pulses, np.int64)
    out = np.zeros(len(Ms))
    _scorer(Ms.shape[1], ring_of(Ms))[1](Ms, pulses, out, push_code(rules), keep_code(rules), pk["power"],
                                         pk["warm"], pk["ev"], pk["wt"], pk["want"], pk["grp"], pk["gwant"],
                                         pk["quiet"], pk["window"], min(len(Ms), 64))
    return out


# ---- the exact check, with the plain numpy simulator --------------------------------------------
def exact_pass(M, pulse, rules, target, official=True, boot=None, not_test=None):
    """True if the graph passes every script exactly (the same test as experiments.py),
    run on the numpy simulator, independent of the compiled code above."""
    return exact_details(M, pulse, rules, target, official=official, boot=boot, not_test=not_test)["pass"]


def exact_details(M, pulse, rules, target, official=True, boot=None, scripts=None, warm=None, not_test=None,
                  outputs=None):
    """The exact test on the numpy simulator, with what happened: {"pass", "passed" (scripts
    passed), "scripts", "boot" (ticks before the first event), "boot_out" (orbs out of the exit
    during them: not an answer, but a noisy start-up shows here)}. scripts and warm override the
    official ones (tools/check_hits.py uses them to try fresh scripts and other boot lengths).
    Every script starts from the same state, the one at the end of the boot. outputs: one target per
    exit for a part with several exits (2026-12-02): each exit is judged by its own truth table, on the
    same scripts, and every exit must stay silent in the waits (gates and memory)."""
    off_scripts, bits, want_fn, power, off_warm, quiet, window, names = _scripts_for(target, official, boot, not_test)
    scripts = off_scripts if scripts is None else scripts
    warm = off_warm if warm is None else int(warm)
    N = M.shape[0]
    first = 1 if power else 0
    n_slots = len(names) - first
    slot_nodes = np.array([[first + s for s in range(n_slots)]])
    slot_of = {e: tuple(s for s in range(3) if b & (1 << s)) for e, b in bits.items()}
    exits = len(outputs) if outputs else 1
    wants = [want_fn]
    if outputs:
        per = [_scripts_for(t, official, boot, not_test) for t in outputs]
        if any(o[1] != bits for o in per):
            raise ValueError(f"every output target needs the same events as {target!r}: {outputs}")
        wants = [o[2] for o in per]
    W, R, wells, D = split_graph(M, exits, delays=True)
    b0 = Batch(W[None], rules, R=None if R is None else R[None], wells=None if wells is None else wells[None],
               D=None if D is None else D[None])
    # waste sinks (orbgraph/sinks.py, Kayra 2026-12-01) are watched on every tick: a script on which a
    # sink takes an orb fails, and so does the whole run if one fills during the boot; busy sinks
    # (2026-12-02) the same way once in their rhythm, which they must reach by the end of the boot
    ins = list(slot_nodes[0]) + ([0] if power else [])
    SK.watch(b0, SK.waste_sinks(W, R, wells, ins), SK.busy_sinks(W, R, wells, ins))
    pw = None
    if power:
        pw = np.zeros((1, N), np.int64)
        pw[0, 0] = 1
    boot_out = 0
    for _ in range(warm):
        boot_out += int(b0.step(pw)[0, 0])
    b0.end_boot()  # a busy sink must be in its rhythm by now (Kayra, 2026-12-02)
    passed = 0
    for script in scripts:
        b = b0.take(np.array([0]))
        ans, quiet_out = run_script_checked(b, slot_nodes, np.array([pulse]), script, slot_of, window, pw,
                                            all_exits=True)
        bit, want = 0, []
        for e, _ in script:
            bit = 1 if e == "S" else 0 if e == "R" else bit
            want.append([bool(w(e, bit)) for w in wants])
        ok = ((ans[0] > 0) == np.array(want)).all() and not (quiet and (quiet_out[0] != 0).any())
        ok = ok and not b.filled.any() and not b0.filled.any()
        passed += bool(ok)
    return {"pass": passed == len(scripts), "passed": passed, "scripts": len(scripts), "boot": warm,
            "boot_out": boot_out}


def checked(M, pulse, rules, target, boot=None, not_test=None):
    """What every hit records: the exact test on the official and the held-out scripts, the boot
    it ran after, and the orbs it sent out during that boot (and for NOT, which NOT test)."""
    off = exact_details(M, pulse, rules, target, True, boot, not_test=not_test)
    out = {"exact_official": off["pass"],
           "exact_held_out": exact_pass(M, pulse, rules, target, False, boot, not_test=not_test),
           "boot": off["boot"], "boot_out": off["boot_out"]}
    if target == "NOT":
        out["not_test"] = not_test_of(not_test)
    return out


def run_script_checked(b, slot_nodes, m, script, slot_of, window, power, all_exits=False):
    """experiments.run_script, with the conservation books checked after the script."""
    ans, quiet = X.run_script(b, slot_nodes, m, script, slot_of, window, power, all_exits)
    b.check_books()
    return ans, quiet


# ---- breeding -----------------------------------------------------------------------------------
def random_graphs(rng, P, N, K, zero=0.6):
    """P random graphs; each weight is 0 with probability `zero`, else 1..K."""
    M = rng.integers(1, K + 1, (P, N, N + 1))
    M[rng.random((P, N, N + 1)) < zero] = 0
    return M


def mutate(rng, M, pulses, K, sizes):
    """Change one to three weights of each graph to a new value in 0..K (half the time 0),
    and its pulse size one time in ten."""
    P, N, C = M.shape
    M = M.copy()
    pulses = pulses.copy()
    for _ in range(3):
        rows = np.arange(P)
        if _:
            rows = rows[rng.random(P) < 0.5]
        i = rng.integers(0, N, len(rows))
        j = rng.integers(0, C, len(rows))
        v = rng.integers(1, K + 1, len(rows))
        v[rng.random(len(rows)) < 0.5] = 0
        M[rows, i, j] = v
    flip = rng.random(P) < 0.1
    pulses[flip] = rng.choice(sizes, flip.sum())
    return M, pulses


def crossover(rng, A, B):
    """Each child takes every node's outgoing edges (a row) from one parent or the other."""
    pick = rng.random(A.shape[:2]) < 0.5
    return np.where(pick[:, :, None], A, B)


def prune(M, pulse, rules, pk):
    """Lower weights one at a time while the graph still scores 1.0, so hits are as small
    and readable as the search can make them. A graph with rears or wells (extra columns, see
    sim.split_graph) also gets each rear set back to the sender, and each well's n and k to 0,
    where that changes nothing; with edge delays, each delay goes back to 1 (the plain edge)."""
    M = M.copy()
    N = M.shape[0]
    first_delay = 2 * N + 3 if M.shape[1] == 3 * N + 4 else M.shape[1]
    changed = True
    while changed:
        changed = False
        for i in range(N):
            for j in range(N + 1, M.shape[1]):
                plain = 1 if j >= first_delay else 0
                if M[i, j] != plain:
                    old = M[i, j]
                    M[i, j] = plain
                    if score_single(M, pulse, rules, pk) == 1.0:
                        changed = True
                    else:
                        M[i, j] = old
        for i in range(N):
            for j in range(N + 1):
                while M[i, j] > 0:
                    M[i, j] -= 1
                    if score_single(M, pulse, rules, pk) == 1.0:
                        changed = True
                    else:
                        M[i, j] += 1
                        break
    return M


def evolve(target, rules, N, K, pop=512, gens=300, elite=16, seed=0, immigrants=0.05, stop_early=True, max_hits=20, log=None,
           gpu=False, boot=None):
    """One run of the search. Returns a dict with the best score per generation, the
    graphs that scored 1.0 (pruned), and how many graphs were scored.
    gpu=True scores each generation on the graphics card (orbgraph/gpu.py, same scores)."""
    if gpu:
        from . import gpu as GPU
        score_all = GPU.score
    else:
        score_all = score
    rng = np.random.default_rng(seed)
    pk = packed(target, boot=boot)
    sizes = np.array(X.PROTOCOL["pulse_sizes"])
    M = random_graphs(rng, pop, N, K)
    pulses = rng.choice(sizes, pop)
    best_curve, perfect, best = [], {}, None
    scored = 0
    for g in range(gens):
        fit = score_all(M, pulses, rules, pk)
        scored += len(M)
        for r in np.nonzero(fit == 1.0)[0]:
            key = (M[r].tobytes(), int(pulses[r]))
            if key not in perfect and len(perfect) < max_hits:
                perfect[key] = (M[r].copy(), int(pulses[r]), g)
        # a tiny preference for fewer orbs in the graph, only to break ties
        rank = fit - 1e-4 * M.sum((1, 2))
        order = np.argsort(-rank)
        best_curve.append(float(fit[order[0]]))
        if best is None or fit[order[0]] > best[2]:
            best = (M[order[0]].copy(), int(pulses[order[0]]), float(fit[order[0]]))
        if log and (g % 25 == 0 or g == gens - 1):
            log(f"    gen {g:4d}: best {fit[order[0]]:.3f}, mean {fit.mean():.3f}, perfect so far {len(perfect)}")
        if perfect and stop_early:
            break
        # next generation: the elite as they are, the rest from tournaments of 3
        n_imm = int(pop * immigrants)
        n_kids = pop - elite - n_imm
        t = rng.integers(0, pop, (n_kids, 2, 3))
        winners = np.take_along_axis(t, np.argmax(rank[t], axis=2)[..., None], 2)[..., 0]
        A, B = M[winners[:, 0]], M[winners[:, 1]]
        kids = np.where((rng.random(n_kids) < 0.5)[:, None, None], crossover(rng, A, B), A)
        kid_p = pulses[winners[:, 0]]
        kids, kid_p = mutate(rng, kids, kid_p, K, sizes)
        M = np.concatenate([M[order[:elite]], kids, random_graphs(rng, n_imm, N, K)])
        pulses = np.concatenate([pulses[order[:elite]], kid_p, rng.choice(sizes, n_imm)])
    hits = []
    seen = set()
    for Mh, p, g in perfect.values():
        small = prune(Mh, p, rules, pk)
        key = (small.tobytes(), p)
        if key in seen:
            continue
        seen.add(key)
        hits.append({"target": target, "N": N, "K": K, "pulse": p, "generation": g,
                     "weights": small.tolist(), "inputs": dict(zip(pk["names"], range(len(pk["names"])))),
                     **checked(small, p, rules, target, boot)})
    return {"best_curve": best_curve, "hits": hits,
            "best": {"weights": best[0].tolist(), "pulse": best[1], "score": best[2],
                     "groups": groups(best[0], best[1], rules, pk)}, "scored": scored, "generations": len(best_curve)}

