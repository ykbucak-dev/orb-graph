# What is the game's bounce in orb graph? (2026-11-26)

A study only: no rule in `orbgraph/` changed. Scripts: `tools/bounce_study.py` (a scratch copy of the
tick with one extra table, plus a random sample search) and `tools/bounce_grid.py` (turns a game
machine into a graph and runs it on the official scripts).

## Short answer

Today's orb graph pushback is **not** a faithful match. In the game, pushed-back orbs do not go back
into the sender. They swing around it and land in the sender's **rear** cell (the cell behind it), which
takes them like any arrival. So pushback is a **third place** orbs can go: a separate output that only
gets orbs when two batches collide. In orb graph today they go straight back into the sender, where
they pile up as leftovers. That is exactly the "leftovers break it" problem from the blocking study.

Adding a "rear" for each edge (where that edge's pushback lands) is the match. With it:

| Machine | Today's pushback (back into the sender) | Pushback to the rear |
|---|---|---|
| The game's 1x3 AND gate, as a 3-node graph | 1,933 / 2,884 answers right | **2,884 / 2,884** |
| The game's 5x5 memory, as a 19-node graph | 2,182 / 2,884 | **2,884 / 2,884** |
| A AND NOT B, found by the sample search, 4 nodes | 2,877 / 4,284 | **4,284 / 4,284** |

(Official scripts plus 200 to 300 held-out ones each; no stray output in any wait. No leak needed.)

## How the bounce works in the game (SPEC "Delivery and bouncing")

- A cell explodes when arrivals fill its room; the excess is pushed back, each sender getting
  floor(excess x batch / all arrivals).
- The pushed-back orbs land in the sender's rear cell next tick. The rear takes them like any arrival.
- If the rear's own explosion pushes them back too, they return to the sender. Returned orbs are never
  pushed back again (a bounce never chains).

## Why it enabled machines

Every machine the game built uses the bounce the same way: **the bounce is the answer wire**.

- **AND gate**: XA and XB each fire 2 orbs into G (room 2). Alone, a batch just fills G and leaves into a
  drain. Together, G pushes 1 orb back to each sender, and XB's lands behind XB: that is Q. A bounce only
  happens when two batches meet, so "meet" becomes "an orb on its own wire".
- **Memory**: the read meets M's firing in G the same way, and the strobe's pushed-back orb is Q. The
  other two rears that matter dump spare orbs into drills (B's pushback into D2, M's into D1), so nothing
  is left behind in the working cells.

Of the memory's 19 edges, only these 3 rears matter (tested one by one): the rest can point anywhere.
In all three machines a rear is either a dump (a ground node) or the output. That is the whole trick:
pushback **removes** colliding orbs from the working parts and sends them somewhere useful or harmless.

## The A AND NOT B the search found

```
A --1--> Bn   (rear: ground)      Bn --2--> ground
A --1--> ground                   Y  --2--> Bn   (rear: exit)
A --2--> Y                        pulse 4 into A and/or into Bn (B's input)
```

- A alone: Bn gets A's single (holds 1), then Y's 2 orbs: room 1, so 1 is pushed back, and Y's rear is the
  exit. Answer: 1 orb. Bn fires 2 into ground and is empty again.
- A and B: B's 4 orbs make Bn fire twice. A's single meets a full Bn and is pushed into ground, so when Y's
  batch arrives Bn has exactly room for it: no pushback, no answer.
- B alone: Bn fires twice into ground. Silent.

Everything ends empty after every event, so it works again and again. This is the blocking the
searches could never find: B doesn't stop A's orbs, it changes where the collision happens.

## The sample search (random graphs, weights up to 2, every input choice and pulse 1 to 4)

| | AND | XOR | A AND NOT B | memory |
|---|---|---|---|---|
| Today's pushback, 1.2M gate graphs (N=3,4,5), 300k memory graphs | 0 | 0 | 0 | 0 |
| With rears (60% of edges get a random rear), same counts | 2,013 | 0 | 1 (N=5) | 0 |

Random sampling is crude, but it was enough: repeatable ANDs appear at once (no search has found an AND
before), and the first A AND NOT B. XOR and memory still need a real search.

## What a rule switch would look like (Kayra's call)

- **`bounce` switch.** Off = today's rule (pushback back into the sender). On = each edge i -> j has a rear
  r(i, j): pushback from j to i lands in r next tick as a "bounce". If r explodes, the bounce's share
  returns to i (returned orbs are never pushed back). r can be any node, the exit, or a drain. With every
  rear set to the sender it is exactly today's rule (checked tick for tick on 300 random graphs).
- **Simpler version, one rear per node** instead of per edge. Every machine above still works with it
  (the memory's two nodes with several outputs don't care where their rear points). It adds one number per
  node to the search instead of one per edge. My recommendation: **start with one rear per node**, choices
  "itself (today), any node, or the exit". A ground node (threshold 0) already works as a drain, so a
  separate drain option isn't needed.
- It needs: sim.py, reference.py, the compiled tester and the search's mutations (a "change a rear"
  mutation). Since another thread is changing grow.py right now, that part should wait for it.
- Then a quick growing run on A AND NOT B, XOR and memory with rears, small first.

## Notes

- The leak is not needed for any of these. It fixed the spill blocker by clearing leftovers; rears avoid
  making leftovers in the first place, which is how the game does it.
- Not covered: vessel rules (capacity, spill when a cell can't burst). The memory and AND gate here are
  the classic-rule versions.

## Update: two exact rules, no rounding and no tiebreak (Kayra, 2026-11-26)

Kayra wants every rule exact: no rounding and never a tiebreak. A rear on the receiving node has no
reference point, so the rear stays the sender's (per edge). Two ways to decide who gets in, now in
`tools/bounce_study.py` as `step_mode` (mode 1 and 2; mode 0 is the game's rounded shares):

- **All or nothing** (mode 1): if everything arriving in a tick fits the room, it all goes in. If not,
  nothing goes in and every batch bounces back whole to its own sender's rear.
- **Equal shares** (mode 2, Kayra's rule): each batch gives 1 orb per round, all at once, until the room is
  filled. The last round may go past the room; that extra is kept (one batch can't make a second firing).
  The rest of each batch bounces to its sender's rear.

In both, returned orbs always go in, and a bounce that a full rear can't take returns to its sender.

| | game (rounded shares) | all or nothing | equal shares |
|---|---|---|---|
| 3-node AND (XA, XB into G; Q = rear of XB) | AND | AND | AND |
| same graph, G firing into the exit | OR | **XOR** | OR |
| the 4-node A AND NOT B above | works | fails | works |
| the game's 5x5 memory | works | fails | fails |

Random sample search (200,000 gate graphs and 50,000 memory graphs at each of N = 3, 4, 5, weights up
to 2, 60% of edges get a random rear; every input choice and pulse 1 to 4):

| rule | AND | XOR | A AND NOT B | memory |
|---|---|---|---|---|
| all or nothing | 1,059 | 8 | 6 | 0 |
| equal shares | 1,063 | 0 | 0 | 0 |

The smallest finds with all or nothing are 3 nodes:

```
XOR:          A --2--> G <--2-- B,  G --2--> exit,  rears of A->G and B->G: a drain.   pulse 2
              Alone, 2 orbs fit G's room of 2 and G fires. Together, 4 don't fit: both bounce away.

A AND NOT B:  A --2--> A (to itself), A --1--> G, B --2--> G, G --1--> exit, every rear a drain.  pulse 3
              A fires 1 into G (room 1): it fits, G answers. With B, 1 + 2 don't fit: all bounce away.
              (A keeps 2 orbs from its loop to itself as its resting state.)
```

So all or nothing gives AND, XOR and A AND NOT B in 3 nodes each, from a plain random sample. Equal shares
keeps the hand-built pieces but the sample found no new blockers. Neither found a memory yet; the game's
memory relies on 2 + 1 orbs into room 2 keeping all 3, so a memory needs a new design or a real search.

## Decision: the "fit" rule, now official (Kayra, 2026-11-26)

More exact rules were tried on the same sample (`python tools/bounce_study.py modes 200000 3,4,5,6,7`,
modes in `step_mode`; memory was searched only for heavy first, which found none):

| rule (mode) | AND | XOR | A AND NOT B |
|---|---|---|---|
| all or nothing (1) | 1,059 | 8 | 6 |
| equal shares (2) | 1,063 | 0 | 0 |
| heavy first: the first size that doesn't fit jams the door (3) | 1,054 | 12 | 6 |
| heavy first + the valve: a single misfit squeezes in (6) | 1,035 | 14 | 1 |
| heavy first + the valve only for a lone packet (7) | 1,025 | 13 | 0 |
| **misfits bounce, heavy first among the rest (5)** | **1,121** | **12** | **0** |

Mode 4 (light first) was only hand-checked: it loses the 3-node A AND NOT B.

Kayra chose mode 5: a packet that doesn't fit should not bounce smaller packets that do. It is
now the `overflow: "fit"` rule in `orbgraph/sim.py`, `reference.py` and the compiled tick, with
one rear per edge (`R`), and the growing search can change rears (`--rears`). The three ticks
(numpy, plain, compiled) agree with this study's `step_mode` tick for tick (mode 0 = `share`,
mode 5 = `fit`). On the growing search it found A AND NOT B in 2 of 3 short runs, where the
rounded shares with rears and fit without rears found none (README, "The exact overflow rule
and rears").
