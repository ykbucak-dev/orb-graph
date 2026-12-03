"""The recorder: what the viewer plays (roadmap step 4, planned with Kayra 2026-12-01).

`reference.step(..., rec=Recorder())` tells the recorder about everything that happens inside a tick,
in order: the packets from outside (inputs, wells), every landing (what was taken, what was refused
and where the refused orbs went), every firing and every packet it sends, the waves of delay-0
packets, leaks and spills. The recorder only listens: it never changes the state, and a run with it
is the same as a run without it, tick for tick (tests/test_record.py).

Besides the events, the recorder keeps its own list of **every orb in flight** (Kayra, 2026-12-01):
packets on edges, echoes heading to a rear node, orbs pushed back to their sender, output and drain
echoes that count later. The tick itself keeps these as sums (a node's returned orbs, say, with no
record of which edge they came back from); the recorder keeps each one apart, with its source edge
where it has one and its ticks left. After every tick it checks two things, and stops the run with an
error if either fails:

- its list, added up the tick's way, equals the tick's own sums exactly (so nothing is missing or
  extra, `matches`);
- the orb count: orbs out of the reservoir = orbs stored + orbs in flight (`end`).

Words used in the run file (one dict per tick, see `tick_record`):

- **wave**: -1 is the landing at the start of a tick (everything due, plus inputs and wells), before
  anything fires. Then waves 0, 2, 4, ... are firings and waves 1, 3, 5, ... the delay-0 packets
  landing (docs/how-it-works.md "Edge delays"). A tick without delay-0 edges has waves -1 and 0 only.
- an orb in flight (`flying`): {"kind", "n", "from", "to", "edge", "left", "total"}. kind is
  "packet" (fired along an edge), "echo" (refused, heading to its rear: the sender, a rear node,
  the exit or a drain) or "return" (a bounce its rear node refused, going back to the sender). from
  and to are node numbers, "exit <e>" or "drain"; edge is the edge the orbs were fired along ([i, j];
  column N + e for exit e), or None for orbs from outside; left is the ticks until it arrives (1 =
  next tick) out of total.
"""


def _due_key(it):
    """How the tick books an item: (place, key) as in reference.step's state."""
    k = it["book"]
    if k == "flight":
        return "flight", (it["sender"], it["node"])
    if k == "bounce":
        return "bounce", (it["sender"], it["node"])
    if k == "returned":
        return "returned", it["node"]
    if k == "exit":
        return "exits", it["exit"]
    return "drain", None


class Recorder:
    """Listens to reference.step. After a run, `ticks` holds one record per tick (see tick_record)."""

    def __init__(self):
        self.items = []   # every orb in flight (see the top of this file), with "due" (absolute tick)
        self.ticks = []
        self.tick = None
        self.weights = None  # set by the run when a controller changes them, saved with the tick

    # ---- the hooks reference.step calls -----------------------------------------------------
    def begin(self, tick, N, E):
        self.tick, self.N, self.E = tick, N, E
        self.events, self.subs = [], []
        self._outside = [[] for _ in range(N)]  # this tick's packets from outside, per node, in order
        self._landing = None
        self.out = [0] * E
        # output and drain echoes (and delayed exit packets) that come due now count at once
        keep = []
        for it in self.items:
            if it["due"] == tick and it["book"] in ("exit", "drain"):
                ev = {"k": "arrive", "wave": -1, "to": it["to"], "n": it["n"], "edge": it["edge"], "what": it["kind"]}
                if it["book"] == "exit":
                    self.out[it["exit"]] += it["n"]
                self.events.append(ev)
            else:
                keep.append(it)
        self.items = keep

    def outside(self, j, n, src, lands):
        """n orbs from outside (src "input" or "well") for node j. lands: they land by the rules
        (inlet, wells); False = dropped straight in (the old "drop" inputs)."""
        if lands:
            self._outside[j].append(src)
        else:
            self.events.append({"k": "land", "wave": -1, "node": j, "what": src, "n": n, "took": n, "back": 0})

    def _pop(self, book, sender, node):
        got, keep = [], []
        for it in self.items:
            if it["due"] == self.tick and it["book"] == book and it["node"] == node and \
                    (book == "returned" or it["sender"] == sender):
                got.append(it)
            else:
                keep.append(it)
        self.items = keep
        return got

    def land_begin(self, j, wave, batches, bounces, outside, ret):
        recs = []
        for i, n in batches:
            pieces = [] if wave >= 0 else self._pop("flight", i, j)
            if wave < 0:
                self._expect(pieces, n, f"packet {i} -> {j}")
            recs.append({"k": "land", "wave": wave, "node": j, "what": "packet", "from": i, "edge": [i, j], "n": n,
                         "took": n, "back": 0})
        for i, n in bounces:
            pieces = self._pop("bounce", i, j)
            self._expect(pieces, n, f"bounce from {i} onto {j}")
            recs.append({"k": "land", "wave": wave, "node": j, "what": "bounce", "from": i, "n": n, "took": n,
                         "back": 0, "pieces": [[p["edge"], p["n"]] for p in pieces]})
        for idx, n in enumerate(outside):
            recs.append({"k": "land", "wave": wave, "node": j, "what": self._outside[j][idx], "n": n, "took": n,
                         "back": 0, "idx": idx})
        if ret:
            pieces = self._pop("returned", None, j)
            self._expect(pieces, ret, f"returned orbs onto {j}")
            for p in pieces:
                recs.append({"k": "land", "wave": wave, "node": j, "what": "returned", "from": p["from"],
                             "edge": p["edge"], "n": p["n"], "took": p["n"], "back": 0})
        self._landing = recs

    def _expect(self, pieces, n, what):
        if sum(p["n"] for p in pieces) != n:
            raise AssertionError(f"tick {self.tick}: the recorder expected {n} orbs ({what}), its list has "
                                 f"{sum(p['n'] for p in pieces)}")

    def _rec(self, what, key, val):
        for r in self._landing:
            if r["what"] == what and r.get(key) == val:
                return r
        raise AssertionError(f"tick {self.tick}: no landing {what} with {key} {val}")

    def refuse_packet(self, i, j, n, r, dt):
        """n orbs of i's packet refused at j; they travel dt ticks to i's rear r (reference codes)."""
        if n <= 0:
            return
        rec = self._rec("packet", "from", i)
        rec["took"] -= n
        rec["back"] += n
        edge = [i, j]
        if r == 0:
            rec["to"] = i
            self._fly("echo", n, j, i, edge, dt, "returned", node=i)
        elif r > 0:
            rec["to"] = r - 1
            self._fly("echo", n, j, r - 1, edge, dt, "bounce", node=r - 1, sender=i)
        elif r == -1:
            rec["to"] = "exit 0"
            if dt == 1:
                self.out[0] += n
            else:
                self._fly("echo", n, j, "exit 0", edge, dt - 1, "exit", exit=0)
        else:
            rec["to"] = "drain"
            if dt > 1:
                self._fly("echo", n, j, "drain", edge, dt - 1, "drain")
        rec["ticks"] = dt

    def refuse_bounce(self, i, k, n):
        """n orbs of the bounce from sender i refused at its rear node k: back into i next tick."""
        if n <= 0:
            return
        rec = self._rec("bounce", "from", i)
        rec["took"] -= n
        rec["back"] += n
        rec["to"] = i
        rec["ticks"] = 1
        left = n
        for edge, pn in rec["pieces"]:  # split by source edge, in order (whole pieces under fit)
            m = min(pn, left)
            if m:
                self._fly("return", m, k, i, edge, 1, "returned", node=i)
            left -= m

    def refuse_outside(self, j, idx, n):
        if n <= 0:
            return
        rec = self._rec(self._outside[j][idx], "idx", idx)
        rec["took"] -= n
        rec["back"] += n
        rec["to"] = "reservoir"

    def land_end(self, j):
        for r in self._landing:
            r.pop("idx", None)
            self.events.append(r)
        self._landing = None

    def fire(self, i, wave, threshold):
        self.events.append({"k": "fire", "wave": wave, "node": i, "n": threshold})
        self._wave = wave

    def send(self, i, j, n, d):
        self.events.append({"k": "send", "wave": self._wave, "from": i, "to": j, "edge": [i, j], "n": n, "delay": d})
        if d > 0:
            self._fly("packet", n, i, j, [i, j], d, "flight", node=j, sender=i)

    def send_exit(self, i, e, n, d):
        self.events.append({"k": "send", "wave": self._wave, "from": i, "to": f"exit {e}", "edge": [i, self.N + e],
                            "n": n, "delay": d})
        if d <= 1:
            self.out[e] += n
        else:
            self._fly("packet", n, i, f"exit {e}", [i, self.N + e], d - 1, "exit", exit=e)

    def spill(self, i, n):
        self.events.append({"k": "spill", "wave": self._wave, "node": i, "n": n})

    def leak(self, i, n):
        self.events.append({"k": "leak", "wave": "leak", "node": i, "n": n})

    def snap(self, wave, stored, reservoir):
        self.subs.append({"wave": wave, "stored": list(stored), "reservoir": reservoir})

    def end(self, stored, reservoir, exits):
        if list(exits) != self.out:
            raise AssertionError(f"tick {self.tick}: exits {list(exits)}, the recorder counted {self.out}")
        flying = sum(it["n"] for it in self.items)
        if -reservoir != sum(stored) + flying:
            raise AssertionError(f"tick {self.tick}: orb count off: {-reservoir} out of the reservoir, "
                                 f"{sum(stored)} stored + {flying} in flight")
        self.ticks.append(self.tick_record(stored, reservoir))

    # ---- helpers ------------------------------------------------------------------------------
    def _fly(self, kind, n, frm, to, edge, dt, book, node=None, sender=None, exit=None):
        self.items.append({"kind": kind, "n": n, "from": frm, "to": to, "edge": edge, "due": self.tick + dt,
                           "total": dt, "book": book, "node": node, "sender": sender, "exit": exit})

    def tick_record(self, stored, reservoir):
        """One tick of the run file: {"tick", "events" (in order, each with its wave), "subs" (stored
        orbs and reservoir after each wave), "stored", "reservoir", "out" (orbs counted at each exit),
        "flying" (every orb in flight at the end of the tick), "weights" (only on a tick a controller
        changed them)}. The reservoir starts at 0, so -reservoir is the orbs out of it."""
        t = {"tick": self.tick, "events": self.events, "subs": self.subs, "stored": list(stored),
             "reservoir": reservoir, "out": list(self.out),
             "flying": [{"kind": it["kind"], "n": it["n"], "from": it["from"], "to": it["to"], "edge": it["edge"],
                         "left": it["due"] - self.tick, "total": it["total"]} for it in self.items]}
        if self.weights is not None:
            t["weights"] = self.weights
            self.weights = None
        return t

    def matches(self, state):
        """True when the list of orbs in flight, added up the tick's way, is exactly the tick's own
        sums in `state` (right after step). Zero entries don't count."""
        now = state["tick"]
        want = {}

        def add(due, place, key, n):
            if n:
                k = (due, place, key)
                want[k] = want.get(k, 0) + n
        for (i, j), n in state["flight"].items():
            add(now, "flight", (i, j), n)
        for (i, k), n in state.get("bounce", {}).items():
            add(now, "bounce", (i, k), n)
        for i, n in enumerate(state["returned"]):
            add(now, "returned", i, n)
        for e, n in enumerate(state.get("exit_due", [])):
            add(now, "exits", e, n)
        add(now, "drain", None, state.get("drain_due", 0))
        for due, b in state.get("later", {}).items():
            for (i, j), n in b["flight"].items():
                add(due, "flight", (i, j), n)
            for (i, k), n in b["bounce"].items():
                add(due, "bounce", (i, k), n)
            for i, n in enumerate(b["returned"]):
                add(due, "returned", i, n)
            for e, n in enumerate(b["exits"]):
                add(due, "exits", e, n)
            add(due, "drain", None, b["drain"])
        got = {}
        for it in self.items:
            place, key = _due_key(it)
            k = (it["due"], place, key)
            got[k] = got.get(k, 0) + it["n"]
        return got == want
