"""Waste sinks (Kayra, 2026-12-01): how a part throws spent orbs away without keeping them.

Some edges exist only to make a node's threshold right (the gain-2 buffer's node 1 needs 9 orbs to
fire, gives 6 back to node 0 and 3 to a dump). Those dumped orbs used to land in a ground node
(threshold 0), which takes everything and keeps it forever: the composed OR's three grounds held
about 100 orbs each after 280 ticks.

A **waste sink** is a node built so it refuses every dump packet: its only edge is a self-loop of
weight 1, so its threshold is 1 and its room is 1, and every dump packet is 2 orbs or more. Under
`fit` a packet is never split, so the packet goes back, and every edge into a sink has a **drain**
rear, so the refused orbs go straight back to the reservoir. No rule is involved: it is an ordinary
node, an ordinary self-loop and ordinary drain rears. With a drain rear the sender never learns
whether its packet was taken or refused, so turning a ground into a sink changes nothing else in the
part, tick for tick (tests/test_sinks.py).

That only holds while every packet into a sink is too big for its room. It is not assumed: the
checkers watch every sink on every tick (`watch`) and fail a part whose sink ever holds an orb or has
one on its way out of it.

A sink is recognised from the graph alone (like a threshold, it is never stored as data):
- its only edge is a self-loop (no other edge, no edge into an exit);
- it has no well and is not an input;
- at least one edge comes into it, and every edge into it has a drain rear;
- no rear points at it (a bounce it refused would go back into its sender, which changes the part).

**Busy sinks** (Kayra, 2026-12-02): a waste sink only refuses packets of 2 or more, so a part that dumps
single orbs (the memory cell) needs a sink whose room is always taken. A busy sink's only edge is a
self-loop of weight w >= 2 and it has a well; once the well has filled it, it throws its own packet of w at
itself every tick, and that packet lands first every tick (fit: biggest first), so every other packet
into it (smaller than w, or bigger than its room of w) is refused, and its drain rears send them back to
the reservoir. Its **rhythm**: exactly w orbs belong to it on every tick (held, or in flight out of it).
Also recognised from the graph alone:
- its only edge is a self-loop of weight 2 or more, and it has a well;
- it is not an input; at least one edge comes into it, every one with a drain rear; no rear points at it.
The checkers watch it too: from the first tick it is in its rhythm it must stay in it on every tick,
and it must be in it by the end of the boot; a busy sink that leaves its rhythm fails the part.

This module only reads graphs and watches batches; it adds no rule.
"""

import numpy as np

from .sim import DRAIN, Batch


def waste_sinks(W, R=None, wells=None, inputs=()):
    """The waste sinks of one graph: W (N x (N + E)), R (N x N) or None, wells (N x 2) or None,
    inputs: the input node numbers. Returns a sorted list of node numbers."""
    W = np.asarray(W)
    N = W.shape[0]
    R = np.zeros((N, N), np.int64) if R is None else np.asarray(R)
    ins = set(int(i) for i in inputs)
    out = []
    for k in range(N):
        row = W[k].copy()
        if row[k] <= 0:
            continue
        row[k] = 0
        if row.any() or k in ins:
            continue
        if wells is not None and np.asarray(wells)[k][0] > 0:
            continue
        into = [i for i in range(N) if i != k and W[i, k] > 0]
        if not into or any(R[i, k] != DRAIN for i in into):
            continue
        if (R == k + 1).any():
            continue
        out.append(k)
    return out


def busy_sinks(W, R=None, wells=None, inputs=()):
    """The busy sinks of one graph (same arguments as waste_sinks): a sorted list of (node, w), w the
    weight of its self-loop, the orbs that belong to it on every tick of its rhythm."""
    W = np.asarray(W)
    N = W.shape[0]
    R = np.zeros((N, N), np.int64) if R is None else np.asarray(R)
    ins = set(int(i) for i in inputs)
    out = []
    for k in range(N):
        row = W[k].copy()
        w = int(row[k])
        if w < 2 or k in ins or wells is None or np.asarray(wells)[k][0] <= 0:
            continue
        row[k] = 0
        if row.any():
            continue
        into = [i for i in range(N) if i != k and W[i, k] > 0]
        if not into or any(R[i, k] != DRAIN for i in into) or (R == k + 1).any():
            continue
        out.append((k, w))
    return out


def node_orbs(b, nodes):
    """Orbs that belong to each of these nodes, per graph (B, len(nodes)): held, in flight out of it,
    pushed back to it."""
    S = np.asarray(nodes, np.int64)
    held = b.stored[:, S]
    if b.D is not None:
        return held + b.ring_fl[:, :, S, :].sum((1, 3)) + b.ring_rt[:, :, S].sum(1)
    return held + b.flight[:, S, :].sum(2) + b.returned[:, S]


def sink_orbs(b, sinks):
    """Orbs held by each graph's waste sinks or on their way out of them (B,): always 0 while the
    sinks refuse everything. Counts what the sinks hold, everything they fired that is still in flight
    and everything pushed back to them."""
    S = np.asarray(sinks, np.int64)
    held = b.stored[:, S].sum(1)
    if b.D is not None:
        held = held + b.ring_fl[:, :, S, :].sum((1, 2, 3)) + b.ring_rt[:, :, S].sum((1, 2))
    else:
        held = held + b.flight[:, S, :].sum((1, 2)) + b.returned[:, S].sum(1)
    return held


class WatchedBatch(Batch):
    """A sim.Batch that checks its sinks after every tick. It only watches: `filled` counts, per graph,
    the ticks a sink left its state (a waste sink held an orb or had one in flight out of it; a busy sink
    in its rhythm had other than w orbs), and `first_filled` is the first such tick number. A busy sink is
    held to its rhythm from the first tick it is in it (`in_rhythm`); `end_boot` counts one more bad tick
    for a busy sink not in its rhythm by then. Batches made from it with `take` keep watching, counting
    from zero."""

    def _bad(self, bad):
        if bad.any():
            self.filled = self.filled + bad
            if self.first_filled is None:
                self.first_filled = self.tick_no - 1

    def step(self, inputs=None):
        out = Batch.step(self, inputs)
        if len(self.sinks):
            self._bad(sink_orbs(self, self.sinks) > 0)
        if len(self.busy):
            got = node_orbs(self, self.busy)
            on = got == self.busy_w[None]
            self._bad((self.in_rhythm & ~on).any(1))
            self.in_rhythm = self.in_rhythm | on
        return out

    def end_boot(self):
        """The boot is over: a busy sink not in its rhythm yet counts as a sink that left its state."""
        if len(self.busy):
            self._bad((~self.in_rhythm).any(1))

    def take(self, rows):
        b = Batch.take(self, rows)
        b.__class__ = WatchedBatch
        b.sinks, b.busy, b.busy_w = self.sinks, self.busy, self.busy_w
        b.in_rhythm = self.in_rhythm[np.asarray(rows)].copy()
        b.filled = np.zeros(b.B, np.int64)  # a copy counts its own ticks from here
        b.first_filled = None
        return b


def watch(b, sinks, busy=()):
    """Turn a fresh sim.Batch into a WatchedBatch that watches these waste sink nodes and busy sinks
    ((node, w) pairs), the same nodes in every graph of the batch. Returns the batch."""
    b.__class__ = WatchedBatch
    b.sinks = np.asarray(sorted(sinks), np.int64)
    busy = sorted(busy)
    b.busy = np.asarray([k for k, _ in busy], np.int64)
    b.busy_w = np.asarray([w for _, w in busy], np.int64)
    b.in_rhythm = np.zeros((b.B, len(busy)), bool)
    b.filled = np.zeros(b.B, np.int64)
    b.first_filled = None
    return b
