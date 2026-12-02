"""A slow, plain-Python copy of one tick, written as simply as possible.

It exists only so the tests can check the fast numpy simulator against it, tick
for tick (the same idea as the game's FastSim vs real engine test). If you change
a rule, change it in sim.py and here, and the test tells you if they disagree.

Edge delays (Kayra's design of 2026-11-27, built 2026-11-30): every edge i -> j (and every edge
into an exit) has a delay D[i][j], a whole number of ticks. With no D every delay is 1, which is
the rule from before delays, line for line.
- delay 1: the packet lands next tick (as always);
- delay d > 1: it lands d ticks after its sender fired;
- delay 0: it lands in the same tick, in a "wave" after the firing (see `step`);
- a refused packet travels max(d, 1) ticks to its sender's rear, whatever the rear (the echo takes
  as long as the wire; Kayra, 2026-11-30). An echo into the exit counts like an exit edge, max(d, 1)
  - 1 ticks after the refusal, and one into a drain reaches the reservoir then, so delay 1 is
  exactly the old rule;
- into an exit: delay 0 and 1 count at once, delay d > 1 counts d - 1 ticks later (each extra tick
  of delay is one tick later).

The recorder (the viewer's run files, Kayra 2026-12-01): `step(..., rec=...)` tells a
`record.Recorder` about every landing, refusal, firing and wave as it happens. It only listens: every
`rec` line is behind `if rec`, changes nothing the tick does, and tests/test_record.py checks that a
run with the recorder and one without are the same, tick for tick.
"""


def step(W, rules, state, inputs, R=None, wells=None, D=None, rec=None):
    """W: list of lists (N x (N+E)). state: dict with 'stored' (list), 'flight'
    (dict (i, j) -> n), 'returned' (list), 'reservoir' (int), and 'quiet' (list,
    added when missing; only the leak uses it), 'bounce' (dict (sender i, node k) -> n,
    added when missing) and 'tick' (the tick number, added when missing).
    'flight', 'returned' and 'bounce' hold what lands next tick. With delays, two more keys are
    added when missing: 'later' (absolute tick -> {"flight", "bounce", "returned", "exits", "drain"},
    what lands two or more ticks from now), 'exit_due' (orbs reaching each exit next tick) and
    'drain_due' (echoes reaching a drain next tick: they go back to the reservoir then).
    R: rears, list of lists N x N, or None (every rear is the sender).
    wells: list of [n, k] per node, or None (no wells).
    D: delays, list of lists N x (N+E) like W, or None (every delay 1).
    rec: a record.Recorder, or None (it only listens; see the top of this file).
    Mutates state and returns the list of orbs reaching each exit."""
    N = len(W)
    E = len(W[0]) - N
    T = [sum(row) for row in W]
    stored = state["stored"]
    quiet = state.setdefault("quiet", [0] * N)
    bounce = state.setdefault("bounce", {})
    tick = state.setdefault("tick", 0)
    later = state.setdefault("later", {}) if D is not None else {}
    exit_due = state.setdefault("exit_due", [0] * E) if D is not None else [0] * E
    if rec:
        rec.begin(tick, N, E)  # also books the exit and drain echoes that come due now
    if D is not None:
        state["reservoir"] += state.get("drain_due", 0)  # echoes into a drain arriving now
    fit = rules.get("overflow", "share") == "fit"
    exits = list(exit_due)  # delayed exit orbs due this tick
    # what lands next tick (dt = 1) and later (dt > 1)
    nxt = {"flight": {}, "bounce": {}, "returned": [0] * N, "exits": [0] * E, "drain": 0}

    def bucket(dt):
        if dt == 1:
            return nxt
        return later.setdefault(tick + dt, {"flight": {}, "bounce": {}, "returned": [0] * N, "exits": [0] * E,
                                            "drain": 0})

    def delay(i, j):
        return 1 if D is None else D[i][j]

    def send_back(i, j, n):
        """n orbs of i's batch pushed back from j: to i's rear, after max(delay, 1) ticks. Into the
        exit or a drain they count one tick sooner, like an exit edge (at once for delay 0 and 1)."""
        r = 0 if R is None else R[i][j]
        dt = max(delay(i, j), 1)
        if rec:
            rec.refuse_packet(i, j, n, r, dt)
        b = bucket(dt)
        if r == 0:
            b["returned"][i] += n
        elif r > 0:
            b["bounce"][(i, r - 1)] = b["bounce"].get((i, r - 1), 0) + n
        elif r == -1:
            if dt == 1:
                exits[0] += n
            else:
                bucket(dt - 1)["exits"][0] += n
        else:
            if dt == 1:
                state["reservoir"] += n
            else:
                bucket(dt - 1)["drain"] += n

    def land(j, batches, bounces, outside, ret, wave=-1):
        """Packets landing on node j (batches: [(sender, n)], bounces: [(sender, n)], outside: [n],
        ret: returned orbs); adds what j keeps to stored[j] and sends the rest back. wave: -1 for the
        landing before any firing, else the wave number (only the recorder reads it)."""
        if rec:
            rec.land_begin(j, wave, batches, bounces, outside, ret)
        arrivals = sum(n for _, n in batches) + sum(n for _, n in bounces) + sum(outside) + ret
        if rules["pushback"] and T[j] > 0:
            room = max(T[j] - stored[j], 0)
            if not fit and arrivals >= room:
                excess = arrivals - room
                kept = arrivals
                for i, n in batches:
                    back = excess * n // arrivals
                    send_back(i, j, back)
                    kept -= back
                for i, n in bounces:
                    back = excess * n // arrivals
                    if rec:
                        rec.refuse_bounce(i, j, back)
                    nxt["returned"][i] += back
                    kept -= back
                for idx, n in enumerate(outside):  # refused orbs from outside go back to the reservoir
                    back = excess * n // arrivals
                    if rec:
                        rec.refuse_outside(j, idx, back)
                    state["reservoir"] += back
                    kept -= back
                arrivals = kept
            elif fit and arrivals > room and arrivals > ret:
                # whole packets, biggest size first; a size goes in only if all its packets fit
                left = room - ret
                kept = ret
                sizes = {n for _, n in batches + bounces} | set(outside)
                for size in sorted(sizes, reverse=True):
                    same_b = [i for i, n in batches if n == size]
                    same_r = [i for i, n in bounces if n == size]
                    same_o = [n for n in outside if n == size]
                    total = size * (len(same_b) + len(same_r) + len(same_o))
                    if total <= left:
                        left -= total
                        kept += total
                    else:
                        for i in same_b:
                            send_back(i, j, size)
                        for i in same_r:
                            if rec:
                                rec.refuse_bounce(i, j, size)
                            nxt["returned"][i] += size
                        if rec:
                            for idx, n in enumerate(outside):
                                if n == size:
                                    rec.refuse_outside(j, idx, size)
                        state["reservoir"] += size * len(same_o)
                arrivals = kept
        stored[j] += arrivals
        if rec:
            rec.land_end(j)

    inlet = rules.get("inputs", "drop") == "inlet"
    outside = [[] for _ in range(N)]  # packets from outside landing on each node this tick
    received = [False] * N
    for i in range(N):
        if inputs[i] > 0:
            received[i] = True
            state["reservoir"] -= inputs[i]
            if inlet:
                outside[i].append(inputs[i])
            else:
                stored[i] += inputs[i]
            if rec:
                rec.outside(i, inputs[i], "input", inlet)
        if wells is not None:
            n, k = wells[i]
            if n > 0 and k > 0 and (tick + 1) % k == 0:
                state["reservoir"] -= n
                outside[i].append(n)
                if rec:
                    rec.outside(i, n, "well", True)

    # landing: everything due this tick
    for j in range(N):
        batches = [(i, state["flight"].get((i, j), 0)) for i in range(N)]
        batches = [(i, n) for i, n in batches if n > 0]
        bounces = [(i, bounce.get((i, j), 0)) for i in range(N)]
        bounces = [(i, n) for i, n in bounces if n > 0]
        ret = state["returned"][j]
        if not batches and not bounces and not outside[j] and ret == 0:
            continue
        received[j] = True
        land(j, batches, bounces, outside[j], ret)
    if rec:
        rec.snap(-1, stored, state["reservoir"])

    # firing, in waves: wave 0 is every node at its threshold; a delay-0 edge's packet lands in the
    # next wave, and a node full after a wave that has not fired yet this tick fires then. A node
    # fires at most once per tick, so there are at most N waves (never a "loop until stable").
    fired = [False] * N
    wave = [i for i in range(N) if T[i] > 0 and stored[i] >= T[i]]
    wn = 0  # the wave number: firings are waves 0, 2, 4, ..., the delay-0 landings 1, 3, 5, ...
    while wave:
        now = []  # this wave's delay-0 packets: (sender, target, n)
        for i in wave:
            fired[i] = True
            if rec:
                rec.fire(i, wn, T[i])
            for j in range(N):
                if W[i][j]:
                    d = delay(i, j)
                    if rec:
                        rec.send(i, j, W[i][j], d)
                    if d == 0:
                        now.append((i, j, W[i][j]))
                    else:
                        b = bucket(d)
                        b["flight"][(i, j)] = b["flight"].get((i, j), 0) + W[i][j]
            for e in range(E):
                d = delay(i, N + e)
                if rec and W[i][N + e]:
                    rec.send_exit(i, e, W[i][N + e], d)
                if d <= 1:
                    exits[e] += W[i][N + e]
                else:
                    bucket(d - 1)["exits"][e] += W[i][N + e]
            stored[i] -= T[i]
            if not rules["pushback"] and not rules["keep_excess"]:
                if rec and stored[i]:
                    rec.spill(i, stored[i])
                state["reservoir"] += stored[i]
                stored[i] = 0
        if rec:
            rec.snap(wn, stored, state["reservoir"])
        landed = False
        for j in range(N):
            batches = [(i, n) for i, jj, n in now if jj == j]
            if batches:
                received[j] = True
                land(j, batches, [], [], 0, wn + 1)
                landed = True
        if rec and landed:
            rec.snap(wn + 1, stored, state["reservoir"])
        wn += 2
        wave = [i for i in range(N) if not fired[i] and T[i] > 0 and stored[i] >= T[i]]

    state["reservoir"] += sum(exits)
    leak = rules.get("leak", 0)
    one = rules.get("leak_mode", "all") == "one"
    if leak:
        for i in range(N):
            if received[i] or fired[i]:
                quiet[i] = 0
            else:
                quiet[i] += 1
            if T[i] > 0 and stored[i] > 0 and quiet[i] >= leak:
                lost = 1 if one else stored[i]
                if rec:
                    rec.leak(i, lost)
                stored[i] -= lost
                state["reservoir"] += lost
                if one:
                    quiet[i] = 0
    # what was booked for tick + 1 from earlier ticks joins what this tick sent
    due = later.pop(tick + 1, None)
    if due is not None:
        for key in ("flight", "bounce"):
            for ij, n in due[key].items():
                nxt[key][ij] = nxt[key].get(ij, 0) + n
        for i in range(N):
            nxt["returned"][i] += due["returned"][i]
        for e in range(E):
            nxt["exits"][e] += due["exits"][e]
        nxt["drain"] += due["drain"]
    state["flight"] = nxt["flight"]
    state["returned"] = nxt["returned"]
    state["bounce"] = nxt["bounce"]
    if D is not None:
        state["exit_due"] = nxt["exits"]
        state["drain_due"] = nxt["drain"]
    state["tick"] = tick + 1
    if rec:
        rec.end(stored, state["reservoir"], exits)
    return exits


def books(state):
    """Every orb the state holds outside the reservoir plus the reservoir (for conservation)."""
    total = state["reservoir"] + sum(state["stored"]) + sum(state["flight"].values())
    total += sum(state["returned"]) + sum(state.get("bounce", {}).values()) + sum(state.get("exit_due", []))
    total += state.get("drain_due", 0)
    for b in state.get("later", {}).values():
        total += sum(b["flight"].values()) + sum(b["bounce"].values()) + sum(b["returned"]) + sum(b["exits"])
        total += b["drain"]
    return total
