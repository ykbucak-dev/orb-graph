"""The orb graph simulator: many graphs at once, as numpy arrays.

A graph has N nodes and E exits. Each node holds a whole number of stored orbs.
Each node i has a weight (a "give") towards every node j and every exit:
W[i, j] for j < N is the edge i -> j, and W[i, N + e] is the edge i -> exit e.
An exit swallows what reaches it, counts it (that is the output), and hands it
back to the reservoir.

The threshold of a node is the sum of its outgoing weights. A node with
threshold 0 never fires and keeps everything that reaches it.

One tick, for every graph in the batch at the same time:

1. Inputs and wells: the scheduled input orbs are taken from the reservoir.
   - inputs "drop" (the old rule): they are added straight into the input nodes'
     stored orbs, skipping the landing rules.
   - inputs "inlet" (2026-11-26): each input arrives at its node as one packet from
     outside and lands in step 2 like any other packet (it can be refused, and a refused
     inlet packet goes back to the reservoir).
   - wells (part of the graph, 2026-11-26): node i with well (n, k) takes n orbs from the
     reservoir on ticks k-1, 2k-1, 3k-1, ... (counted from the start of the run), as one
     packet from outside, landing in step 2 like an inlet packet. k = 1 means every tick.
2. Landing: every orb sent last tick arrives.
   - pushback on: room = threshold - stored (never below 0). If the arrivals
     fill the room, the node will explode this tick, and the excess
     (arrivals - room) is pushed back: each sender's batch gets back
     floor(excess * batch / all arrivals). Pushed-back orbs return to their
     sender and land there next tick as "returned" orbs. Returned orbs count
     toward room but are never pushed back again (bounces never chain).
     Orbs rounding can't assign stay in the node.
   - pushback off: every arrival is simply added.
   - rears (optional, a table R[i, j] per edge, added 2026-11-26): orbs pushed back from j
     to sender i don't have to go back into i. R[i, j] says where they land, as in the
     game, where pushed-back orbs swing around the sender into its rear cell:
       SENDER (0)  back into i, as "returned" orbs (the old rule, and the default);
       node k (k + 1)  into node k next tick, as a "bounce": a packet like any arrival.
                   If k can't take it, it goes back into i as returned orbs (a bounce
                   never chains). One sender's bounces landing on the same node in the
                   same tick travel as one packet;
       EXIT (-1)   into exit 0 at once (counted as output);
       DRAIN (-2)  back to the reservoir at once (not counted).
   - overflow "share" (the old rule): the floor(...) shares above (inlet and well packets get
     their share pushed back too, into the reservoir).
   - overflow "fit" (Kayra, 2026-11-26: exact, no rounding and no tiebreak): returned orbs
     always go in. If everything arriving fits the room, it all goes in. If not, every
     batch, bounce, inlet input and well pump is a whole packet, and packets are looked at from the biggest size
     down: if all the packets of one size fit in the room that is left, they go in;
     if not, they all go back (a fired batch to its rear, a bounce to its sender), and
     the next smaller size gets its turn. Equal packets always share one fate, so there
     is no tiebreak, and nothing is ever split, so there is no rounding.
3. Firing: every node with threshold > 0 and stored >= threshold fires once:
   it sends each edge its weight and loses its threshold. Sent orbs land next
   tick; orbs sent to an exit are counted now and go back to the reservoir.
   - keep_excess off (only meaningful with pushback off): whatever a firing
     node still holds after firing spills back into the reservoir.
4. Leak (off unless leak > 0, added 2026-11-26): a node with threshold > 0 is
   "quiet" on a tick when it received nothing (no input, no arrival, no returned
   orbs) and did not fire. After `leak` quiet ticks in a row, a node still
   holding orbs gives them back to the reservoir:
   - leak_mode "all": all its stored orbs at once.
   - leak_mode "one": one orb, and the quiet count starts again, so it loses one
     orb every `leak` quiet ticks.
   Any tick where it receives or fires sets the quiet count back to 0.

5. Edge delays (optional, a table D[i, c] per edge like W, Kayra's design of 2026-11-27, built
   2026-11-30). With no D every delay is 1 and the tick is exactly the one above.
   - delay 1: the packet lands next tick; delay d > 1: it lands d ticks after its sender fired, so
     a long edge holds up to d packets at once (a queue per edge: the batch keeps L = max delay + 1
     slots, one per coming tick);
   - delay 0: the packet lands in the same tick, in waves: firing (wave 0) as in step 3, then the
     delay-0 packets land as wave 1 by the landing rules (room, share or fit, refusal); a node
     full after a wave that has not fired yet this tick fires (wave 2, ...). A node fires at most
     once per tick, so there are at most N waves. A delay-0 packet reaching a node that already
     fired lands and waits;
   - a refused packet travels max(d, 1) ticks to its sender's rear, whatever the rear (the echo
     takes as long as the wire; Kayra, 2026-11-30). An echo into the exit counts like an exit edge,
     max(d, 1) - 1 ticks after the refusal, and one into a drain reaches the reservoir then;
   - into an exit: delay 0 and 1 count at once, delay d > 1 counts d - 1 ticks later.

Conservation: reservoir + stored + in flight + returned + bounces never changes.
`check_books` tests it; the tests call it after every tick.
"""

import numpy as np

DTYPE = np.int64


def _sum_axis(a, axis):
    """a.sum(axis) for a short axis. numpy is slow at summing along an axis of
    length 3 or 4 over a big batch; adding the slices one by one is several
    times faster and gives the same numbers."""
    n = a.shape[axis]
    idx = [slice(None)] * a.ndim
    idx[axis] = 0
    out = a[tuple(idx)].copy()
    for k in range(1, n):
        idx[axis] = k
        out += a[tuple(idx)]
    return out


SENDER, EXIT, DRAIN = 0, -1, -2  # rear codes; node k is k + 1
OVERFLOWS = ("share", "fit")


INPUTS = ("drop", "inlet")


def rules(pushback=True, keep_excess=True, leak=0, leak_mode="all", overflow="share", inputs="drop"):
    """A rule set, as the plain dict saved with every result. The leak, overflow and inputs keys
    are only added when they are not the old default, so rule sets saved before them stay the same."""
    r = {"pushback": bool(pushback), "keep_excess": bool(keep_excess)}
    if inputs != "drop":
        if inputs not in INPUTS:
            raise ValueError(f"inputs must be one of {INPUTS}")
        r["inputs"] = inputs
    if overflow != "share":
        if overflow not in OVERFLOWS:
            raise ValueError(f"overflow must be one of {OVERFLOWS}")
        if not pushback:
            raise ValueError("overflow 'fit' decides what a full node pushes back, so it needs pushback on")
        r["overflow"] = overflow
    if leak:
        if leak_mode not in ("all", "one"):
            raise ValueError("leak_mode must be 'all' or 'one'")
        r["leak"] = int(leak)
        r["leak_mode"] = leak_mode
    return r


BASE_RULE_SETS = {"pushback": (True, True), "no-pushback-keep": (False, True), "no-pushback-spill": (False, False)}


def rule_set(name):
    """A rule set from its name: one of BASE_RULE_SETS, optionally followed by "+fit" (the
    exact overflow rule), "+inlet" (inputs land as packets) and/or a leak "+leak<ticks>-<all|one>",
    for example "pushback+fit+inlet" (the official rules since 2026-11-26) or
    "no-pushback-spill+leak4-one"."""
    base, *extras = name.split("+")
    if base not in BASE_RULE_SETS:
        raise ValueError(f"unknown rule set {name!r}; start with one of {list(BASE_RULE_SETS)}")
    kw = {}
    for extra in extras:
        if extra == "fit":
            kw["overflow"] = "fit"
        elif extra == "inlet":
            kw["inputs"] = "inlet"
        elif extra.startswith("leak") and "-" in extra:
            ticks, _, mode = extra[4:].partition("-")
            kw.update(leak=int(ticks), leak_mode=mode)
        else:
            raise ValueError(f"bad part {extra!r} in {name!r}; use +fit, +inlet, +leak4-all or +leak4-one")
    return rules(*BASE_RULE_SETS[base], **kw)


def overflow_of(rules_):
    """"share" (the old rule, also for rule sets saved before the switch) or "fit"."""
    return rules_.get("overflow", "share")


def inputs_of(rules_):
    """"drop" (the old rule, also for rule sets saved before the switch) or "inlet"."""
    return rules_.get("inputs", "drop")


def push_code(rules_):
    """pushback, overflow and inputs as one number for the compiled code: the low two bits are
    0 no pushback, 1 share, 2 fit; plus 4 when inputs land as inlet packets."""
    code = 0
    if rules_["pushback"]:
        code = 2 if overflow_of(rules_) == "fit" else 1
    return code + (4 if inputs_of(rules_) == "inlet" else 0)


def split_graph(M, exits=1, delays=False):
    """A graph as the compiled code keeps it, split into (W, R, wells). With E = `exits` exits
    (1 for every graph made before 2026-11-30, and every graph the searches make):
      (N, N + E)          weights only: R and wells are None;
      (N, 2N + E)         weights, then N columns of rears: wells None;
      (N, 2N + E + 2)     weights, rears, then two columns per node: the well's n and k;
      (N, 3N + 2E + 2)    weights, rears, wells, then N + E columns of edge delays (2026-11-30).
    With delays=True it returns (W, R, wells, D), D None when the graph has no delay columns.
    A graph with delay columns needs delays=True, so code that doesn't know about delays can't
    drop them without noticing. The compiled tick (fasttest.py) reads only the one-exit form."""
    M = np.asarray(M)
    N = M.shape[-2]
    E = int(exits)
    D = None
    if M.shape[-1] == 3 * N + 2 * E + 2:
        D = M[..., 2 * N + E + 2:]
        M = M[..., : 2 * N + E + 2]
        if not delays:
            raise ValueError("this graph has edge delays: read it with split_graph(M, delays=True)")
    if M.shape[-1] == 2 * N + E + 2:
        out = M[..., : N + E], M[..., N + E: 2 * N + E], M[..., 2 * N + E:]
    elif M.shape[-1] == 2 * N + E:
        out = M[..., : N + E], M[..., N + E:], None
    else:
        out = M, None, None
    return out + (D,) if delays else out


def has_delays(M, exits=1):
    """True when a graph in the compiled form carries edge delay columns."""
    M = np.asarray(M)
    return M.shape[-1] == 3 * M.shape[-2] + 2 * int(exits) + 2


def join_graph(W, R=None, wells=None, D=None):
    """The reverse of split_graph: one array the compiled code reads. Wells need rear columns,
    and delays need rears and wells, so missing ones are filled with 0 (every rear the sender, no
    well) when later columns are given."""
    W = np.asarray(W, np.int64)
    parts = [W]
    N = W.shape[-2]
    if R is not None or wells is not None or D is not None:
        parts.append(np.zeros(W.shape[:-1] + (N,), np.int64) if R is None else np.asarray(R, np.int64))
    if wells is not None or D is not None:
        parts.append(np.zeros(W.shape[:-1] + (2,), np.int64) if wells is None else np.asarray(wells, np.int64))
    if D is not None:
        D = np.asarray(D, np.int64)
        if D.shape[-1] != W.shape[-1]:
            raise ValueError("delays must have one column per weight column (N + E)")
        parts.append(D)
    return np.concatenate(parts, axis=-1)


def check_delays(D, N, C):
    """A delay is a whole number of ticks, 0 or more, one per edge: shape (..., N, N + E)."""
    D = np.asarray(D)
    if D.shape[-2:] != (N, C):
        raise ValueError(f"delays must have shape (..., {N}, {C}): one per edge, like the weights")
    if (D < 0).any():
        raise ValueError("a delay must be 0 or more")


def check_wells(wells, N):
    """A well is (n, k): n orbs every k ticks; n = 0 or k = 0 means no well."""
    wells = np.asarray(wells)
    if wells.shape[-2:] != (N, 2):
        raise ValueError(f"wells must have shape (..., {N}, 2): (n, k) per node")
    if (wells < 0).any():
        raise ValueError("a well's n and k must be 0 or more")


def pumps(wells, tick):
    """Orbs each well sends on this tick (counted from 0): n when (tick + 1) % k == 0, else 0."""
    n, k = wells[..., 0], wells[..., 1]
    return np.where((n > 0) & (k > 0) & ((tick + 1) % np.maximum(k, 1) == 0), n, 0)


def check_rears(R, N, E):
    """Every rear code must be SENDER, a node (1..N), EXIT (needs an exit) or DRAIN."""
    R = np.asarray(R)
    if R.shape[-2:] != (N, N):
        raise ValueError(f"rears must have shape (..., {N}, {N})")
    if ((R < DRAIN) | (R > N)).any():
        raise ValueError("a rear must be 0 (sender), 1..N (a node), -1 (the exit) or -2 (a drain)")
    if E == 0 and (R == EXIT).any():
        raise ValueError("a rear points at the exit, but the graph has no exit")


# Targets where extra input must give less output. Without a leak, keep rules are monotone
# (more orbs in never means fewer out, see results/block-hand/REPORT.md), so these can never
# pass there.
NEEDS_LESS_FROM_MORE = ("A AND NOT B", "B AND NOT A", "XOR", "NOT", "memory")


def can_ever_pass(target, rules_):
    """False when the rules make the target impossible (keep, no pushback, no leak)."""
    monotone = not rules_["pushback"] and rules_["keep_excess"] and not rules_.get("leak")
    return not (monotone and target in NEEDS_LESS_FROM_MORE)


def keep_code(rules_):
    """keep_excess and the leak packed into one whole number for the compiled code
    (fasttest.py, evolve.py, grow.py): bit 0 = keep_excess, bit 1 = leak one at a time,
    the rest = leak ticks. Without a leak it is just keep_excess (0 or 1), as before."""
    leak, one = leak_of(rules_)
    return int(bool(rules_["keep_excess"])) + 2 * one + 4 * leak


def leak_of(rules_):
    """(leak ticks, 1 if one orb at a time else 0) for any rule set, old ones included."""
    return int(rules_.get("leak", 0)), int(rules_.get("leak_mode", "all") == "one")


class Batch:
    """B graphs of N nodes and E exits, simulated together.

    W: integer array of shape (B, N, N + E).
    """

    def __init__(self, W, rules_, reservoir=10**12, R=None, wells=None, D=None):
        W = np.array(W, dtype=DTYPE)  # a copy: controllers may edit it
        if W.ndim == 2:
            W = W[None]
        if (W < 0).any():
            raise ValueError("weights must be 0 or more")
        self.B, self.N, cols = W.shape
        self.E = cols - self.N
        if self.E < 0:
            raise ValueError("W must have at least N columns")
        self.W = W
        self.edges = W[:, :, : self.N]  # node -> node
        self.T = W.sum(axis=2)  # thresholds, (B, N)
        self.rules = dict(rules_)
        B, N = self.B, self.N
        if R is not None:
            R = np.asarray(R, dtype=DTYPE)
            if R.ndim == 2:
                R = R[None]
            R = np.broadcast_to(R, (B, N, N)).copy()
            check_rears(R, N, self.E)
        self.R = R  # rears, (B, N, N), or None: every pushback goes back into its sender
        if wells is not None:
            wells = np.asarray(wells, dtype=DTYPE)
            if wells.ndim == 2:
                wells = wells[None]
            wells = np.broadcast_to(wells, (B, N, 2)).copy()
            check_wells(wells, N)
            if not (wells[..., 0] * wells[..., 1]).any():
                wells = None
        self.wells = wells  # (B, N, 2): (n, k) per node, or None: no wells
        if D is not None:
            D = np.asarray(D, dtype=DTYPE)
            if D.ndim == 2:
                D = D[None]
            D = np.broadcast_to(D, (B, N, cols)).copy()
            check_delays(D, N, cols)
        self.D = D  # edge delays (B, N, N + E), or None: every delay 1 (the tick from before delays)
        if D is not None:
            # one slot per coming tick: slot (tick % L) holds what lands on that tick
            L = self.L = max(2, int(D.max()) + 1)
            self.ring_fl = np.zeros((B, L, N, N), DTYPE)  # fired batches, [b, slot, sender, target]
            self.ring_bf = np.zeros((B, L, N, N), DTYPE)  # bounces, [b, slot, sender, node]
            self.ring_rt = np.zeros((B, L, N), DTYPE)  # returned orbs
            self.ring_ex = np.zeros((B, L, self.E), DTYPE)  # orbs reaching each exit (delays > 1)
            self.ring_dr = np.zeros((B, L), DTYPE)  # echoes on their way into a drain
        self.bounce = np.zeros((B, N, N), DTYPE)  # bounce[b, i, k]: pushed back from i's batch, lands on k next tick
        self.stored = np.zeros((B, N), DTYPE)
        self.flight = np.zeros((B, N, N), DTYPE)  # flight[b, i, j]: sent i -> j, lands next tick
        self.returned = np.zeros((B, N), DTYPE)  # pushed back to node i, lands next tick
        self.quiet = np.zeros((B, N), DTYPE)  # quiet ticks in a row (only used by the leak)
        self.reservoir = np.full(B, reservoir, DTYPE)
        self.total = self.books()
        self.tick_no = 0

    def take(self, rows):
        """A new batch holding copies of the given rows (graphs and their states)."""
        rows = np.asarray(rows)
        b = Batch.__new__(Batch)
        b.B, b.N, b.E = len(rows), self.N, self.E
        b.W = self.W[rows]
        b.edges = b.W[:, :, : b.N]
        b.T = self.T[rows]
        b.rules = dict(self.rules)
        b.R = None if self.R is None else self.R[rows].copy()
        b.wells = None if self.wells is None else self.wells[rows].copy()
        b.D = None if self.D is None else self.D[rows].copy()
        if b.D is not None:
            b.L = self.L
            b.ring_fl, b.ring_bf = self.ring_fl[rows].copy(), self.ring_bf[rows].copy()
            b.ring_rt, b.ring_ex = self.ring_rt[rows].copy(), self.ring_ex[rows].copy()
            b.ring_dr = self.ring_dr[rows].copy()
        b.bounce = self.bounce[rows].copy()
        b.stored = self.stored[rows].copy()
        b.flight = self.flight[rows].copy()
        b.returned = self.returned[rows].copy()
        b.quiet = self.quiet[rows].copy()
        b.reservoir = self.reservoir[rows].copy()
        b.total = self.total[rows].copy()
        b.tick_no = self.tick_no
        return b

    def add(self, stored):
        """Move orbs from the reservoir into nodes' stored orbs (B, N), outside a tick.
        Used to set up hand-made examples."""
        stored = np.broadcast_to(np.asarray(stored, DTYPE), self.stored.shape)
        self.stored += stored
        self.reservoir -= stored.sum(1)

    def edit(self, node, column, delta):
        """Change one weight (node -> column, where column N + e is exit e) by delta in every
        graph of the batch, between ticks. Thresholds follow at once. A weight never goes below 0.
        Used by controllers (orbgraph/controllers.py); orbs already in flight are not touched."""
        if not 0 <= node < self.N or not 0 <= column < self.N + self.E:
            raise ValueError(f"no weight {node} -> {column} in a graph of {self.N} nodes and {self.E} exits")
        if (self.W[:, node, column] + delta < 0).any():
            raise ValueError(f"weight {node} -> {column} would go below 0")
        self.W[:, node, column] += delta
        self.T = self.W.sum(axis=2)

    # ---- the books -----------------------------------------------------------------------
    def books(self):
        if self.D is not None:
            return (self.reservoir + self.stored.sum(1) + self.ring_fl.sum((1, 2, 3)) + self.ring_bf.sum((1, 2, 3))
                    + self.ring_rt.sum((1, 2)) + self.ring_ex.sum((1, 2)) + self.ring_dr.sum(1))
        return (
            self.reservoir
            + self.stored.sum(1)
            + self.flight.sum((1, 2))
            + self.returned.sum(1)
            + self.bounce.sum((1, 2))
        )

    def check_books(self):
        now = self.books()
        bad = np.nonzero(now != self.total)[0]
        if len(bad):
            raise AssertionError(
                f"conservation broken at tick {self.tick_no} in graphs {bad[:10].tolist()}"
            )
        if (self.stored < 0).any() or (self.reservoir < 0).any():
            raise AssertionError(f"negative orbs at tick {self.tick_no}")

    # ---- one tick ------------------------------------------------------------------------
    def step(self, inputs=None):
        """Run one tick. inputs: None or an int array (B, N) of orbs to add.
        Returns the orbs that reached each exit this tick, shape (B, E)."""
        if self.D is not None:
            return self._step_delays(inputs)
        stored = self.stored
        leak, one = leak_of(self.rules)
        got = None
        inlet = None  # input packets (B, N) when inputs land as inlet packets
        if inputs is not None:
            inputs = np.asarray(inputs, DTYPE)
            self.reservoir -= inputs.sum(1)
            got = inputs > 0
            if inputs_of(self.rules) == "inlet":
                inlet = inputs
            else:
                stored += inputs
        pumped = None  # well packets (B, N)
        if self.wells is not None:
            pumped = pumps(self.wells, self.tick_no)
            self.reservoir -= pumped.sum(1)

        fl = self.flight
        arrive_fire = _sum_axis(fl, 1)  # (B, N): sent to each node
        arrivals = arrive_fire + self.returned
        new_returned = np.zeros_like(self.returned)
        if self.R is not None:  # only rears make bounces
            arrivals = arrivals + _sum_axis(self.bounce, 1)
        if inlet is not None:
            arrivals = arrivals + inlet
        if pumped is not None:
            arrivals = arrivals + pumped
        new_bounce = None
        to_exit = to_drain = 0
        # a record only, for the checkers (orbgraph/standard.py): inlet orbs refused per node this tick
        self.refused_inlet = np.zeros((self.B, self.N), DTYPE)
        # a record only: fired orbs refused into a drain rear this tick (waste sinks, wires between parts)
        self.drained = np.zeros(self.B, DTYPE)
        self.refused_pump = np.zeros((self.B, self.N), DTYPE)  # a record too: well packets refused (full well)
        general = (self.R is not None or overflow_of(self.rules) == "fit" or inlet is not None
                   or pumped is not None)
        if self.rules["pushback"] and general:
            new_returned, new_bounce, to_exit, to_drain = self._land(stored, arrivals, inlet, pumped)
        elif self.rules["pushback"]:
            T = self.T
            room = np.maximum(T - stored, 0)
            explode = (T > 0) & (arrivals > 0) & (arrivals >= room)
            excess = np.where(explode, arrivals - room, 0)
            denom = np.maximum(arrivals, 1)
            # share[b, i, j]: pushed back from j to its sender i
            share = (excess[:, None, :] * fl) // denom[:, None, :]
            stored += arrivals - _sum_axis(share, 1)
            new_returned = _sum_axis(share, 2)
        else:
            stored += arrivals

        fire = (self.T > 0) & (stored >= self.T)
        f = fire.astype(DTYPE)
        sent = self.W * f[:, :, None]
        self.flight = sent[:, :, : self.N].copy()
        exits = _sum_axis(sent[:, :, self.N :], 1)  # (B, E)
        if new_bounce is not None:
            if self.E:
                exits[:, 0] += to_exit
            self.reservoir += to_drain
        stored -= self.T * f
        if not self.rules["pushback"] and not self.rules["keep_excess"]:
            spill = np.where(fire, stored, 0)
            stored -= spill
            self.reservoir += spill.sum(1)
        self.reservoir += exits.sum(1)
        if leak:
            active = fire | (arrivals > 0)
            if got is not None:
                active |= got
            self.quiet = np.where(active, 0, self.quiet + 1)
            drop = (self.T > 0) & (stored > 0) & (self.quiet >= leak)
            lost = np.where(drop, 1 if one else stored, 0)
            stored -= lost
            self.reservoir += lost.sum(1)
            if one:
                self.quiet[drop] = 0
        self.returned = new_returned
        if new_bounce is not None:
            self.bounce = new_bounce
        self.tick_no += 1
        return exits

    def _land(self, stored, arrivals, inlet=None, pumped=None):
        """Landing with rears, the "fit" overflow, inlet packets or wells (see the top of the
        file). Adds what each node keeps to `stored` and returns (returned, bounces, orbs to the
        exit, orbs to a drain), the last two per graph. Refused inlet and well packets go back
        to the reservoir (they count as orbs to a drain)."""
        B, N = self.B, self.N
        fl, bf, ret, T = self.flight, self.bounce, self.returned, self.T
        R = self.R if self.R is not None else np.zeros((B, N, N), DTYPE)
        zero = np.zeros((B, 1, N), DTYPE)
        outside = np.concatenate([zero if inlet is None else inlet[:, None, :],
                                  zero if pumped is None else pumped[:, None, :]], axis=1)  # (B, 2, N)
        # P[b, r, j]: every packet landing on node j. Rows 0..N-1: fired batches (sender r),
        # N..2N-1: bounces (sender r - N), 2N: the inlet packet, 2N + 1: the well's packet.
        P = np.concatenate([fl, bf, outside], axis=1)
        back = self._admit(P, arrivals, np.maximum(T - stored, 0), ret)
        back_f, back_b, back_o = back[:, :N], back[:, N: 2 * N], back[:, 2 * N:]
        self.refused_inlet = back_o[:, 0, :].copy()
        self.refused_pump = back_o[:, 1, :].copy()
        stored += arrivals - back.sum(1)
        new_returned = (back_f * (R == SENDER)).sum(2) + back_b.sum(2)
        new_bounce = np.zeros_like(bf)
        for k in range(N):
            new_bounce[:, :, k] = (back_f * (R == k + 1)).sum(2)
        to_exit = (back_f * (R == EXIT)).sum((1, 2))
        self.drained = self.drained + (back_f * (R == DRAIN)).sum((1, 2))
        to_drain = (back_f * (R == DRAIN)).sum((1, 2)) + back_o.sum((1, 2))
        return new_returned, new_bounce, to_exit, to_drain

    def _admit(self, P, arrivals, room, ret):
        """What each packet gets pushed back, by the overflow rule. P[b, r, j]: the packets landing
        on node j (any rows); arrivals: everything landing per node, ret: returned orbs (they always
        go in). Returns back, shaped like P."""
        T = self.T
        if overflow_of(self.rules) == "share":
            explode = (T > 0) & (arrivals > 0) & (arrivals >= room)
            excess = np.where(explode, arrivals - room, 0)
            denom = np.maximum(arrivals, 1)
            return (excess[:, None, :] * P) // denom[:, None, :]
        over = (T > 0) & (arrivals > room) & (arrivals > ret)
        left = room - ret
        admit = np.zeros(P.shape, bool)
        for size in np.unique(P)[::-1]:  # biggest size first
            if size <= 0:
                break
            same = P == size
            n = same.sum(1)  # packets of this size per node, (B, N)
            ok = over & (n > 0) & (size * n <= left)
            left = np.where(ok, left - size * n, left)
            admit |= same & ok[:, None, :]
        return np.where(over[:, None, :] & ~admit, P, 0)

    # ---- one tick with edge delays -------------------------------------------------------
    def _route_back(self, back_f, echo, exits):
        """Fired batches pushed back (back_f[b, sender, target]) go to their rears: into the sender
        or onto a node echo[b, sender, target] ticks from now; into exit 0 or a drain one tick
        sooner, like an exit edge (at once when the echo takes 1 tick)."""
        B, N, L, t = self.B, self.N, self.L, self.tick_no
        R = self.R if self.R is not None else np.zeros((B, N, N), DTYPE)
        for o in np.unique(echo[back_f > 0]):
            o = int(o)
            s = (t + o) % L
            part = np.where(echo == o, back_f, 0)
            self.ring_rt[:, s] += (part * (R == SENDER)).sum(2)
            for k in range(N):
                self.ring_bf[:, s, :, k] += (part * (R == k + 1)).sum(2)
            to_exit = (part * (R == EXIT)).sum((1, 2))
            to_drain = (part * (R == DRAIN)).sum((1, 2))
            self.drained = self.drained + to_drain  # a record only, counted on the tick of the refusal
            if o == 1:
                if self.E:
                    exits[:, 0] += to_exit
                self.reservoir += to_drain
            else:
                if self.E:
                    self.ring_ex[:, (t + o - 1) % L, 0] += to_exit
                self.ring_dr[:, (t + o - 1) % L] += to_drain

    def _step_delays(self, inputs=None):
        """One tick with edge delays (see the top of the file, point 5)."""
        B, N, L, t = self.B, self.N, self.L, self.tick_no
        stored, T, push = self.stored, self.T, self.rules["pushback"]
        leak, one = leak_of(self.rules)
        Dn, De = self.D[:, :, :N], self.D[:, :, N:]
        s = t % L
        got = None
        inlet = np.zeros((B, N), DTYPE)
        if inputs is not None:
            inputs = np.asarray(inputs, DTYPE)
            self.reservoir -= inputs.sum(1)
            got = inputs > 0
            if inputs_of(self.rules) == "inlet":
                inlet = inputs
            else:
                stored += inputs
        pumped = np.zeros((B, N), DTYPE) if self.wells is None else pumps(self.wells, t)
        self.reservoir -= pumped.sum(1)
        fl, bf, ret = self.ring_fl[:, s].copy(), self.ring_bf[:, s].copy(), self.ring_rt[:, s].copy()
        exits = self.ring_ex[:, s].copy()
        self.reservoir += self.ring_dr[:, s]  # echoes into a drain arriving now
        for ring in (self.ring_fl, self.ring_bf, self.ring_rt, self.ring_ex, self.ring_dr):
            ring[:, s] = 0
        arrivals = _sum_axis(fl, 1) + _sum_axis(bf, 1) + ret + inlet + pumped
        active = arrivals > 0
        self.refused_inlet = np.zeros((B, N), DTYPE)
        self.drained = np.zeros(B, DTYPE)  # a record only (see step)
        self.refused_pump = np.zeros((B, N), DTYPE)
        echo = np.maximum(Dn, 1)
        if push:
            P = np.concatenate([fl, bf, inlet[:, None, :], pumped[:, None, :]], axis=1)
            back = self._admit(P, arrivals, np.maximum(T - stored, 0), ret)
            back_f, back_b, back_o = back[:, :N], back[:, N: 2 * N], back[:, 2 * N:]
            self.refused_inlet = back_o[:, 0, :].copy()
            self.refused_pump = back_o[:, 1, :].copy()
            stored += arrivals - back.sum(1)
            self._route_back(back_f, echo, exits)
            self.ring_rt[:, (t + 1) % L] += back_b.sum(2)  # a refused bounce goes back into its sender
            self.reservoir += back_o.sum((1, 2))
        else:
            stored += arrivals
        # firing, in waves (a node fires at most once per tick, so at most N waves)
        fired = np.zeros((B, N), bool)
        new = (T > 0) & (stored >= T)
        while new.any():
            fired |= new
            f = new.astype(DTYPE)
            sent = self.W * f[:, :, None]
            sn, se = sent[:, :, :N], sent[:, :, N:]
            for d in np.unique(Dn[sn > 0]):
                if d > 0:
                    self.ring_fl[:, (t + int(d)) % L] += np.where(Dn == d, sn, 0)
            wave = np.where(Dn == 0, sn, 0)
            exits += _sum_axis(np.where(De <= 1, se, 0), 1) if self.E else 0
            for d in np.unique(De[se > 0]):
                if d > 1:
                    self.ring_ex[:, (t + int(d) - 1) % L] += np.where(De == d, se, 0).sum(1)
            stored -= T * f
            if not push and not self.rules["keep_excess"]:
                spill = np.where(new, stored, 0)
                stored -= spill
                self.reservoir += spill.sum(1)
            arr = _sum_axis(wave, 1)
            active |= arr > 0
            if push:
                back = self._admit(wave, arr, np.maximum(T - stored, 0), np.zeros((B, N), DTYPE))
                stored += arr - back.sum(1)
                self._route_back(back, echo, exits)  # a delay-0 echo takes max(0, 1) = 1 tick
            else:
                stored += arr
            new = (T > 0) & (stored >= T) & ~fired
        self.reservoir += exits.sum(1)
        if leak:
            act = fired | active
            if got is not None:
                act |= got
            self.quiet = np.where(act, 0, self.quiet + 1)
            drop = (T > 0) & (stored > 0) & (self.quiet >= leak)
            lost = np.where(drop, 1 if one else stored, 0)
            stored -= lost
            self.reservoir += lost.sum(1)
            if one:
                self.quiet[drop] = 0
        self.tick_no += 1
        n = self.tick_no % L  # what lands next tick, for reading (the rings are the state)
        self.flight, self.bounce, self.returned = self.ring_fl[:, n], self.ring_bf[:, n], self.ring_rt[:, n]
        return exits

    # ---- state, for spotting repeats -----------------------------------------------------
    def state_matrix(self):
        """The whole state as one row of numbers per graph. Nodes with threshold 0
        only soak orbs up and nothing depends on how many, so they are left out."""
        st = np.where(self.T > 0, self.stored, 0)
        if self.D is not None:  # every coming tick's slot, starting with the next one
            sh = -(self.tick_no % self.L)
            parts = [st] + [np.roll(r, sh, axis=1).reshape(self.B, -1)
                            for r in (self.ring_fl, self.ring_bf, self.ring_rt, self.ring_ex)]
        else:
            parts = [st, self.flight.reshape(self.B, -1), self.returned]
        if self.R is not None and self.D is None:
            parts.append(self.bounce.reshape(self.B, -1))
        if self.wells is not None:  # where each well is in its cycle
            parts.append(self.tick_no % np.maximum(self.wells[..., 1], 1))
        leak, _ = leak_of(self.rules)
        if leak:  # the quiet count matters only for nodes that hold orbs
            parts.append(np.where((self.T > 0) & (self.stored > 0), np.minimum(self.quiet, leak), 0))
        return np.concatenate(parts, axis=1)


def run(W, rules_, schedule, ticks, check=False, R=None, wells=None, D=None):
    """Run a batch for `ticks` ticks. schedule(t) -> (B, N) inputs or None for tick t
    (t = 0, 1, ...). Returns exits as an array (ticks, B, E). R: rears, wells: wells, D: delays,
    or None."""
    b = Batch(W, rules_, R=R, wells=wells, D=D)
    out = np.zeros((ticks, b.B, b.E), DTYPE)
    for t in range(ticks):
        out[t] = b.step(schedule(t))
        if check:
            b.check_books()
    return out
