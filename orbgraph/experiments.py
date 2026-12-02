"""The test protocols that look for machines, and the checks that score them.

FINAL for v1 (Kayra, 2026-12-02): the boot (64 quiet ticks), the scripts, the
windows and the three-input targets are confirmed as they are. They were Claude's
first guess from 2026-11-25, provisional until then. They are named constants at
the top, and every result saves the ones it used (`PROTOCOL["status"]` says which).

Each protocol takes a chunk of graphs (G, N, N+1: the last column is the exit,
whose count is the output) and returns what it found.
"""

from itertools import permutations

import numpy as np

from .sim import Batch

PROTOCOL = {
    # confirmed by Kayra 2026-12-02 for v1 (provisional from 2026-11-25 until then)
    "status": "final (v1, Kayra 2026-12-02)",
    # the boot (Kayra, 2026-11-26): every gate and memory test starts with this many quiet ticks
    # before its first event. Nothing is fed (wells still pump, they are layout). Output during the
    # boot is not an answer; it is recorded so a noisy start-up is visible. Fixed, not random: no
    # machine has to work while it is still booting. NOT gets the same boot (see "not_test"; with the
    # old power test its boot is its power warm-up, power_warm, also 64). Results made before
    # 2026-11-26 had no boot (boot 0).
    "boot": 64,
    # NOT's test (Kayra, 2026-11-30): "quiet" = the same 64 quiet ticks as every other test, and the
    # test feeds NOT no power at all (a NOT that needs a clock brings its own well). "power" = the old
    # test: 1 orb per tick of power into node 0, a 64-tick power warm-up as its boot (results made
    # before 2026-11-30). Hits record which one they were made with ("not_test"); hits without it
    # used "power".
    "not_test": "quiet",
    # single input, one orb schedule at a time; a run is "settled" when its whole
    # state repeats (checked from tick WARM for up to PMAX ticks)
    "schedules": {"steady": [1, 1], "every2": [1, 2], "every3": [1, 3], "every4": [1, 4], "pulse4": [4, 0]},
    "warm": 64,
    "pmax": 64,
    # every pulse-based test is tried with each of these pulse sizes
    "pulse_sizes": [1, 2, 3, 4],
    # gates, NOT and memory: random scripts, see "random scripts" below
    # amplifier (weak test, kept as it was): 1 orb per tick of power into P; after
    # POWER_WARM ticks, one pulse of m orbs into A at up to 4 moments of the power cycle;
    # more than m extra orbs out in the AMP_WINDOW ticks after the pulse, and back in the
    # same cycle within RECOVER_AFTER ticks
    "power_warm": 64,
    "power_pmax": 32,
    "amp_window": 8,
    "recover_after": 24,
    # counter: COUNTER_PULSES pulses of m orbs, COUNTER_GAP ticks apart; from pulse
    # COUNTER_SKIP on, output in exactly one of every c pulse windows (c >= 2)
    "counter_pulses": 24,
    "counter_skip": 8,
    "counter_gap": 12,
}

CHUNK = 8192  # rows simulated together (small batches stay in the CPU cache)


def _rows(n, size=CHUNK):
    for s in range(0, n, size):
        yield np.arange(s, min(n, s + size))


def _put(x, nodes, amount):
    """x[b, nodes[b]] += amount[b] (nodes distinct per call)."""
    x[np.arange(len(x)), nodes] += amount


def min_period(seq):
    n = len(seq)
    for q in range(1, n + 1):
        if n % q == 0 and all(seq[i] == seq[i % q] for i in range(n)):
            return q
    return n


def min_rotation(seq):
    return min(tuple(seq[i:] + seq[:i]) for i in range(len(seq))) if seq else ()


# ---- protocol A: one input, standard schedules (clocks and behaviour classes) ------------
def single_input(W, rules):
    G, N = W.shape[0], W.shape[1]
    gi = np.repeat(np.arange(G), N)
    node = np.tile(np.arange(N), G)
    R = len(gi)
    warm, pmax = PROTOCOL["warm"], PROTOCOL["pmax"]
    result = {}
    for name, (amt, every) in PROTOCOL["schedules"].items():
        period = np.zeros(R, np.int64)
        outs = np.zeros((R, warm + pmax), np.int64)
        for rows in _rows(R):
            b = Batch(W[gi[rows]], rules)
            nd = node[rows]
            for t in range(warm + pmax):
                give = amt if (every and t % every == 0) or (not every and t == 0) else 0
                x = None
                if give:
                    x = np.zeros((len(rows), N), np.int64)
                    _put(x, nd, give)
                outs[rows, t] = b.step(x)[:, 0]
                if t == warm - 1:
                    snap = b.state_matrix()
                    found = np.zeros(len(rows), np.int64)
                elif t >= warm:
                    k = t - warm + 1
                    if k % max(every, 1) == 0:
                        same = (b.state_matrix() == snap).all(1) & (found == 0)
                        found[same] = k
            period[rows] = found
        result[name] = (period, outs)
    return gi, node, result


def describe_single(period, outs):
    """(signature for grouping, details) of one row of one schedule."""
    warm = PROTOCOL["warm"]
    if not outs.any():
        return ("dead",), {"dead": True}
    if period == 0:
        return ("no-repeat",), {"settled": False, "out": int(outs.sum())}
    pat = outs[warm : warm + period].tolist()
    q = min_period(pat)
    pat = pat[:q]
    return ("cycle", min_rotation(pat)), {"period": q, "orbs_per_period": int(sum(pat)), "pattern": pat}


# ---- random scripts: gates, NOT and memory must work again and again -----------------------
# Kayra's choice (2026-11-25): a gate, NOT or memory must pass several random sequences of
# inputs with random waits between them, not one fixed script. (The game's memory search
# learned this: with one fixed script a clock passed as a memory.) The scripts are made from a
# fixed seed, so every run uses the same ones, and they are saved in PROTOCOL with the results.

def _make_scripts(events, n, length, wait_max, seed, ok):
    rng = np.random.default_rng(seed)
    out = []
    while len(out) < n:
        evs = [events[i] for i in rng.integers(0, len(events), length)]
        if ok(evs):
            out.append([[e, int(w)] for e, w in zip(evs, rng.integers(0, wait_max + 1, length))])
    return out


def _memory_ok(evs):
    bit, reads = 0, [0, 0]
    for e in evs:
        if e == "S":
            bit = 1
        elif e == "R":
            bit = 0
        else:
            reads[bit] += 1
    return min(reads) >= 3


SCRIPT = {"count": 6, "events": 14, "window": 12, "wait_max": 24, "seed": 2026_11_25,
          "not_window": 8, "not_wait_max": 16, "power_warm": 64}
PROTOCOL["scripts"] = SCRIPT
PROTOCOL["gate_scripts"] = _make_scripts(["A", "B", "AB"], SCRIPT["count"], SCRIPT["events"], SCRIPT["wait_max"],
                                         SCRIPT["seed"], lambda e: min(e.count(k) for k in ("A", "B", "AB")) >= 3)
PROTOCOL["not_scripts"] = _make_scripts(["A", "-"], SCRIPT["count"], SCRIPT["events"], SCRIPT["not_wait_max"],
                                        SCRIPT["seed"] + 1, lambda e: min(e.count(k) for k in ("A", "-")) >= 4)
PROTOCOL["memory_scripts"] = _make_scripts(["S", "R", "Rd"], SCRIPT["count"], SCRIPT["events"], SCRIPT["wait_max"],
                                           SCRIPT["seed"] + 2, _memory_ok)

# Three-input check targets (2026-12-02, for the full adder; final for v1 like every protocol here):
# events A, B, C and every pair and the three together, each at least once in a script.
ADDER3_EVENTS = ["A", "B", "C", "AB", "AC", "BC", "ABC"]
PROTOCOL["adder3_scripts"] = _make_scripts(ADDER3_EVENTS, SCRIPT["count"], SCRIPT["events"], SCRIPT["wait_max"],
                                           SCRIPT["seed"] + 4, lambda e: all(k in e for k in ADDER3_EVENTS))
ADDER3_NAMES = {  # SUM3: the sum bit (A XOR B XOR C); CARRY3: the carry bit (two or three of them)
    "SUM3": {e: len(e) % 2 == 1 for e in ADDER3_EVENTS},
    "CARRY3": {e: len(e) >= 2 for e in ADDER3_EVENTS},
}

GATE_NAMES = {
    "AND": {"A": False, "B": False, "AB": True},
    "OR": {"A": True, "B": True, "AB": True},
    "XOR": {"A": True, "B": True, "AB": False},
    "A AND NOT B": {"A": True, "B": False, "AB": False},
    "B AND NOT A": {"A": False, "B": True, "AB": False},
}


def run_script(b, slot_nodes, m, script, slot_of, window, power=None, all_exits=False):
    """Play one script on a batch. Each event puts m orbs into the nodes of its slots
    (slot_of maps an event name to slot numbers), then `window` ticks are counted as its
    answer, then its wait. Returns (answer, wait) output sums, each (B, events): exit 0's. With
    all_exits (parts with several exits, 2026-12-02) each is (B, events, E), one column per exit."""
    B, N = b.B, b.N
    cols = slice(None) if all_exits else 0
    shape = (B, len(script)) if not all_exits else (B, len(script), b.W.shape[-1] - N)
    ans = np.zeros(shape, np.int64)
    quiet = np.zeros(shape, np.int64)
    base = power if power is not None else np.zeros((B, N), np.int64)
    for k, (ev, wait) in enumerate(script):
        x = base.copy()
        for s in slot_of[ev]:
            _put(x, slot_nodes[:, s], m)
        ans[:, k] = b.step(x)[:, cols]
        for _ in range(window - 1):
            ans[:, k] += b.step(base)[:, cols]
        for _ in range(wait):
            quiet[:, k] += b.step(base)[:, cols]
    return ans, quiet


def _filter_scripts(W, rules, rows_g, slot_nodes, m, scripts, judge, labels, power_node=None, window=None, boot=None):
    """Run every row through script 1, keep the rows that pass, run those through script 2,
    and so on. judge(ans, quiet, script) -> bool array (rows, labels). Returns the pass mask.
    Each script starts after the boot (PROTOCOL["boot"] quiet ticks; with power, the power
    warm-up instead). boot=0 repeats results made before the boot existed."""
    if boot is None:
        boot = PROTOCOL["boot"]
    ok = np.ones((len(rows_g), labels), bool)
    alive = np.arange(len(rows_g))
    for script in scripts:
        if not len(alive):
            break
        for part in _rows(len(alive)):
            idx = alive[part]
            b = Batch(W[rows_g[idx]], rules)
            power = None
            if power_node is not None:
                power = np.zeros((len(idx), b.N), np.int64)
                _put(power, power_node[idx], 1)
                for _ in range(SCRIPT["power_warm"]):
                    b.step(power)
            else:
                for _ in range(boot):
                    b.step()
            ans, quiet = run_script(b, slot_nodes[idx], m[idx], script, judge.slot_of, window, power)
            ok[idx] &= judge(ans, quiet, script)
        alive = alive[ok[alive].any(1)]
    return ok


def gates(W, rules, boot=None):
    G, N = W.shape[0], W.shape[1]
    pairs = [(a, b) for a in range(N) for b in range(N) if a != b]
    sizes = PROTOCOL["pulse_sizes"]
    combos = [(g, p, m) for g in range(G) for p in range(len(pairs)) for m in sizes]
    if not combos:
        return []
    gi, pi, ms = (np.array(c) for c in zip(*combos))
    nodes = np.array(pairs)[pi]
    names = list(GATE_NAMES)

    def judge(ans, quiet, script):
        on = ans > 0
        res = np.zeros((len(ans), len(names)), bool)
        silent = (quiet == 0).all(1)
        for j, nm in enumerate(names):
            want = np.array([GATE_NAMES[nm][ev] for ev, _ in script])
            res[:, j] = (on == want[None, :]).all(1) & silent
        return res
    judge.slot_of = {"A": (0,), "B": (1,), "AB": (0, 1)}

    ok = _filter_scripts(W, rules, gi, nodes, ms, PROTOCOL["gate_scripts"], judge, len(names),
                         window=SCRIPT["window"], boot=boot)
    hits = []
    for r, j in zip(*np.nonzero(ok)):
        hits.append({"kind": "gate", "name": names[j], "g": int(gi[r]),
                     "inputs": {"A": int(nodes[r, 0]), "B": int(nodes[r, 1])}, "pulse": int(ms[r])})
    return hits


def not_gate(W, rules, boot=None, not_test=None):
    """NOT: after a signal pulse into A the output stays silent for the whole answer window; with
    no signal there is output in it. Only the answer windows are judged. not_test "quiet" (the
    default, PROTOCOL["not_test"]): one input node, the protocol's quiet boot, no power, so the
    graph's own wells must make the clock. "power" (the old test): 1 orb per tick of power into P,
    after the power warm-up."""
    not_test = PROTOCOL["not_test"] if not_test is None else not_test
    G, N = W.shape[0], W.shape[1]
    sizes = PROTOCOL["pulse_sizes"]

    def judge(ans, quiet, script):
        want = np.array([ev == "-" for ev, _ in script])
        return ((ans > 0) == want[None, :]).all(1)[:, None]
    judge.slot_of = {"A": (0,), "-": ()}

    if not_test == "quiet":
        combos = [(g, a, m) for g in range(G) for a in range(N) for m in sizes]
        gi, ai, ms = (np.array(c) for c in zip(*combos))
        ok = _filter_scripts(W, rules, gi, ai[:, None], ms, PROTOCOL["not_scripts"], judge, 1,
                             window=SCRIPT["not_window"], boot=boot)
        return [{"kind": "not", "g": int(gi[r]), "inputs": {"A": int(ai[r])}, "pulse": int(ms[r]),
                 "not_test": "quiet"} for r in np.nonzero(ok[:, 0])[0]]
    if not_test != "power":
        raise ValueError(f"not_test must be 'quiet' or 'power', not {not_test!r}")
    pairs = [(p, a) for p in range(N) for a in range(N) if a != p]
    combos = [(g, p, m) for g in range(G) for p in range(len(pairs)) for m in sizes]
    gi, pi, ms = (np.array(c) for c in zip(*combos))
    pa = np.array(pairs)[pi]
    ok = _filter_scripts(W, rules, gi, pa[:, 1:], ms, PROTOCOL["not_scripts"], judge, 1,
                         power_node=pa[:, 0], window=SCRIPT["not_window"])
    return [{"kind": "not", "g": int(gi[r]), "inputs": {"P": int(pa[r, 0]), "A": int(pa[r, 1])},
             "pulse": int(ms[r]), "not_test": "power"} for r in np.nonzero(ok[:, 0])[0]]


def memory(W, rules, boot=None):
    G, N = W.shape[0], W.shape[1]
    if N < 3:
        return []
    perms = list(permutations(range(N), 3))
    sizes = PROTOCOL["pulse_sizes"]
    combos = [(g, p, m) for g in range(G) for p in range(len(perms)) for m in sizes]
    gi, pi, ms = (np.array(c) for c in zip(*combos))
    nodes = np.array(perms)[pi]

    def judge(ans, quiet, script):
        want, bit = [], 0
        for ev, _ in script:
            bit = 1 if ev == "S" else 0 if ev == "R" else bit
            want.append(ev == "Rd" and bit == 1)
        return (((ans > 0) == np.array(want)[None, :]).all(1) & (quiet == 0).all(1))[:, None]
    judge.slot_of = {"S": (0,), "R": (1,), "Rd": (2,)}

    ok = _filter_scripts(W, rules, gi, nodes, ms, PROTOCOL["memory_scripts"], judge, 1,
                         window=SCRIPT["window"], boot=boot)
    return [{"kind": "memory", "g": int(gi[r]),
             "inputs": {"S": int(nodes[r, 0]), "R": int(nodes[r, 1]), "Rd": int(nodes[r, 2])},
             "pulse": int(ms[r])} for r in np.nonzero(ok[:, 0])[0]]

# ---- protocol C: power + signal: amplifiers (still the weak, early-firing test) ------------
def power_signal(W, rules):
    G, N = W.shape[0], W.shape[1]
    warm, pmax = PROTOCOL["power_warm"], PROTOCOL["power_pmax"]
    L_amp, rec = PROTOCOL["amp_window"], PROTOCOL["recover_after"]
    sizes = PROTOCOL["pulse_sizes"]
    gi = np.repeat(np.arange(G), N)
    pw = np.tile(np.arange(N), G)
    hits = []
    for rows in _rows(len(gi), CHUNK // 16):
        b = Batch(W[gi[rows]], rules)
        n = len(rows)
        P = np.zeros((n, N), np.int64)
        _put(P, pw[rows], 1)
        for _ in range(warm):
            b.step(P)
        start = b.take(np.arange(n))  # the state at tick `warm`, to branch from
        snap = b.state_matrix()
        found = np.zeros(n, np.int64)
        base = np.zeros((n, pmax), np.int64)
        for k in range(1, pmax + 1):
            base[:, k - 1] = b.step(P)[:, 0]
            same = (b.state_matrix() == snap).all(1) & (found == 0)
            found[same] = k
        # branches: (warm row, signal node, size, offset)
        br = [(r, a, m, d) for r in range(n) if found[r] for a in range(N) if a != pw[rows][r]
              for m in sizes for d in range(min(int(found[r]), 4))]
        if not br:
            continue
        r_, a_, m_, d_ = map(np.array, zip(*br))
        c = start.take(r_)
        Pb = P[r_]
        span = 4 + max(L_amp, 16) + rec + pmax
        outs = np.zeros((len(br), span), np.int64)
        for t in range(span):
            x = Pb.copy()
            fire = d_ == t
            if fire.any():
                _put(x, a_, m_ * fire)
            outs[:, t] = c.step(x)[:, 0]
        p_ = found[r_]
        ar = np.arange(span)
        basel = base[r_[:, None], (ar[None, :] % p_[:, None])]  # what would have come out
        res = {}
        for i, (r, a, m, d) in enumerate(br):
            p = int(p_[i])
            o, bl = outs[i], basel[i]
            tail = slice(d + rec, d + rec + p)
            exact = np.array_equal(o[tail], bl[tail])
            shifted = exact or min_rotation(o[tail].tolist()) == min_rotation(bl[tail].tolist())
            extra = int(o[d : d + L_amp].sum() - bl[d : d + L_amp].sum())
            key = (r, a, m)
            s = res.setdefault(key, {"amp": True, "gain": None, "shift": False, "period": p})
            s["amp"] &= bool(extra > m and shifted)
            s["gain"] = extra / m if s["gain"] is None else min(s["gain"], extra / m)
            s["shift"] |= not exact
        for (r, a, m), s in res.items():
            g = int(gi[rows][r])
            info = {"g": g, "inputs": {"P": int(pw[rows][r]), "A": int(a)}, "pulse": m,
                    "power_period": s["period"], "falls_back_shifted": s["shift"]}
            if s["amp"]:
                hits.append({"kind": "amplifier", "gain": round(s["gain"], 3), **info})
    return hits


# ---- protocol E: counters (output once every c input pulses) -------------------------------
def counter(W, rules):
    G, N = W.shape[0], W.shape[1]
    sizes = PROTOCOL["pulse_sizes"]
    n_p, skip, gap = PROTOCOL["counter_pulses"], PROTOCOL["counter_skip"], PROTOCOL["counter_gap"]
    combos = [(g, a, m) for g in range(G) for a in range(N) for m in sizes]
    gi = np.array([c[0] for c in combos]); ai = np.array([c[1] for c in combos]); ms = np.array([c[2] for c in combos])
    hits = []
    for rows in _rows(len(combos)):
        b = Batch(W[gi[rows]], rules)
        win = np.zeros((len(rows), n_p), np.int64)
        for k in range(n_p):
            x = np.zeros((len(rows), N), np.int64)
            _put(x, ai[rows], ms[rows])
            win[:, k] += b.step(x)[:, 0]
            for _ in range(gap - 1):
                win[:, k] += b.step()[:, 0]
        on = win[:, skip:] > 0
        for r in np.nonzero(on.any(1) & ~on.all(1))[0]:
            seq = on[r].tolist()
            n = len(seq)
            for c in range(2, n // 2 + 1):
                if all(seq[i] == seq[i + c] for i in range(n - c)) and sum(seq[:c]) == 1:
                    rr = rows[r]
                    hits.append({"kind": "counter", "g": int(gi[rr]), "inputs": {"In": int(ai[rr])},
                                 "pulse": int(ms[rr]), "every": c,
                                 "out_per_count": int(win[r, skip:][on[r]].max())})
                    break
    return hits
