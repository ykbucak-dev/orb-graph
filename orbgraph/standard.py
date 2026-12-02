"""The signal standard and the part checker (roadmap step 1). Decided by Kayra on 2026-11-30
(README, "The signal standard", the "Decided" list).

A part is fed pulses of m orbs (m = 3 for the whole library), with events only on ticks of a
**system clock**: every P ticks, counted from tick 0, the tick every well counts from (so the wells of
one build are in step by construction). The standard asks six things:

1. **Right answers.** Every answer right (gates and memory: silent in every wait), with events on the
   clock, after the boot (64 ticks, rounded up to a multiple of P).
2. **Exactly m** (a **gain-k** part: exactly k x m). Every "on" answer is exactly that many orbs.
3. **One tick.** Those orbs come out in the same tick, as one pulse.
4. **Fixed delay.** One delay for every event kind and every script: a part further down a chain
   can't know which input caused a pulse.
5. **Clean reset, settled within the clock period.** Before the next event can arrive (P ticks
   later) the part is back in exactly the state it would be in if only the events that change its
   logical state had happened (gate or NOT: no event at all; memory: only a Set of a 0 and a Reset of
   a 1). Compared with an "ideal twin" fed only those events; well phases are part of the state, and
   so are the orbs in ground nodes (threshold 0): the **no-ground check** (Kayra, 2026-12-02), so a
   part whose ground grows on an event the twin doesn't get never resets clean.
6. **Drain outputs.** Every output edge drains what the next part refuses, so a refused packet can
   never bounce back into the part that sent it. An edge to the exit becomes, when parts are wired
   together, an edge into the next part with a drain rear (the wiring rule). An answer made by a
   bounce (an edge whose rear is the exit) can't drain: a refused bounce goes back into its sender,
   so such a part fails until its bounce goes through an output port (`with_output_port`).

**Several outputs** (Kayra, 2026-11-30): a part may have several exits (weights N x (N + E)), each
with its own target ("outputs": one per exit; a splitter has the same target on every exit). Every
exit must answer right, every "on" output is exactly m (gain k: k x m) in one tick, nothing on "off",
and all outputs share one fixed delay (check 4). Drain (check 6) is run on every exit edge. A part
with one exit is checked exactly as before.

Refused inputs are allowed (Kayra, 2026-11-30): refusal is one of orb graph's own logic operations,
and rule 6 keeps it safe in a chain. Whether every input is taken at rest is still measured, as
information.

Measured beside the checks:
- **cycle time** (the part's rated speed): the larger of the shortest gap between events at which
  every answer is right (`cycle_time`) and the settle time. Information only, it decides nothing:
  it is measured with events off the clock, so a part can work on a clock shorter than its cycle
  time (XOR #1: cycle time 11, works at P = 10). Which clocks work is `clocks_that_work`;
- **settle time**: the most ticks any event needed to reach the clean state;
- **the clock periods it works at** (`clocks_that_work`);
- **scaling**: under fit with no leak, multiplying every weight, every well's pump and the pulse by
  a whole number s gives exactly the same run with s times the orbs (`scaled`). Not under the rounded
  share rule or the leak-one rule.

**Waste sinks** (Kayra, 2026-12-01; `orbgraph/sinks.py`): a node whose only edge is a self-loop of 1,
fed only by edges with drain rears, refuses every dump packet of 2 orbs or more, so spent orbs go back
to the reservoir instead of piling up in a ground node. That is watched, not assumed: on every tick of
every check here the sinks must hold nothing (no orb stored, in flight out of them or pushed back to
them); a part whose sink ever fills fails ("meets" is False, `sink_filled` says on how many ticks).
Beside the checks, each card reports the **drained orbs** per event kind: the fired orbs refused into
a drain rear in the event's clock period (waste sinks, and wires into a part that refused them), and
per empty period of a wait (idle). Information only, like the cycle time.

This sits on top of the plain numpy simulator (sim.Batch) and the same scripts as the other checks;
it adds no rule of its own.
"""

import numpy as np

from . import evolve as E
from . import sinks as SK
from .sim import DRAIN, Batch, join_graph, split_graph

CHECKS = ("right", "exact_m", "one_tick", "fixed_delay", "clean", "drain_out")
CHECK_NAMES = {"right": "right answers", "exact_m": "exactly m out", "one_tick": "in one tick",
               "fixed_delay": "fixed delay", "clean": "clean reset", "drain_out": "drain outputs"}
CYCLE_MAX = 40  # the longest gap the cycle-time scan tries
LIBRARY_M = 3   # the library's pulse size (Kayra, 2026-11-30)
EXIT_REAR = -1


def exits_of(h):
    """How many exits a part has: its weights have N + E columns (E = 1 for every part made before
    several exits, 2026-11-30)."""
    return len(h["weights"][0]) - len(h["weights"])


def outputs_of(h):
    """Each exit's target (its own truth table), in exit order. A one-exit part's output is its
    target; a part with several exits says them in "outputs" (a splitter: the same target on every
    exit; a half adder would have XOR and AND)."""
    E = exits_of(h)
    outs = h.get("outputs")
    if outs is None:
        if E != 1:
            raise ValueError(f"a part with {E} exits needs \"outputs\": one target per exit")
        return [h["target"]]
    if len(outs) != E:
        raise ValueError(f"\"outputs\" names {len(outs)} targets for {E} exits")
    return list(outs)


def graph_of(h):
    """A part (a hit or a hand-built part file) as one array, in the form the compiled code reads
    (with several exits, split it again with sim.split_graph(M, exits_of(h)))."""
    W = np.array(h["weights"], np.int64)
    R = np.array(h["rears"], np.int64) if "rears" in h else None
    wells = np.array(h["wells"], np.int64) if "wells" in h else None
    D = np.array(h["delays"], np.int64) if "delays" in h else None  # edge delays (2026-11-30)
    return join_graph(W, R, wells, D)


def scaled(h, s):
    """The same part with every weight, every well's pump and the pulse multiplied by s. Exact under
    fit with no leak (every packet, room and threshold grows by s); not under share or leak-one."""
    out = dict(h)
    out["weights"] = (np.array(h["weights"], np.int64) * s).tolist()
    if "wells" in h:
        w = np.array(h["wells"], np.int64)
        w[:, 0] *= s
        out["wells"] = w.tolist()
    out["pulse"] = int(h["pulse"]) * s
    return out


def bounce_outputs(h):
    """The edges (i, j) whose rear is the exit: answers made by a bounce, which can't drain (rule 6)."""
    W = np.array(h["weights"], np.int64)
    if "rears" not in h:
        return []
    R = np.array(h["rears"], np.int64)
    N = W.shape[0]
    return [(i, j) for i in range(N) for j in range(N) if W[i, j] > 0 and R[i, j] == EXIT_REAR]


def with_output_port(h, room=None):
    """The same part with an output port: one new node O (last), threshold m, O -> exit with weight m
    (a gain-k part: room k x m, so the port passes its whole k x m pulse on; `room` overrides).
    Every rear that pointed at the exit points at O instead, so a bounce answer lands on O as a packet
    and O passes it on through a plain exit edge, which drains when wired into a next part. O is empty
    at rest and fires the tick it fills, so it costs one node and one tick of delay."""
    W = np.array(h["weights"], np.int64)
    N = W.shape[0]
    Ex = W.shape[1] - N
    m = int(room) if room is not None else int(h.get("gain", 1)) * int(h["pulse"])
    W2 = np.zeros((N + 1, N + 1 + Ex), np.int64)
    W2[:N, :N] = W[:, :N]
    W2[:N, N + 1:] = W[:, N:]
    W2[N, N + 1] = m  # a rear into the exit always means exit 0, so the port gives to exit 0
    out = dict(h, N=N + 1, weights=W2.tolist())
    R = np.array(h.get("rears", np.zeros((N, N), np.int64)), np.int64)
    R2 = np.zeros((N + 1, N + 1), np.int64)
    R2[:N, :N] = np.where(R == EXIT_REAR, N + 1, R)
    out["rears"] = R2.tolist()
    if "wells" in h:
        out["wells"] = np.vstack([np.array(h["wells"], np.int64), [[0, 0]]]).tolist()
    if "delays" in h:  # the old edges keep their delays; the port's edge has delay 1
        D = np.array(h["delays"], np.int64)
        D2 = np.ones((N + 1, N + 1 + Ex), np.int64)
        D2[:N, :N] = D[:, :N]
        D2[:N, N + 1:] = D[:, N:]
        out["delays"] = D2.tolist()
    if "nodes" in h:
        out["nodes"] = list(h["nodes"]) + ["O"]
    return out


def input_nodes(h):
    """The part's input node numbers."""
    ins = h.get("inputs") or {}
    return [int(v) for v in (ins.values() if isinstance(ins, dict) else ins)]


def busy_sinks_of(h):
    """The part's busy sinks (orbgraph/sinks.py, Kayra 2026-12-02): (node, w) pairs, found from the graph."""
    W = np.array(h["weights"], np.int64)
    R = np.array(h["rears"], np.int64) if "rears" in h else None
    wells = np.array(h["wells"], np.int64) if "wells" in h else None
    return SK.busy_sinks(W, R, wells, input_nodes(h))


def waste_sinks_of(h):
    """The part's waste sinks (orbgraph/sinks.py): node numbers, found from the graph."""
    W = np.array(h["weights"], np.int64)
    R = np.array(h["rears"], np.int64) if "rears" in h else None
    wells = np.array(h["wells"], np.int64) if "wells" in h else None
    return SK.waste_sinks(W, R, wells, input_nodes(h))


def with_waste_sinks(h):
    """The same part with every ground node (threshold 0, not an input) made a waste sink (Kayra,
    2026-12-01): it gets a self-loop of weight 1 (room 1), every edge into it gets a drain rear, and
    every rear that pointed at it (a bounce dumped into the ground) becomes a drain. Node order and
    names stay. With a drain rear a sender never learns whether its packet was taken, so nothing else
    in the part changes as long as every packet into a sink is 2 orbs or more (the checks watch it).
    A ground that also receives bounces keeps them out by the drain: a refused bounce would otherwise
    go back into its sender."""
    W = np.array(h["weights"], np.int64)
    N = W.shape[0]
    R = np.array(h.get("rears", np.zeros((N, N), np.int64)), np.int64)
    ins = set(input_nodes(h))
    grounds = [k for k in range(N) if W[k].sum() == 0 and k not in ins]
    for k in grounds:
        if not W[:, k].any() and not (R == k + 1).any():
            continue  # nothing ever reaches it: leave it alone
        W[k, k] = 1
        for i in range(N):
            if i != k and W[i, k] > 0:
                R[i, k] = DRAIN
        R[R == k + 1] = DRAIN
    out = dict(h, weights=W.tolist(), rears=R.tolist())
    if "delays" in h:  # the self-loop keeps delay 1, the default
        D = np.array(h["delays"], np.int64)
        for k in grounds:
            if W[k, k]:
                D[k, k] = max(int(D[k, k]), 1)
        out["delays"] = D.tolist()
    return out


def clock_boot(warm, P):
    """The boot rounded up to a multiple of the clock period, so the first event is on the clock."""
    return warm if not P else -(-warm // P) * P


def clocked(script, P):
    """A script with its events moved onto the clock: each event gets one period, and a wait of w
    ticks becomes w // P empty periods."""
    return [[e, P * (int(w) // P)] for e, w in script]


def _protocol(h, boot=None):
    """(bits, want_fn, warm, quiet, window, names) for a part, with its own NOT test."""
    nt = E.hit_not_test(h)
    if nt == "power":
        raise ValueError("NOT hits made with the old power test are not checked against the standard")
    _, bits, want_fn, power, warm, quiet, window, names = E._scripts_for(h["target"], True, boot, nt)
    return bits, want_fn, warm, quiet, window, names


def output_wants(h, boot=None):
    """One want(event, bit) per exit, from each exit's own target (outputs_of). Every output's
    target must be fed by the same events as the part's target, since one script drives them all."""
    bits = _protocol(h, boot)[0]
    wants = []
    for t in outputs_of(h):
        tb, tw = E._scripts_for(t, True, boot, E.hit_not_test(dict(h, target=t)) if t == "NOT" else None)[1:3]
        if tb != bits:
            raise ValueError(f"output target {t!r} has other events than the part's target {h['target']!r}")
        wants.append(tw)
    return wants


def _changes_state(target, ev, bit):
    """True when this event changes the part's logical state (only memories have one)."""
    return target == "memory" and ((ev == "S" and bit == 0) or (ev == "R" and bit == 1))


def boot_part(M, rules, warm, exits=1, sinks=(), busy=()):
    """The part after `warm` quiet ticks (its wells pump), as a batch of one. Its waste sinks
    (`sinks`, node numbers) are watched on every tick from the first, and its busy sinks (`busy`, (node, w)
    pairs: busy_sinks_of) from the first tick they are in their rhythm, which they must reach by
    the end of the boot (orbgraph/sinks.py)."""
    W, R, wells, D = split_graph(M, exits, delays=True)
    b = Batch(W[None], rules, R=None if R is None else R[None], wells=None if wells is None else wells[None],
              D=None if D is None else D[None])
    SK.watch(b, sinks, busy)
    for _ in range(warm):
        b.step()
    b.end_boot()
    return b


# The no-ground check (Kayra, 2026-12-02): the twin compare counts the orbs in ground nodes, so a ground
# that fills on an event the ideal twin doesn't get fails "clean reset". False leaves grounds out (before).
GROUNDS_IN_TWIN = True


def ground_nodes(h):
    """Ground nodes something can reach (threshold 0, not an input, an edge or a rear into them): the
    nodes the no-ground check watches. A waste sink is not a ground (its room is 1)."""
    W = np.array(h["weights"], np.int64)
    N = W.shape[0]
    R = np.array(h.get("rears", np.zeros((N, N), np.int64)), np.int64)
    ins = set(input_nodes(h))
    return [k for k in range(N) if W[k].sum() == 0 and k not in ins and (W[:, k].any() or (R == k + 1).any())]


def twin_state(b):
    """The state the clean-reset check compares with the ideal twin (batch of one): sim's state_matrix,
    plus the orbs in ground nodes while GROUNDS_IN_TWIN is on."""
    st = b.state_matrix()
    if GROUNDS_IN_TWIN:
        st = np.concatenate([st, np.where(b.T > 0, 0, b.stored)], axis=1)
    return st


def play(h, script, booted=None, boot=None, window=None):
    """Play one script on one part, next to its ideal twin. Returns one record per event:
    {"event", "want" (should answer), "outs" (orbs out per window tick), "quiet" (orbs out in the
    wait), "settle" (ticks after the event until the state equals the twin's, None if not by the end
    of the wait), "clean" (settled by the end of the window), "refused" (input orbs refused)}.
    "want" and "outs" are exit 0's; "wants" and "outs_by_exit" have one entry per exit, and
    "quiet" counts every exit."""
    bits, want_fn, warm, _, win, names = _protocol(h, boot)
    wants_fn = output_wants(h, boot)
    window = win if window is None else window
    M, m, target = graph_of(h), int(h["pulse"]), h["target"]
    N, Ex = M.shape[0], exits_of(h)
    if booted is None:
        booted = boot_part(M, h["rules"], warm, Ex, waste_sinks_of(h), busy_sinks_of(h))
    real = booted.take(np.array([0]))
    twin = booted.take(np.array([0]))
    slots = {e: [s for s in range(len(names)) if b & (1 << s)] for e, b in bits.items()}
    recs, bit = [], 0
    for ev, wait in script:
        x = np.zeros((1, N), np.int64)
        for s in slots[ev]:
            x[0, s] += m
        to_twin = _changes_state(target, ev, bit)
        bit = 1 if ev == "S" else 0 if ev == "R" else bit
        wants = [bool(w(ev, bit)) for w in wants_fn]
        outs = [real.step(x)[0].tolist()]
        refused = int(real.refused_inlet[0].sum())
        twin.step(x if to_twin else None)
        settle = None

        def same():
            return bool((twin_state(real) == twin_state(twin)).all())
        if same():
            settle = 1
        for t in range(window - 1):
            outs.append(real.step()[0].tolist())
            twin.step()
            if settle is None and same():
                settle = t + 2
        quiet = 0
        for t in range(wait):
            quiet += int(real.step()[0].sum())
            twin.step()
            if settle is None and same():
                settle = window + t + 1
        by_exit = [[o[e] for o in outs] for e in range(Ex)]
        recs.append({"event": ev, "want": wants[0], "wants": wants, "outs": by_exit[0], "outs_by_exit": by_exit,
                     "quiet": quiet, "settle": settle, "clean": settle is not None and settle <= window,
                     "refused": refused, "sink_filled": int(real.filled[0] + twin.filled[0])})
    real.check_books()
    twin.check_books()
    return recs


def check_part(h, scripts, boot=None, P=None, gain=1, window=False):
    """The six checks on one part over the given scripts. P: the system clock period (events moved
    onto multiples of P, one period per event, the boot rounded up to a multiple of P); None plays the
    scripts as they are (the test's own windows and waits, for comparison). gain: k for a gain-k part
    (every "on" answer must be k x m). With several exits (2026-11-30) each exit is judged by its own
    target (outputs_of): every exit right, every "on" output exactly k x m in one tick, and one fixed
    delay shared by every output; drain is checked on every exit edge. On a clock the pipelined
    reading is used (check_pipelined, Kayra 2026-11-30); window=True keeps the window reading (the
    answer is whatever comes out in the event's clock period), so old results can be repeated. Returns a summary dict: counts of answers and events, what
    failed, the delays seen, the settle time, refused inputs, and "meets" (all six hold)."""
    if P and not window:  # the pipelined reading is the standard since 2026-11-30 (Kayra)
        return check_pipelined(h, scripts, P, gain=gain, boot=boot)
    target, m = h["target"], int(h["pulse"])
    bits, want_fn, warm, quiet_judged, window, names = _protocol(h, boot)
    if P:
        warm, window = clock_boot(warm, P), P
        scripts = [clocked(sc, P) for sc in scripts]
    Ex, outputs = exits_of(h), outputs_of(h)
    sinks = waste_sinks_of(h)
    booted = boot_part(graph_of(h), h["rules"], warm, Ex, sinks, busy_sinks_of(h))
    want_out = gain * m
    sink_filled = 0
    n_events = n_on = scripts_right = 0
    wrong = loud_wait = not_m = spread = unclean = refused = 0
    delays, sizes, settle_max, never = {}, {}, 0, 0
    for script in scripts:
        recs = play(h, script, booted=booted, window=window)
        sink_filled += recs[-1]["sink_filled"] if recs else 0
        ok = True
        for r in recs:
            n_events += 1
            refused += r["refused"]
            if quiet_judged and r["quiet"]:
                loud_wait += 1
                ok = False
            if r["settle"] is None:
                never += 1
            else:
                settle_max = max(settle_max, r["settle"])
            # clean: back at rest before the next event can arrive (on a clock: within P; without
            # one: before the next event of this script)
            if r["settle"] is None or (P and r["settle"] > P):
                unclean += 1
            for want, outs in zip(r["wants"], r["outs_by_exit"]):
                total = sum(outs)
                if (total > 0) != want:
                    wrong += 1
                    ok = False
                if want and total > 0:
                    n_on += 1
                    sizes[total] = sizes.get(total, 0) + 1
                    if total != want_out:
                        not_m += 1
                    ticks = [t for t, o in enumerate(outs) if o]
                    if len(ticks) > 1:
                        spread += 1
                    delays.setdefault(r["event"], {})
                    delays[r["event"]][ticks[0]] = delays[r["event"]].get(ticks[0], 0) + 1
        scripts_right += ok
    all_delays = sorted({d for per in delays.values() for d in per})
    bounces = bounce_outputs(h)
    res = {
        "target": target, "pulse": m, "gain": gain, "clock": P, "scripts": len(scripts),
        "exits": Ex, "outputs": outputs,
        "scripts_right": scripts_right, "events": n_events, "on_answers": n_on, "wrong_answers": wrong,
        "loud_waits": loud_wait, "not_m": not_m, "spread": spread, "unclean": unclean, "ground_nodes": ground_nodes(h),
        "refused_inputs": refused, "settle_time": settle_max if never == 0 else None,
        "never_settled": never, "window": window, "bounce_outputs": [list(e) for e in bounces],
        "out_sizes": {int(k): v for k, v in sorted(sizes.items())},
        "delays": {e: {int(k): v for k, v in sorted(per.items())} for e, per in delays.items()},
        "checks": {
            "right": scripts_right == len(scripts),
            "exact_m": n_on > 0 and not_m == 0,
            "one_tick": n_on > 0 and spread == 0,
            "fixed_delay": len(all_delays) == 1,
            "clean": unclean == 0,
            "drain_out": not bounces,
        },
    }
    res["delay"] = all_delays[0] if len(all_delays) == 1 else None
    sink_filled += int(booted.filled[0])
    res["waste_sinks"], res["sink_filled"] = sinks, sink_filled
    res["busy_sinks"] = busy_sinks_of(h)
    res["meets"] = all(res["checks"].values()) and sink_filled == 0
    res["gain_seen"] = gain_of(res)
    return res


# ---- pipelined parts (Kayra, 2026-11-30) ----------------------------------------------------------
D_MAX = 64  # the longest delay the pipelined check looks for
READING = ("pipelined: the answer is what comes out exactly at the fixed delay d (d may be longer than P); "
           "a composed part is clean when every part inside settles within P (Kayra, 2026-11-30)")


def part_groups(h):
    """The node groups of a composed part, from its "nodes" names ("part.node"): {part: [nodes]}.
    None for a single part (no names with a dot)."""
    names = h.get("nodes")
    if not names or not all("." in str(n) for n in names):
        return None
    groups = {}
    for i, n in enumerate(names):
        groups.setdefault(str(n).rsplit(".", 1)[0], []).append(i)
    return groups


def _part_state(b, nodes):
    """The state that belongs to these nodes (batch of one): orbs held (ground nodes too while
    GROUNDS_IN_TWIN is on), everything in flight to them, pushed back to them, and their wells' phases."""
    S = np.array(nodes)
    st = (b.stored if GROUNDS_IN_TWIN else np.where(b.T > 0, b.stored, 0))[0, S]
    parts = [st, b.flight[0][:, S].ravel(), b.returned[0, S]]
    if b.R is not None:
        parts.append(b.bounce[0][:, S].ravel())
    if b.wells is not None:
        parts.append((b.tick_no % np.maximum(b.wells[..., 1], 1))[0, S])
    return np.concatenate([np.atleast_1d(x) for x in parts])


def play_stream(h, script, booted, P):
    """Play one clocked script as one unbroken run (events every P ticks, waits as empty periods),
    then D_MAX quiet ticks, next to the ideal twin. Returns (event ticks, wants per event per exit,
    outputs per tick per exit, refused input orbs, runs, drained orbs per tick, ticks a waste sink held
    orbs): runs = for the whole part and, in a composed part, for each part inside, the lengths of every
    stretch of ticks its state differed from the twin."""
    bits, want_fn, warm, _, win, names = _protocol(h)
    wants_fn = output_wants(h)
    M, m, target = graph_of(h), int(h["pulse"]), h["target"]
    N = M.shape[0]
    slots = {e: [s for s in range(len(names)) if b & (1 << s)] for e, b in bits.items()}
    starts, wants, bit, t = [], [], 0, 0
    feed, to_twin = {}, set()
    for ev, wait in script:
        starts.append(t)
        x = np.zeros((1, N), np.int64)
        for s in slots[ev]:
            x[0, s] += m
        feed[t] = x
        if _changes_state(target, ev, bit):
            to_twin.add(t)
        bit = 1 if ev == "S" else 0 if ev == "R" else bit
        wants.append([bool(w(ev, bit)) for w in wants_fn])
        t += P + int(wait)
    T = t + D_MAX
    real = booted.take(np.array([0]))
    twin = booted.take(np.array([0]))
    groups = {"whole": list(range(N))}
    groups.update(part_groups(h) or {})
    run_now = {g: 0 for g in groups}
    runs = {g: [] for g in groups}
    outs, refused, drained = [], 0, []
    for t in range(T):
        x = feed.get(t)
        outs.append(real.step(x)[0].tolist())
        drained.append(int(real.drained[0]))
        if x is not None:
            refused += int(real.refused_inlet[0].sum())
        twin.step(x if t in to_twin else None)
        for g, nodes in groups.items():
            same = bool((_part_state(real, nodes) == _part_state(twin, nodes)).all())
            if same:
                if run_now[g]:
                    runs[g].append(run_now[g])
                run_now[g] = 0
            else:
                run_now[g] += 1
    for g in groups:
        if run_now[g]:
            runs[g].append(None)  # never settled before the end
    real.check_books()
    twin.check_books()
    filled = int(real.filled[0] + twin.filled[0])
    return starts, wants, np.array(outs, np.int64), refused, runs, np.array(drained, np.int64), filled


def check_pipelined(h, scripts, P, gain=1, boot=None):
    """The six checks with pipelining (Kayra, 2026-11-30). The answer to an event is what comes out
    exactly d ticks after it, at the part's one fixed delay d, even when d is longer than P (so an
    answer may come out after later events have gone in). Each exit's d is the delay at which the most
    of its answers are right (the shortest on a tie); fixed delay needs one d for every exit.
    1 right: every answer right at d (gates and memory: and nothing out at any other tick);
    2 exactly m: every "on" answer is exactly gain x m; 3 one tick: nothing out at any tick that isn't
    an answer tick (NOT, which also answers the empty periods of a wait: nothing out except d ticks
    after a clock tick); 4 fixed delay: every
    "on" answer comes out at d; 5 clean: a single part settles within P after every event (as
    before); a composed part is clean when every part inside it settles within P (never differs from
    the twin for more than P ticks in a row); 6 drain outputs, as before."""
    target, m = h["target"], int(h["pulse"])
    bits, want_fn, warm, quiet_judged, window, names = _protocol(h, boot)
    warm = clock_boot(warm, P)
    scripts = [clocked(sc, P) for sc in scripts]
    Ex, outputs = exits_of(h), outputs_of(h)
    sinks = waste_sinks_of(h)
    booted = boot_part(graph_of(h), h["rules"], warm, Ex, sinks, busy_sinks_of(h))
    plays = [play_stream(h, sc, booted, P) for sc in scripts]
    sink_filled = int(booted.filled[0]) + sum(p[6] for p in plays)
    # drained orbs (information): per event kind, in the event's clock period; per empty period of a wait
    drained, idle = {}, {}
    for sc, (starts, _, _, _, _, dr, _) in zip(scripts, plays):
        for (ev, wait), t0 in zip(sc, starts):
            v = int(dr[t0:t0 + P].sum())
            drained.setdefault(ev, {})
            drained[ev][v] = drained[ev].get(v, 0) + 1
            for k in range(int(wait) // P):
                a = t0 + P * (k + 1)
                v = int(dr[a:a + P].sum())
                idle[v] = idle.get(v, 0) + 1
    score = np.zeros((Ex, D_MAX), np.int64)  # each exit's delay: the one at which most answers are right
    for starts, wants, outs, *_ in plays:
        for t0, wv in zip(starts, wants):
            for e, w in enumerate(wv):
                score[e] += (outs[t0:t0 + D_MAX, e] > 0) == w
    ds = [int(np.argmax(score[e])) for e in range(Ex)]
    want_out = gain * m
    n_events = n_on = scripts_right = wrong = loud = not_m = spread = unclean = refused = 0
    sizes, settle_max, never, on_wanted, on_at_d, delays = {}, 0, 0, 0, 0, {}
    groups = part_groups(h)
    for starts, wants, outs, ref, runs, *_ in plays:
        refused += ref
        ok = True
        for ev_k, (t0, wv) in enumerate(zip(starts, wants)):
            n_events += 1
            ev = None
            for e, w in enumerate(wv):
                v = int(outs[t0 + ds[e], e])
                if (v > 0) != w:
                    wrong += 1
                    ok = False
                if w:
                    on_wanted += 1
                    on_at_d += v > 0
                if w and v > 0:
                    n_on += 1
                    sizes[v] = sizes.get(v, 0) + 1
                    if v != want_out:
                        not_m += 1
        for e in range(Ex):
            answer_ticks = {t0 + ds[e] for t0 in starts}
            if quiet_judged:  # gates and memory: nothing out at any tick but an answer tick
                stray = [t for t in range(len(outs)) if t not in answer_ticks and outs[t, e] > 0]
                if stray:
                    loud += len(stray)
                    ok = False
            else:  # NOT answers the empty periods of a wait too, but only ever d ticks after a clock tick
                stray = [t for t in range(len(outs)) if (t - ds[e]) % P and outs[t, e] > 0]
            spread += len(stray)
        judged = {g: r for g, r in runs.items() if g != "whole"} if groups else {"whole": runs["whole"]}
        for g, r in judged.items():
            for L in r:
                if L is None:
                    never += 1
                    unclean += 1
                else:  # a stretch of L ticks off the twin means back on it L + 1 ticks after it began,
                    # the same count as the window reading's settle time
                    settle_max = max(settle_max, L + 1)
                    if L + 1 > P:
                        unclean += 1
        scripts_right += ok
    # the delays seen, per event kind: the delay of every exit that answered it
    for (sc, (starts, wants, outs, *_)) in zip(scripts, plays):
        for (ev, _), t0, wv in zip(sc, starts, wants):
            for e, w in enumerate(wv):
                if w and outs[t0 + ds[e], e] > 0:
                    delays.setdefault(ev, {})
                    delays[ev][ds[e]] = delays[ev].get(ds[e], 0) + 1
    one_d = len(set(ds)) == 1
    bounces = bounce_outputs(h)
    res = {
        "target": target, "pulse": m, "gain": gain, "clock": P, "pipelined": True, "scripts": len(scripts),
        "exits": Ex, "outputs": outputs, "scripts_right": scripts_right, "events": n_events, "on_answers": n_on,
        "wrong_answers": wrong, "loud_waits": loud, "not_m": not_m, "spread": spread, "unclean": unclean, "ground_nodes": ground_nodes(h),
        "refused_inputs": refused, "settle_time": settle_max if never == 0 else None, "never_settled": never,
        "window": P, "bounce_outputs": [list(e) for e in bounces],
        "out_sizes": {int(k): v for k, v in sorted(sizes.items())},
        "delays": {e: {int(k): v for k, v in sorted(per.items())} for e, per in delays.items()},
        "exit_delays": ds,
        "clean_judged": "every part inside" if groups else "the whole part",
        "checks": {
            "right": scripts_right == len(scripts),
            "exact_m": n_on > 0 and not_m == 0,
            "one_tick": n_on > 0 and spread == 0,
            "fixed_delay": one_d and on_wanted > 0 and on_at_d == on_wanted,
            "clean": unclean == 0,
            "drain_out": not bounces,
        },
    }
    res["delay"] = ds[0] if res["checks"]["fixed_delay"] else None
    res["waste_sinks"], res["sink_filled"] = sinks, sink_filled
    res["busy_sinks"] = busy_sinks_of(h)
    res["drained"] = {e: {int(k): v for k, v in sorted(per.items())} for e, per in drained.items()}
    res["drained_idle"] = {int(k): v for k, v in sorted(idle.items())}
    res["meets"] = all(res["checks"].values()) and sink_filled == 0
    res["gain_seen"] = gain_of(res)
    return res


def gain_of(res):
    """k when every "on" answer is the same k x m orbs (k > 1) in one tick at a fixed delay, with
    right answers and a clean reset: a gain-k candidate (a splitter is a gain-2 part). Else None."""
    c = res["checks"]
    sizes = list(res["out_sizes"])
    if (c["right"] and c["one_tick"] and c["fixed_delay"] and c["clean"] and len(sizes) == 1
            and sizes[0] > res["pulse"] and sizes[0] % res["pulse"] == 0):
        return sizes[0] // res["pulse"]
    return None


# ---- cycle time ---------------------------------------------------------------------------------
def _gap_scripts(h, gap, count, seed):
    """Event sequences for the cycle-time scan: (events, start offset, gaps). Half have every gap
    exactly `gap`, half have random gaps from gap to gap + 12; every row starts 0..23 quiet ticks
    after the boot, so wells are met at different phases."""
    rng = np.random.default_rng(seed + gap)
    evs = [[e for e, _ in sc] for sc in E.fresh_scripts(h["target"], count, 0, seed + 1000 + gap)]
    rows = []
    for k, ev in enumerate(evs):
        off = int(rng.integers(0, 24))
        gaps = [gap] * len(ev) if k % 2 == 0 else [int(g) for g in rng.integers(gap, gap + 13, len(ev))]
        rows.append((ev, off, gaps))
    return rows


def gap_right(h, gap, count=24, seed=31, boot=None):
    """True when every answer is right with events `gap` ticks apart: the answer to an event is the
    output in its first min(gap, window) ticks (the last event: its whole window); the rest of the
    gap is a wait, which must be silent for gates and memory (NOT is judged only in its windows,
    as in its test)."""
    bits, want_fn, warm, quiet, window, names = _protocol(h, boot)
    wants_fn = output_wants(h, boot)
    M, m = graph_of(h), int(h["pulse"])
    N, Ex = M.shape[0], exits_of(h)
    rows = _gap_scripts(h, gap, count, seed)
    B = len(rows)
    booted = boot_part(M, h["rules"], warm, Ex, waste_sinks_of(h), busy_sinks_of(h))
    b = booted.take(np.zeros(B, np.int64))
    slots = {e: [s for s in range(len(names)) if bb & (1 << s)] for e, bb in bits.items()}
    starts, wants = [], []
    for ev, off, gaps in rows:
        t, st, wt, bit = off, [], [], 0
        for e, g in zip(ev, gaps):
            st.append(t)
            bit = 1 if e == "S" else 0 if e == "R" else bit
            wt.append([bool(w(e, bit)) for w in wants_fn])
            t += g
        starts.append(st + [t - gaps[-1] + max(gaps[-1], window)])
        wants.append(wt)
    T = max(s[-1] for s in starts)
    feed = np.zeros((T, B, N), np.int64)
    for r, (ev, _, _) in enumerate(rows):
        for k, e in enumerate(ev):
            for s in slots[e]:
                feed[starts[r][k], r, s] += m
    outs = np.zeros((T, B, Ex), np.int64)
    for t in range(T):
        outs[t] = b.step(feed[t])
    b.check_books()
    if b.filled.any() or booted.filled.any():  # a waste sink took orbs: not a working gap
        return False
    for r in range(B):
        for k, ws in enumerate(wants[r]):
            a, nxt = starts[r][k], starts[r][k + 1]
            end = min(nxt, a + window)
            for e, w in enumerate(ws):
                if (outs[a:end, r, e].sum() > 0) != w:
                    return False
            if quiet and outs[end:nxt, r].sum() > 0:  # the rest of the gap is a wait
                return False
    return True


def clocks_that_work(h, scripts, periods, boot=None, gain=1, window=False):
    """The clock periods P (from `periods`) at which the part meets all six checks on `scripts`."""
    return [P for P in periods if check_part(h, scripts, boot, P=P, gain=gain, window=window)["meets"]]


def rated_cycle(cycle, settle):
    """The part's rated speed: the larger of its shortest all-right gap and its settle time (None
    when either is unknown: it never settles, or no gap up to CYCLE_MAX works)."""
    if cycle is None or settle is None:
        return None
    return max(cycle, settle)


def cycle_time(h, gmax=CYCLE_MAX, count=24, seed=31, boot=None):
    """(cycle time, gaps that fail): the cycle time is the smallest gap g such that every gap from g
    to gmax gives only right answers (None when even gmax fails); the failing gaps are listed so a
    part that works at some short gaps but not at longer ones is visible."""
    bad = [g for g in range(1, gmax + 1) if not gap_right(h, g, count, seed, boot)]
    if gmax in bad:
        return None, bad
    return (max(bad) + 1 if bad else 1), bad


# ---- input acceptance at rest ---------------------------------------------------------------------
def accepts_at_rest(h, phases=64, boot=None):
    """For every input node: at how many of `phases` resting moments (the ticks after the boot, so
    every well phase is met) an inlet packet of m, fed alone, is taken whole. A memory is checked
    in both resting states (bit 0 after the boot, bit 1 after a Set and its window).
    Returns {state: {input name: (accepted, tried)}}."""
    bits, want_fn, warm, _, window, names = _protocol(h, boot)
    M, m = graph_of(h), int(h["pulse"])
    N = M.shape[0]
    rests = {"rest": boot_part(M, h["rules"], warm, exits_of(h), waste_sinks_of(h), busy_sinks_of(h))}
    if h["target"] == "memory":
        b1 = rests["rest"].take(np.array([0]))
        x = np.zeros((1, N), np.int64)
        x[0, names.index("S")] = m
        b1.step(x)
        for _ in range(window - 1):
            b1.step()
        rests = {"bit 0": rests["rest"], "bit 1": b1}
    out = {}
    for state, b0 in rests.items():
        b = b0.take(np.array([0]))
        got = {nm: 0 for nm in names}
        for _ in range(phases):
            for k, nm in enumerate(names):
                c = b.take(np.array([0]))
                x = np.zeros((1, N), np.int64)
                x[0, k] = m
                c.step(x)
                got[nm] += int(c.refused_inlet[0, k] == 0)
                if c.filled.any():
                    raise ValueError(f"a sink left its state (input {nm} at rest, tick {c.first_filled})")
            b.step()
        if b.filled.any():
            raise ValueError(f"a sink left its state at rest (tick {b.first_filled})")
        out[state] = {nm: (got[nm], phases) for nm in names}
    return out


def accepts_all(acc):
    return bool(acc) and all(a == n for per in acc.values() for a, n in per.values())


# ---- orbs spent per operation (Kayra, 2026-12-01; information only, it decides nothing) ----------
SPENT_STARTS = 6  # clock ticks the event is tried on (wells whose period doesn't divide P change by phase)
SPENT_TICKS = 64  # how long each measuring run goes on after the event (covers every delay and settle)
SPENT_IDLE = 24   # clock periods of idling the idle cost is measured over
SPENT_HOW = ("orbs spent = orbs taken from the reservoir (inputs and well pumps the graph accepted; a refused "
             "packet goes straight back and isn't taken) minus orbs given out of the exits (every exit is an "
             "answer). Orbs into a ground node or a drain are both spent. Per event kind: a run with the event on a "
             "clock tick after the boot, minus the same run with no event, over the event's tick and the next "
             f"{SPENT_TICKS - 1} ticks, tried on {SPENT_STARTS} successive clock ticks. Idle: an empty run of "
             f"{SPENT_IDLE} clock periods after the boot, per period. Information only (Kayra, 2026-12-01).")


def _spend_run(b, feeds, ticks, grounds):
    """Run batch-of-one b for `ticks` ticks, feeding feeds[t] (or nothing). Returns the books of the
    stretch: inputs taken, well pumps taken, answer orbs (every exit is an answer exit), ground growth,
    drained orbs and orbs still inside elsewhere."""
    from .sim import pumps
    took_in = took_wells = got_ans = 0
    g0 = int(b.stored[0, grounds].sum()) if grounds else 0
    in0 = int(b.books()[0] - b.reservoir[0])  # every orb inside the graph (stored and in flight)
    for t in range(ticks):
        x = feeds.get(t)
        pumped = 0 if b.wells is None else int(pumps(b.wells, b.tick_no)[0].sum())
        out = b.step(x)[0]
        if x is not None:
            took_in += int(x.sum()) - int(b.refused_inlet[0].sum())
        took_wells += pumped - int(getattr(b, "refused_pump", np.zeros((1, 1)))[0].sum())
        got_ans += int(out.sum())
    g1 = int(b.stored[0, grounds].sum()) if grounds else 0
    inside = int(b.books()[0] - b.reservoir[0]) - in0
    # where the spent orbs went: ground nodes, drains (a refused fired packet whose rear is a drain, back to
    # the reservoir: the waste sinks' way, Kayra 2026-12-01), or still inside elsewhere (a part not yet back at
    # rest, or a memory now holding a 1)
    drained = took_in + took_wells - got_ans - inside
    return {"inputs": took_in, "wells": took_wells, "answer": got_ans, "grounds": g1 - g0,
            "drained": drained, "elsewhere": inside - (g1 - g0)}


def _spent(books):
    return books["inputs"] + books["wells"] - books["answer"]


def _span(vals):
    lo, hi = min(vals), max(vals)
    return lo if lo == hi else [lo, hi]


def orbs_spent(h, P=None, boot=None):
    """Orbs spent per operation on the clock P (Kayra, 2026-12-01): for each event kind, the orbs taken
    from the reservoir (accepted inputs and well pumps) minus the orbs given as the answer, beyond what
    the same stretch costs with no event; and the idle cost per clock period. A memory's events are
    measured in each stored state ("S on 0", "S on 1", ...). Information only: it decides nothing.
    Returns {"clock", "per_event": {kind: {"spent", "inputs", "wells", "answer", "grounds", "drained", "elsewhere"}},
    "idle_per_period", "idle": books of the idle run, "how"}; a value that depends on the clock tick the
    event lands on is given as [lowest, highest]."""
    P = int(h.get("clock", P or 12))
    bits, _, warm, _, _, names = _protocol(h, boot)
    warm = clock_boot(warm, P)
    M, m, target = graph_of(h), int(h["pulse"]), h["target"]
    N, Ex = M.shape[0], exits_of(h)
    T = np.array(h["weights"], np.int64).sum(axis=1)
    grounds = [i for i in range(N) if T[i] == 0]
    booted = boot_part(M, h["rules"], warm, Ex)
    slots = {e: [s for s in range(len(names)) if b & (1 << s)] for e, b in bits.items()}

    def feed(ev):
        x = np.zeros((1, N), np.int64)
        for s in slots[ev]:
            x[0, s] += m
        return x

    idle = _spend_run(booted.take(np.array([0])), {}, SPENT_IDLE * P, grounds)
    idle_pp = _spent(idle) / SPENT_IDLE
    kinds = [(ev, None) for ev in bits if ev != "-"]
    if target == "memory":
        kinds = [(ev, bit) for ev in bits for bit in (0, 1)]
    per = {}
    for ev, bit in kinds:
        rows = []
        for k in range(SPENT_STARTS):
            pre = {}
            if bit == 1:  # store a 1 first, then let it settle for two periods
                pre[0] = feed("S")
            lead = k * P + (3 * P if bit == 1 else 0)
            start = booted.take(np.array([0]))
            _spend_run(start, pre, lead, grounds)
            with_ev = _spend_run(start.take(np.array([0])), {0: feed(ev)}, SPENT_TICKS, grounds)
            without = _spend_run(start.take(np.array([0])), {}, SPENT_TICKS, grounds)
            rows.append({key: with_ev[key] - without[key] for key in with_ev})
        name = ev if bit is None else f"{ev} on {bit}"
        got = {key: _span([r[key] for r in rows]) for key in rows[0]}
        got["spent"] = _span([_spent(r) for r in rows])
        per[name] = got
    return {"clock": P, "per_event": per, "idle_per_period": idle_pp, "idle": idle, "how": SPENT_HOW}


def spent_text(sp):
    """'A 9, B 9, AB 12, idle 0 per period' for a card line."""
    if sp is None:
        return "not measured"
    parts = []
    for k, v in sp["per_event"].items():
        s = v["spent"]
        parts.append(f"{k} {s if not isinstance(s, list) else f'{s[0]}-{s[1]}'}")
    ip = sp["idle_per_period"]
    parts.append(f"idle {ip:g} per period")
    return ", ".join(parts)
