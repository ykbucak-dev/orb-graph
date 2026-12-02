"""Controllers and labels: who acts on a graph while it runs (Kayra, 2026-11-26).

A controller is anything outside the physics that acts on a graph during a run. It owns whole
nodes (all of a node's outgoing weights, like a cell's owner in Persistent World) and acts by
changing one of those weights by 1. Two controllers never own the same node, so two can never
touch the same weight and no tiebreak is ever needed. Changes happen at the start of a tick,
before anything lands, and are free for now (a rate limit, `every`, keeps them slow).

Three kinds, by what they can see:
  blind   follows a fixed plan and reads nothing (built here);
  local   sees only the orbs at its own nodes (an agent; planned, not built yet).

Every run gets one of three labels, by the highest kind of outside help it had:
  self-sustained     nothing from outside during the run: no orbs fed, no settings edited
                     (wells are part of the graph, so a graph running on its own wells counts);
  blind-controlled   orbs fed in (any input, inlet or dropped), or settings edited on a plan;
  agent-controlled   an agent acted on it.
Mixing is free, but one appearance of a higher kind gives the whole run that label. Changing the
layout between tries is not help: each try is its own build. Next to the label, every result also
records what the outside did ("orbs fed", "settings edited"), because a gate that is only fed orbs
does all its logic in the physics, while one rewired mid-run does not, and both are blind-controlled.
"""

import numpy as np

from .sim import Batch

LABELS = ("self-sustained", "blind-controlled", "agent-controlled")


def label_of(orbs_fed=False, settings_edited=False, agent=False):
    """The label of one run, from what the outside did during it."""
    if agent:
        return "agent-controlled"
    if orbs_fed or settings_edited:
        return "blind-controlled"
    return "self-sustained"


def record(orbs_fed=False, settings_edited=False, agent=False):
    """The label and what the outside did, as saved with a result."""
    return {"label": label_of(orbs_fed, settings_edited, agent),
            "outside": {"orbs_fed": bool(orbs_fed), "settings_edited": bool(settings_edited),
                        "agent": bool(agent)}}


class BlindController:
    """Owns `nodes` and follows `plan`, a list of (tick, node, column, delta): at the start of
    `tick`, the weight node -> column (column N + e is exit e) changes by delta (+1 or -1).
    It reads nothing. At most one change per tick, and changes at least `every` ticks apart."""

    def __init__(self, nodes, plan, every=1):
        self.nodes = sorted(set(int(n) for n in nodes))
        self.every = int(every)
        if self.every < 1:
            raise ValueError("every must be 1 or more")
        self.plan = sorted((int(t), int(n), int(c), int(d)) for t, n, c, d in plan)
        last = None
        for t, n, c, d in self.plan:
            if n not in self.nodes:
                raise ValueError(f"the plan changes node {n}, which this controller doesn't own")
            if d not in (1, -1):
                raise ValueError("a change is +1 or -1")
            if t < 0:
                raise ValueError("ticks start at 0")
            if last is not None and t - last < self.every:
                raise ValueError(f"changes at ticks {last} and {t} are closer than every={self.every}")
            last = t
        self._by_tick = {t: (n, c, d) for t, n, c, d in self.plan}

    def act(self, tick):
        """The change to make at the start of this tick, or None."""
        return self._by_tick.get(tick)


def check_controllers(controllers, N, E):
    """Every owned node exists, no node has two owners, and every planned column exists."""
    owner = {}
    for k, c in enumerate(controllers):
        for n in c.nodes:
            if not 0 <= n < N:
                raise ValueError(f"controller {k} owns node {n}, but the graph has {N} nodes")
            if n in owner:
                raise ValueError(f"node {n} is owned by controllers {owner[n]} and {k}; one owner per node")
            owner[n] = k
        for _, _, col, _ in c.plan:
            if not 0 <= col < N + E:
                raise ValueError(f"controller {k} plans a change to column {col}, which doesn't exist")


def run(W, rules, ticks, inputs=None, R=None, wells=None, controllers=(), check=True):
    """Run one graph for `ticks` ticks with blind controllers. inputs: None, or a function
    tick -> list of input orbs per node (or None). Returns (orbs reaching each exit per tick,
    shape (ticks, E), and the run's record: its label and what the outside did)."""
    b = Batch(W, rules, R=R, wells=wells)
    check_controllers(controllers, b.N, b.E)
    out = np.zeros((ticks, b.E), np.int64)
    fed = edited = False
    for t in range(ticks):
        for c in controllers:
            change = c.act(t)
            if change is not None:
                b.edit(*change)
                edited = True
        x = inputs(t) if inputs is not None else None
        if x is not None:
            x = np.asarray(x, np.int64)[None]
            fed = fed or bool((x > 0).any())
        out[t] = b.step(x)[0]
        if check:
            b.check_books()
    return out, record(fed, edited)
