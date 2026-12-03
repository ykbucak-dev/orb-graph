"""Growing search: graphs start small and gain nodes over time, with species that keep variety.

Why: the long evolutionary run (evolve.py, 360 runs at 6 and 8 nodes) found no AND, XOR,
A AND NOT B, NOT or memory. Its scores stopped at the same values on every seed, for example
A AND NOT B at 0.833, which is the graph that answers A and ignores B. Every graph in the
population soon became a copy of that one easy answer, and a full-size random graph has so
many weights that a small change almost always makes it worse. That is a search that is stuck,
not one that is short of time. This search changes how it moves, in the spirit of NEAT
(Stanley and Miikkulainen, 2002):

1. Start small. Every graph begins with the input nodes plus one more node. A small graph has
   few weights, so the search can try most of its changes and climb as far as that size allows.

2. Grow by splitting an edge. The "add a node" change takes an edge i -> j of weight w, removes
   it, and puts a new node k in the middle: i -> k and k -> j, both of weight w. Node k's
   threshold is w, so whenever w orbs arrive it fires them on one tick later. The grown graph
   does almost exactly what its parent did (one tick slower on that path), so growing does not
   throw away what was learned; later changes can then make node k do something new.
   (An edge into the exit splits the same way: i -> k, k -> exit.)

3. Grow when stuck. The largest size allowed starts at the start size and goes up by one
   whenever the best score has not improved for `patience` generations, up to `max_n`.
   Below the allowed size, each new graph has a small chance (`p_grow`) of gaining a node.

4. Species keep variety. Graphs are sorted into species by their size and by *what they get
   right*: the share of right answers in each kind of moment (for A AND NOT B: "A alone",
   "B alone", "A and B", "the waits"), rounded to eighths. All the "answer A, ignore B" graphs
   land in one species; a graph that gets "A and B" right but something else wrong lands in
   another. Each species keeps its best graph unchanged and gets its own share of the next
   generation's children, so one easy answer can no longer fill the whole population, and a
   freshly grown graph (a new size, so a new species) gets a few generations to improve before
   it has to beat the old winners. Children are bred inside their own species only.

5. Seeds (2026-11-26, optional). Part of the first generation, and part of each generation's
   newcomers, can start from small hand-made pieces (orbgraph/pieces.py) instead of random
   graphs: the piece is copied in, its inputs on a random choice of the input nodes, then gets
   a few random weight changes (`seed_noise`). The first piece is the 7-node "B blocks A"
   blocker. Sizes up to the biggest seeded graph are allowed from the start.

The score is unchanged (evolve.py, Kayra's choice 2026-11-25: the random scripts with random
waits, balanced accuracy by group, 1.0 only for an exact pass), and hits are checked the same
way: pruned, then the plain numpy simulator on the official scripts and on fresh scripts.

How graphs are stored: every graph sits in an array of the largest size, max_n nodes, as
W[max_n, max_n + 1] (the last column is the exit, as everywhere else). A graph of size s uses
nodes 0..s-1 and the exit; every other row and column is 0. `compact` cuts out the real graph
(s, s + 1) and `embed` puts it back. Graphs are always scored at their real size, so a
3-node graph costs what a 3-node graph costs.

Rears (setting `rears` > 0, added 2026-11-26): every edge i -> j between nodes also has a rear,
where orbs pushed back from j to i land (sim.py: 0 = back into i, k + 1 = node k, -1 = the exit,
-2 = a drain). They are kept as max_n more columns after the exit, so a padded graph is
W[max_n, 2 max_n + 1] and a real one (s, 2s + 1), the form the compiled score reads. New random
graphs give REAR_START of their edges a random rear; each child has a `rears` chance of one rear
changing to a random value; splitting an edge moves its rear onto the new node's edge, so the
grown graph still behaves the same. With `rears` 0 nothing changes from before.

Wells (setting `wells` > 0, added 2026-11-26): a node can have a well, (n, k) = n orbs from the
reservoir every k ticks as one packet (sim.py). Wells are part of the layout, so a graph running on
its own wells is still self-sustained; the gate tests feed their inputs in, though, so every hit is
still blind-controlled ("orbs fed"). The two well columns come after the rear columns, so a padded
graph is W[max_n, 2 max_n + 3] and a real one (s, 2s + 3), the form the compiled score reads (with
`rears` 0 the rear columns stay 0: every pushback to the sender). New random graphs give each node
a well with chance WELL_START; each child has a `wells` chance of one node's well changing (half the
time removed, otherwise a random n in 1..K and k in 1..`well_k`); a node added by splitting an edge
starts with no well, and seeded pieces start with none. With `wells` 0 nothing changes from before:
not a single random number is drawn differently.

Edge delays (2026-11-30, Kayra's review of PR #19: "delays from {0, 1, 2} only" first): with
`delays` set to the delays allowed (it must hold 1, the plain edge), every graph also gets one delay
per edge after the well columns, so a padded graph is W[max_n, 3 max_n + 4] and a real one
(s, 3s + 4), the form the compiled score reads (rear and well columns stay 0 when those are off). A
fresh random graph gives each edge a random allowed delay with chance DELAY_START (else 1); each child
has a `p_delay` chance that one of its edges gets a random allowed delay; a node added by splitting
an edge i -> j takes i -> s with the old delay and s -> j with delay 1; pieces start with every delay
1. With `delays` empty nothing changes from before: not a single random number is drawn differently.
"""

import numpy as np
from numba import njit, prange

from . import evolve as E
from . import experiments as X
from . import controllers as C
from . import pieces as PC
from .sim import keep_code, push_code

DEFAULTS = {
    "pop": 1024,          # graphs per generation
    "gens": 1500,         # generations at most
    "start_n": None,      # start size; None = input nodes + 1
    "max_n": 8,           # largest size allowed
    "patience": 60,       # generations without a better best score before the allowed size grows
    "p_grow": 0.03,       # chance that a child gains a node (when below the allowed size)
    "p_cross": 0.5,       # chance that a child mixes two parents of its species
    "credit_step": 0.1,   # partial credit (only with credit=): an exact graph scores 1 + credit_step x its share of the standard
    "levels": 8,          # species: each group's share right is rounded to 1/levels
    "max_species": 40,    # only the best species have children
    "pressure": 2.0,      # children per species grow with (best score in species - 0.5) ** pressure
    "immigrants": 0.03,   # share of fresh random graphs each generation (at sizes allowed so far)
    "seeds": [],          # pieces (orbgraph/pieces.py) some graphs start from, e.g. ["blocker"]; [] = none
    "seed_share": 0.5,    # share of the first generation (and of each generation's newcomers) made from a piece
    "seed_noise": 2,      # weight changes made to each placed piece (0 = an exact copy)
    "gradual": False,     # the gradual score (evolve.GRADUAL): less output where silence is wanted earns credit
    "rears": 0.0,         # chance that a child changes one rear; 0 = no rears (every pushback goes to the sender)
    "wells": 0.0,         # chance that a child changes one node's well; 0 = no wells
    "well_k": 4,          # a well pumps at most every well_k ticks (k in 1..well_k); its n is 1..K
    "boot": None,         # quiet ticks before every script; None = experiments.PROTOCOL["boot"] (0 = before 2026-11-26)
    "delays": (),         # the edge delays allowed, e.g. (0, 1, 2); () = no delays (every edge delay 1, as before)
    "p_delay": 0.3,       # chance that a child changes one edge's delay (only with delays)
}

REAR_START = 0.6  # share of edges with a random rear in a fresh random graph (the bounce study's choice)
WELL_START = 0.2  # chance that a node of a fresh random graph has a well (when wells are on)
DELAY_START = 0.5  # chance that an edge of a fresh random graph gets a random allowed delay (else 1)


# ---- storage: the padded array and the real graph -----------------------------------------------
def has_delays(W):
    """True if the graph array carries rear, well and delay columns: (..., n, 3n + 4)."""
    return W.shape[-1] == 3 * W.shape[-2] + 4


def has_wells(W):
    """True if the graph array carries rear and well columns: (..., n, 2n + 3), or (..., n, 3n + 4) with delays."""
    return W.shape[-1] == 2 * W.shape[-2] + 3 or has_delays(W)


def has_rears(W):
    """True if the graph array carries rear columns: (..., n, 2n + 1), or (..., n, 2n + 3) with wells."""
    return W.shape[-1] == 2 * W.shape[-2] + 1 or has_wells(W)


def width(n, rears=False, wells=False, delays=False):
    """Columns of a graph array with n rows: weights and exit, then rears, then the two well columns,
    then the delays (one per weight column)."""
    return 3 * n + 4 if delays else 2 * n + 3 if wells else 2 * n + 1 if rears else n + 1


def columns(s, max_n, rears=False, wells=False, delays=False):
    """The columns a graph of size s uses in a padded array: its nodes and the exit (and, with
    rears, the rears of its edges into its nodes; with wells, also the two well columns; with
    delays, the delays of its edges into its nodes and the exit)."""
    c = np.r_[np.arange(s), max_n]
    if rears or wells or delays:
        c = np.r_[c, max_n + 1 + np.arange(s)]
    if wells or delays:
        c = np.r_[c, 2 * max_n + 1, 2 * max_n + 2]
    if delays:
        c = np.r_[c, 2 * max_n + 3 + np.arange(s), 3 * max_n + 3]
    return c


def delay_col(c, n):
    """The delay column of weight column c (a node, or the exit at c = n) in an array with n rows."""
    return 2 * n + 3 + c


def compact(Wp, s):
    """Padded (..., max_n, max_n + 1) -> the real graph (..., s, s + 1); with rears
    (..., max_n, 2 max_n + 1) -> (..., s, 2s + 1); with wells (..., max_n, 2 max_n + 3) -> (..., s, 2s + 3)."""
    max_n = Wp.shape[-2]
    return Wp[..., :s, :][..., columns(s, max_n, has_rears(Wp), has_wells(Wp), has_delays(Wp))]


def embed(Wc, max_n):
    """The real graph -> padded, zeros elsewhere (the reverse of compact)."""
    s = Wc.shape[-2]
    r, w, d = has_rears(Wc), has_wells(Wc), has_delays(Wc)
    out = np.zeros(Wc.shape[:-2] + (max_n, width(max_n, r, w, d)), Wc.dtype)
    out[..., :s, columns(s, max_n, r, w, d)] = Wc
    return out


def rears_of(W):
    """Only the rear columns, padded or real (None if the array has none)."""
    n = W.shape[-2]
    return W[..., n + 1: 2 * n + 1] if has_rears(W) else None


def wells_of(W):
    """Only the two well columns (n, k) per node, padded or real (None if the array has none)."""
    n = W.shape[-2]
    return W[..., 2 * n + 1: 2 * n + 3] if has_wells(W) else None


def delays_of(W):
    """Only the delay columns (one per weight column), padded or real (None if the array has none)."""
    n = W.shape[-2]
    return W[..., 2 * n + 3:] if has_delays(W) else None


def weights_of(W):
    """Only the weight columns (nodes and exit), padded or real."""
    return W[..., : W.shape[-2] + 1]


def is_valid(Wp, sizes, K, well_k=None, delays=None):
    """True if every graph uses only its own nodes and the exit, with weights 0..K (and rears
    that point at its own nodes, the exit, a drain or the sender; and wells that are either none,
    (0, 0), or n in 1..K and k in 1..well_k; and delays, on its own edges, from the allowed ones)."""
    max_n = Wp.shape[1]
    Wt = weights_of(Wp)
    if (Wt < 0).any() or (Wt > K).any():
        return False
    for s in np.unique(sizes):
        rows = Wp[sizes == s]
        if rows[:, s:, :].any() or rows[:, :, s:max_n].any():
            return False
        if has_rears(Wp):
            rr = rows[:, :, max_n + 1: 2 * max_n + 1]
            if rr[:, :, s:].any() or (rr < -2).any() or (rr > s).any():
                return False
    wl = wells_of(Wp)
    if wl is not None:
        n, k = wl[..., 0], wl[..., 1]
        if ((n > 0) != (k > 0)).any() or (n < 0).any() or (n > K).any() or (k < 0).any():
            return False
        if well_k is not None and (k > well_k).any():
            return False
    if has_delays(Wp):
        for s in np.unique(sizes):
            dc = delays_of(compact(Wp[sizes == s], int(s)))
            if (dc < 0).any() or (delays is not None and not np.isin(dc, list(delays)).all()):
                return False
    return True


# ---- the score, with the share right per group ----------------------------------------------------
def _make_group_scorer(N, L=0):
    """evolve.py's score (the very same compiled function), also handing back the share right in
    each group, which is what sorts graphs into species. L > 0: graphs with edge delays (rings of
    L slots, evolve._score_one_d)."""
    RL = max(L, 2)
    RC = N + 1 if L else N

    @njit
    def part(Ms, pulses, lo, hi, out, shares, pushback, keep, use_power, warm, ev, wt, want, grp, gwant, quiet,
             window):
        T = np.zeros(N, np.int64)
        stored = np.zeros(N, np.int64)
        FL = np.zeros((RL, N, N), np.int64)
        BF = np.zeros((RL, N, N), np.int64)
        RT = np.zeros((RL, RC), np.int64)
        base = np.zeros(N, np.int64)
        x = np.zeros(N, np.int64)
        s0 = np.zeros(N, np.int64)
        f0 = np.zeros((RL, N, N), np.int64)
        b0 = np.zeros((RL, N, N), np.int64)
        r0 = np.zeros((RL, RC), np.int64)
        Q = np.zeros(N, np.int64)
        q0 = np.zeros(N, np.int64)
        G = gwant.shape[0]
        g_ok = np.zeros(G, np.int64)
        g_n = np.zeros(G, np.int64)
        for g in range(lo, hi):
            if L:
                out[g] = E._score_one_d(Ms[g], N, pushback, keep, pulses[g], use_power, warm, ev, wt, want, grp,
                                        gwant, quiet, window, T, stored, FL, BF, RT, base, x, s0, f0, b0, r0, g_ok,
                                        g_n, Q, q0)
            else:
                out[g] = E._score_one(Ms[g], N, pushback, keep, pulses[g], use_power, warm, ev, wt, want, grp,
                                      gwant, quiet, window, T, stored, FL, BF, RT, base, x, s0, f0[0], b0[0], r0[0],
                                      g_ok, g_n, Q, q0)
            for k in range(G):
                shares[g, k] = g_ok[k] / g_n[k] if g_n[k] > 0 else -1.0

    @njit(parallel=True)
    def every(Ms, pulses, out, shares, pushback, keep, use_power, warm, ev, wt, want, grp, gwant, quiet, window,
              parts):
        n = Ms.shape[0]
        per = (n + parts - 1) // parts
        for c in prange(parts):
            part(Ms, pulses, min(n, c * per), min(n, (c + 1) * per), out, shares, pushback, keep, use_power,
                 warm, ev, wt, want, grp, gwant, quiet, window)

    return every


_GROUP_SCORERS = {}


def score_groups(Wc, pulses, rules, pk):
    """Score real-size graphs (P, s, s + 1), or with rears, wells and delays (P, s, 3s + 4): (scores (P,),
    share right per group (P, G); -1 = group unseen)."""
    s = Wc.shape[1]
    L = E.ring_of(Wc) if len(Wc) else 0
    if (s, L) not in _GROUP_SCORERS:
        _GROUP_SCORERS[(s, L)] = _make_group_scorer(s, L)
    Ms = np.ascontiguousarray(Wc, np.int64)
    out = np.zeros(len(Ms))
    shares = np.zeros((len(Ms), len(pk["gwant"])))
    if len(Ms):
        _GROUP_SCORERS[(s, L)](Ms, np.ascontiguousarray(pulses, np.int64), out, shares, push_code(rules),
                               keep_code(rules), pk["power"], pk["warm"], pk["ev"], pk["wt"], pk["want"], pk["grp"],
                               pk["gwant"], pk["quiet"], pk["window"], min(len(Ms), 64))
    return out, shares


def score_padded(Wp, sizes, pulses, rules, pk):
    """Score a mixed-size population, each size group at its real size."""
    fit = np.zeros(len(Wp))
    shares = np.zeros((len(Wp), len(pk["gwant"])))
    for s in np.unique(sizes):
        sel = np.nonzero(sizes == s)[0]
        fit[sel], shares[sel] = score_groups(compact(Wp[sel], s), pulses[sel], rules, pk)
    return fit, shares


# ---- changes ----------------------------------------------------------------------------------------
def random_graphs(rng, P, s, max_n, K, zero=0.6, rears=False, wells=0, delays=()):
    """P random graphs of size s, padded. With rears, REAR_START of the edges get a random rear.
    With wells (the largest k, well_k; 0 = no wells), each node gets a well with chance WELL_START,
    n in 1..K and k in 1..wells; the array then has rear columns too (all 0 without rears).
    With delays (the allowed ones), each edge gets a random allowed delay with chance DELAY_START,
    else 1; the array then has rear and well columns too (all 0 when those are off)."""
    W = E.random_graphs(rng, P, s, K, zero)
    if rears:
        R = rng.integers(-2, s + 1, (P, s, s))
        R[rng.random((P, s, s)) >= REAR_START] = 0
        W = np.concatenate([W, R], axis=2)
    if wells:
        if not rears:
            W = np.concatenate([W, np.zeros((P, s, s), W.dtype)], axis=2)
        n = rng.integers(1, K + 1, (P, s))
        k = rng.integers(1, wells + 1, (P, s))
        off = rng.random((P, s)) >= WELL_START
        n[off], k[off] = 0, 0
        W = np.concatenate([W, n[..., None], k[..., None]], axis=2)
    if delays:
        if not rears and not wells:
            W = np.concatenate([W, np.zeros((P, s, s), W.dtype)], axis=2)
        if not wells:
            W = np.concatenate([W, np.zeros((P, s, 2), W.dtype)], axis=2)
        D = rng.choice(np.array(delays, np.int64), (P, s, s + 1))
        D[rng.random((P, s, s + 1)) >= DELAY_START] = 1
        W = np.concatenate([W, D], axis=2)
    return embed(W, max_n)


def mutate_weights(rng, Wp, s, K):
    """evolve.py's weight change (one to three weights to a new value in 0..K, half the time 0),
    on the real graph only. Setting a 0 weight to 1..K adds an edge; setting one to 0 removes it."""
    Wc = compact(Wp, s)
    P, C = len(Wc), s + 1
    for k in range(3):
        rows = np.arange(P)
        if k:
            rows = rows[rng.random(P) < 0.5]
        i = rng.integers(0, s, len(rows))
        j = rng.integers(0, C, len(rows))
        v = rng.integers(1, K + 1, len(rows))
        v[rng.random(len(rows)) < 0.5] = 0
        Wc[rows, i, j] = v
    return embed(Wc, Wp.shape[1])


def mutate_rears(rng, Wp, s, p):
    """Each graph, with chance p: one rear (of a random pair i, j of its nodes) gets a random
    value: the sender, one of its nodes, the exit or a drain."""
    Wc = compact(Wp, s)
    rows = np.nonzero(rng.random(len(Wc)) < p)[0]
    i = rng.integers(0, s, len(rows))
    j = rng.integers(0, s, len(rows))
    Wc[rows, i, s + 1 + j] = rng.integers(-2, s + 1, len(rows))
    return embed(Wc, Wp.shape[1])


def mutate_wells(rng, Wp, s, p, K, well_k):
    """Each graph, with chance p: one of its nodes gets a new well. Half the time the well is
    removed (n = k = 0), otherwise it gets a random n in 1..K and k in 1..well_k."""
    Wc = compact(Wp, s)
    rows = np.nonzero(rng.random(len(Wc)) < p)[0]
    i = rng.integers(0, s, len(rows))
    n = rng.integers(1, K + 1, len(rows))
    k = rng.integers(1, well_k + 1, len(rows))
    off = rng.random(len(rows)) < 0.5
    n[off], k[off] = 0, 0
    Wc[rows, i, 2 * s + 1] = n
    Wc[rows, i, 2 * s + 2] = k
    return embed(Wc, Wp.shape[1])


def mutate_delays(rng, Wp, s, p, delays):
    """Each graph, with chance p: one of its edges (into a node or the exit) gets a random allowed delay."""
    Wc = compact(Wp, s)
    rows = np.nonzero(rng.random(len(Wc)) < p)[0]
    i = rng.integers(0, s, len(rows))
    j = rng.integers(0, s + 1, len(rows))
    Wc[rows, i, 2 * s + 3 + j] = rng.choice(np.array(delays, np.int64), len(rows))
    return embed(Wc, Wp.shape[1])


def split_edge(rng, W, s):
    """Add node s to one padded graph W of size s by splitting an edge i -> j of weight w into
    i -> s -> j (both w). With no edge at all, the new node gets one edge in and one out, weight 1.
    The new node starts with no well (its row was padding), and wells elsewhere stay where they are.
    Returns a new array; the graph's size is now s + 1."""
    max_n = W.shape[0]
    W = W.copy()
    cols = columns(s, max_n)
    edges = [(i, j) for i in range(s) for j in cols if W[i, j] > 0]
    if edges:
        i, j = edges[rng.integers(len(edges))]
        w = W[i, j]
        W[i, j] = 0
    else:
        i, j, w = rng.integers(s), cols[rng.integers(len(cols))], 1
    W[i, s] = w
    W[s, j] = w
    if has_rears(W) and j < max_n:  # the bounce from j now goes to node s: give it i's old rear
        W[s, max_n + 1 + j] = W[i, max_n + 1 + j]
        W[i, max_n + 1 + j] = 0
    if has_delays(W):  # node s's edges are plain (delay 1); i -> s keeps the old edge's delay
        old = W[i, delay_col(j, max_n)]
        for c in list(range(s + 1)) + [max_n]:
            W[s, delay_col(c, max_n)] = 1
        W[:s, delay_col(s, max_n)] = 1
        W[i, delay_col(s, max_n)] = old
    return W


def seeded_graphs(rng, n, names, n_in, min_s, max_n, K, noise, rears=False, wells=False, delays=False):
    """n graphs that start from pieces: each picks one of the named pieces, puts its inputs on a
    random choice of the graph's input nodes (so the blocker can land as "B blocks A" or as
    "A blocks B"), then gets `noise` rounds of evolve.py's weight change. Returns (W, sizes, pulses).
    With rears, the graphs get rear columns, every rear on the sender (pieces have none); with wells,
    well columns too, with no well anywhere (pieces have none); with delays, every delay 1."""
    W = np.zeros((n, max_n, width(max_n, rears, wells, delays)), np.int64)
    sizes = np.zeros(n, np.int64)
    pulses = np.zeros(n, np.int64)
    for r in range(n):
        name = names[rng.integers(len(names))]
        piece = PC.PIECES[name]
        s = max(min_s, PC.size_with(name, n_in))
        inputs = rng.permutation(n_in)[:piece["n_in"]]
        W[r, :, : max_n + 1] = PC.place(name, n_in, s, max_n, inputs)
        if delays:
            W[r, :s, [delay_col(c, max_n) for c in list(range(s)) + [max_n]]] = 1
        sizes[r], pulses[r] = s, piece["pulse"]
    for s in np.unique(sizes):
        sel = np.nonzero(sizes == s)[0]
        for _ in range(noise):
            W[sel] = mutate_weights(rng, W[sel], int(s), K)
    return W, sizes, pulses


def check_seeds(names, n_in, max_n, K):
    for name in names:
        if name not in PC.PIECES:
            raise ValueError(f"unknown piece {name!r}; choose from {list(PC.PIECES)}")
        p = PC.PIECES[name]
        if p["n_in"] > n_in:
            raise ValueError(f"piece {name!r} has {p['n_in']} inputs, the target only {n_in}")
        if PC.size_with(name, n_in) > max_n:
            raise ValueError(f"piece {name!r} needs {PC.size_with(name, n_in)} nodes; raise max_n")
        if p["weights"].max() > K:
            raise ValueError(f"piece {name!r} has weights up to {p['weights'].max()}; raise K")


# ---- species -----------------------------------------------------------------------------------------
def species_of(sizes, shares, levels):
    """A species number per graph: same size and same shares right (rounded to 1/levels)."""
    keys = np.concatenate([sizes[:, None], np.round(shares * levels)], axis=1)
    _, inv = np.unique(keys, axis=0, return_inverse=True)
    return inv.ravel()


def allocate(weights, n):
    """Split n children between species in proportion to weights (largest remainders), each >= 0."""
    raw = weights / weights.sum() * n
    out = np.floor(raw).astype(np.int64)
    rest = n - out.sum()
    if rest > 0:
        out[np.argsort(-(raw - out), kind="stable")[:rest]] += 1
    return out


# ---- the search ----------------------------------------------------------------------------------------
def grow(target, rules, K, seed=0, log=None, stop_early=True, max_hits=20, check=None, ready=None, credit=None,
         **settings):
    """One run of the growing search. Settings are DEFAULTS, overridden by keyword.
    check(gen, W, sizes) is called on every generation's population (the tests use it).
    ready: the stop rule (Kayra, 2026-11-30). None (the old rule) stops at the first generation that
    holds an exact graph. A function ready(hit) -> bool stops only at a generation holding an exact graph
    that ready() accepts (run_grow.py passes "ready to chain"); exact graphs it turns down are kept as
    hits (up to max_hits) and the run goes on. The score is the same either way. Each distinct pruned
    graph is asked once.
    credit: partial credit for the standard (Kayra, 2026-11-30, the roadmap's next step after the stop
    rule). A function credit(hit) -> (share, ready): share in [0, 1] is how much of the standard the
    exact graph's library candidate meets, ready as above. Only exact graphs are asked; their score for
    selection becomes 1 + credit_step x share (graphs that aren't exact keep their score, so they stay
    below every exact one), and the run stops only at a ready hit (credit replaces ready). The curves
    still show the plain score.
    Returns the curves (best score, allowed size, size of the best graph, number of species per
    generation), when the allowed size grew, the hits (pruned and checked) and the best graph."""
    cfg = dict(DEFAULTS, **settings)
    rng = np.random.default_rng(seed)
    cfg["boot"] = E.boot_of(cfg["boot"])
    pk = E.packed(target, gradual=cfg["gradual"], boot=cfg["boot"])
    pulse_sizes = np.array(X.PROTOCOL["pulse_sizes"])
    n_in = len(pk["names"])
    start_n = cfg["start_n"] or n_in + 1
    max_n, pop = cfg["max_n"], cfg["pop"]
    if not n_in <= start_n <= max_n:
        raise ValueError(f"need {n_in} <= start_n <= max_n (got {start_n}, {max_n})")
    cfg["start_n"], cfg["n_in"] = start_n, n_in
    cfg["seeds"] = list(cfg["seeds"])
    allowed = start_n

    rears = cfg["rears"] > 0
    wells = cfg["well_k"] if cfg["wells"] > 0 else 0
    if cfg["wells"] > 0 and cfg["well_k"] < 1:
        raise ValueError("well_k must be 1 or more when wells are on")
    delays = tuple(int(d) for d in cfg["delays"])
    cfg["delays"] = list(delays)
    if delays and (1 not in delays or min(delays) < 0):
        raise ValueError("delays must hold 1 (the plain edge) and be 0 or more")
    W = random_graphs(rng, pop, start_n, max_n, K, rears=rears, wells=wells, delays=delays)
    sizes = np.full(pop, start_n, np.int64)
    pulses = rng.choice(pulse_sizes, pop)
    if cfg["seeds"]:
        # some graphs start from pieces; sizes up to the biggest piece are allowed from the start
        check_seeds(cfg["seeds"], n_in, max_n, K)
        n_seed = int(round(pop * cfg["seed_share"]))
        W[:n_seed], sizes[:n_seed], pulses[:n_seed] = seeded_graphs(
            rng, n_seed, cfg["seeds"], n_in, start_n, max_n, K, cfg["seed_noise"], rears, wells > 0, bool(delays))
        allowed = max(allowed, int(sizes.max()))
    curves = {"best": [], "allowed": [], "best_size": [], "species": []}
    grew_at, perfect, best = [], {}, None
    since, top = 0, -1.0
    scored = 0
    seen, verdicts, found_ready = {}, {}, False
    judge = credit or ready

    def make_hit(small, p, g):
        hit = {"target": target, "N": int(small.shape[0]), "K": K, "pulse": p, "generation": g,
               "weights": weights_of(small).tolist(), "inputs": dict(zip(pk["names"], range(n_in))),
               **E.checked(small, p, rules, target, cfg["boot"])}
        if rears:
            hit["rears"] = rears_of(small).tolist()
        if wells:
            hit["wells"] = wells_of(small).tolist()
            hit["runs_on_wells"] = bool((wells_of(small)[:, 0] > 0).any())
        elif delays:  # the delay columns come with well columns; keep them only when a well is used
            if (wells_of(small)[:, 0] > 0).any():
                hit["wells"] = wells_of(small).tolist()
        if delays:
            hit["delays"] = delays_of(small).tolist()
            if rears_of(small).any() and not rears:
                hit["rears"] = rears_of(small).tolist()
        # the test feeds its inputs (and any power) in as orbs, so a hit is blind-controlled even when
        # it also runs on its own wells (wells are layout, they add no label of their own)
        hit.update(C.record(orbs_fed=True))
        return hit
    for g in range(cfg["gens"]):
        if check:
            check(g, W, sizes)
        fit, shares = score_padded(W, sizes, pulses, rules, pk)
        scored += len(W)
        sel = fit.copy()  # the score selection uses: the plain score, plus partial credit for exact graphs
        for r in np.nonzero(fit == 1.0)[0]:
            Wc = compact(W[r], sizes[r])
            key = (Wc.tobytes(), int(pulses[r]))
            if judge is None:
                if key not in perfect and len(perfect) < max_hits:
                    perfect[key] = (Wc.copy(), int(pulses[r]), g)
                continue
            if key not in seen:
                small = E.prune(Wc, int(pulses[r]), rules, pk)
                skey = seen[key] = (small.tobytes(), int(pulses[r]))
                if skey not in verdicts:
                    h = make_hit(small, int(pulses[r]), g)
                    verdicts[skey] = tuple(credit(h)) if credit else (None, bool(ready(h)))
                ok = bool(verdicts[skey][1])
                found_ready |= ok
                if ok or len(perfect) < max_hits:
                    perfect[key] = (Wc.copy(), int(pulses[r]), g)
            if credit:
                sel[r] = 1.0 + cfg["credit_step"] * float(verdicts[seen[key]][0])
        # everyone in order: best score first; equal scores, fewer orbs, then fewer nodes, first
        order = np.lexsort((sizes, weights_of(W).sum((1, 2)), -sel))
        pos = np.empty(len(W), np.int64)
        pos[order] = np.arange(len(W))
        b = int(order[0])
        if best is None or fit[b] > best[2]:
            best = (compact(W[b], sizes[b]).copy(), int(pulses[b]), float(fit[b]))
        sp = species_of(sizes, shares, cfg["levels"])
        curves["best"].append(float(fit[b]))
        if credit:
            curves.setdefault("best_with_credit", []).append(float(sel[b]))
        curves["allowed"].append(int(allowed))
        curves["best_size"].append(int(sizes[b]))
        curves["species"].append(int(sp.max() + 1))
        if log and (g % 25 == 0 or g == cfg["gens"] - 1):
            log(f"    gen {g:4d}: best {fit[b]:.3f} (size {sizes[b]}), mean {fit.mean():.3f}, "
                f"{sp.max() + 1} species, sizes allowed up to {allowed}, perfect so far {len(perfect)}")
        if stop_early and (found_ready if judge else perfect):
            break
        # grow when stuck
        if sel[b] > top + 1e-12:
            top, since = float(sel[b]), 0
        else:
            since += 1
            if since >= cfg["patience"] and allowed < max_n:
                allowed += 1
                since = 0
                grew_at.append(g)
                if log:
                    log(f"    gen {g:4d}: no better score for {cfg['patience']} generations, sizes now allowed up to {allowed}")
        W, sizes, pulses = _next_generation(rng, W, sizes, pulses, pos, sel, sp, allowed, K, pulse_sizes, cfg)

    hits, seen = [], set()
    for Wc, p, g in perfect.values():
        small = E.prune(Wc, p, rules, pk)
        key = (small.tobytes(), p)
        if key in seen:
            continue
        seen.add(key)
        hits.append(make_hit(small, p, g))
    return {"curves": curves, "grew_at": grew_at, "hits": hits, "scored": scored,
            "stopped_at_ready": found_ready, "ready_asked": len(verdicts),
            "generations": len(curves["best"]), "settings": cfg,
            "best": {"weights": weights_of(best[0]).tolist(), "N": int(best[0].shape[0]), "pulse": best[1],
                     "score": best[2], "groups": E.groups(best[0], best[1], rules, pk),
                     **({"rears": rears_of(best[0]).tolist()} if rears else {}),
                     **({"wells": wells_of(best[0]).tolist()} if wells else {}),
                     **({"delays": delays_of(best[0]).tolist()} if delays else {})}}


def _next_generation(rng, W, sizes, pulses, pos, fit, sp, allowed, K, pulse_sizes, cfg):
    """pos: each graph's place when the whole population is put in order (0 = the best)."""
    pop, max_n = len(W), W.shape[1]
    # each species' members, best first; species in order of their best member
    by = np.lexsort((pos, sp))
    members = np.split(by, np.cumsum(np.bincount(sp))[:-1])
    head = np.array([pos[m[0]] for m in members])
    keep = np.argsort(head, kind="stable")[:min(cfg["max_species"], pop // 2)]
    # every kept species' best graph goes on unchanged
    champs = np.array([members[k][0] for k in keep])
    n_imm = int(pop * cfg["immigrants"])
    n_kids = pop - len(champs) - n_imm
    weight = np.maximum(np.array([fit[members[k][0]] for k in keep]) - 0.5, 1e-3) ** cfg["pressure"]
    share = allocate(weight, n_kids)

    out_W, out_s, out_p = [W[champs]], [sizes[champs]], [pulses[champs]]
    for k, n in zip(keep, share):
        if n == 0:
            continue
        m = members[k]
        s = int(sizes[m[0]])
        # tournaments of 2 inside the species (members are sorted best first, so the lower index wins)
        a = m[rng.integers(0, len(m), (n, 2)).min(1)]
        c = m[rng.integers(0, len(m), (n, 2)).min(1)]
        kids = W[a].copy()
        cross = rng.random(n) < cfg["p_cross"]
        rows = rng.random((n, max_n)) < 0.5
        kids[cross] = np.where(rows[cross][:, :, None], W[a][cross], W[c][cross])
        kids = mutate_weights(rng, kids, s, K)
        if cfg["rears"] > 0:
            kids = mutate_rears(rng, kids, s, cfg["rears"])
        if cfg["wells"] > 0:
            kids = mutate_wells(rng, kids, s, cfg["wells"], K, cfg["well_k"])
        if cfg["delays"]:
            kids = mutate_delays(rng, kids, s, cfg["p_delay"], cfg["delays"])
        kid_p = pulses[a].copy()
        flip = rng.random(n) < 0.1
        kid_p[flip] = rng.choice(pulse_sizes, flip.sum())
        kid_s = np.full(n, s, np.int64)
        if s < allowed:
            for r in np.nonzero(rng.random(n) < cfg["p_grow"])[0]:
                kids[r] = split_edge(rng, kids[r], s)
                kid_s[r] = s + 1
        out_W.append(kids)
        out_s.append(kid_s)
        out_p.append(kid_p)
    n_seed = int(round(n_imm * cfg["seed_share"])) if cfg["seeds"] else 0
    if n_seed:  # some newcomers are fresh copies of the pieces
        Ws, ss, ps = seeded_graphs(rng, n_seed, cfg["seeds"], cfg["n_in"], cfg["start_n"], max_n, K,
                                   cfg["seed_noise"], cfg["rears"] > 0, cfg["wells"] > 0, bool(cfg["delays"]))
        out_W.append(Ws)
        out_s.append(ss)
        out_p.append(ps)
    if n_imm - n_seed:
        imm_s = rng.integers(cfg["start_n"], allowed + 1, n_imm - n_seed)
        for s in np.unique(imm_s):
            n = int((imm_s == s).sum())
            out_W.append(random_graphs(rng, n, int(s), max_n, K, rears=cfg["rears"] > 0,
                                       wells=cfg["well_k"] if cfg["wells"] > 0 else 0, delays=tuple(cfg["delays"])))
            out_s.append(np.full(n, s, np.int64))
            out_p.append(rng.choice(pulse_sizes, n))
    return np.concatenate(out_W), np.concatenate(out_s), np.concatenate(out_p)
