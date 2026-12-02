# Can B block A? (2026-11-26)

The question: can a graph answer when A arrives alone, but stay silent when A and B arrive
together? That is the core of A AND NOT B, and every search so far stalls right there.

## Short answer

| Rule switch | Can B block A once? | Can it pass the real script test? |
|---|---|---|
| no pushback, keep excess | **Never.** Proven (below). | Never. Also NOT, XOR and memory can never pass. |
| no pushback, spill | **Yes.** Hand-built, 7 nodes. | Not with the current rules: leftover orbs break the next events. With a pretend "leak" rule it passes every script. |
| pushback | Only from a primed start (search found 360 small graphs). From an empty graph: none found. | Not found. |

## 1. Keep excess, no pushback: more orbs in never means fewer out

Under these rules, how often a node has fired so far only depends on how many orbs it has
received so far: it fires once per tick while it holds at least its threshold. Giving the
graph extra orbs (B's pulse) can only make every node receive at least as many, so every node
has fired at least as often at every tick, and the exit has received at least as much.
(Written as a formula: firings_i(t) = min(firings_i(t-1) + 1, floor(received_i(t) / T_i)),
and received_i(t) grows with the other nodes' firings. Both only go up when inputs go up.)

So with B added, the output is never smaller. Consequences, all impossible under keep:
- A AND NOT B and XOR (AB must give less than A),
- NOT (a pulse must give less than no pulse),
- memory (S R Rd must give less than S Rd, and R is extra input).

Checked on random graphs: in 20,000 random histories, adding an orb never lowered the output
with keep, but did in thousands of cases with spill and with pushback.
**So for these four targets, the keep runs (a third of every search) could never have succeeded.**

## 2. Spill: a hand-built blocker (tools/hand_block.py)

        A --1--> X --2--> Y --1--> Z --2--> exit
        A --1--> Q --1--> X
        A --1--> R --1--> Y
        B --1--> X                      (pulse 3)

- A alone: X fills up over two ticks and fires late. Y gets two separate arrivals (from R,
  then from X), fires twice, Z collects 2 and fires into the exit.
- A and B: B's orb makes X fire one tick early. X's batch now reaches Y on the same tick
  as R's, so Y fires only once and spills the extra orb. Z collects 1 and stays silent.
- B alone: X holds one orb and waits. Silent.

The trick is that spill throws away orbs when two batches land together, so B can make A's
orbs collide. From an empty graph it works perfectly.

## 3. Why it still fails the real test

Blocking leaves orbs waiting (1 in X, 1 in Z after A and B; 1 in X after B). Nothing ever
clears a waiting orb except the node firing, and these nodes firing is exactly what makes the
output. The next event then behaves differently: official score 0.666 (A 18/29, B 16/30,
AB 15/25). The searches' near misses (0.87 to 0.92) fail the same way.

A pretend rule, tried in a scratch copy only (not added to the simulator): a node that has
received nothing for L ticks drops its stored orbs back to the reservoir. With it, the same
7-node graph gets **84/84 on the official scripts and 280/280 on the 20 held-out scripts**,
for any L from 2 to 8 (83/84 at 11). This is like the game's decay of idle land.

## 4. Pushback

Pushback can block from a primed start: a node that is nearly full bounces A's orbs back to
the sender, and that bounce is what carries the signal on. If B fires that node first, it is
empty, swallows A's orbs instead, and the signal dies (example: weights
[[0,2,1,0],[2,0,2,0],[2,1,0,1]], start stored (2,3,0), pulse 1). But the real test starts
three scripts from an empty graph with A or AB first, and from empty no blocker was found:
all graphs N=3 K<=3 and N=4 K=1, 20M+100M samples of N=4 K=2-3, 200M of N=5 K=1, and 6,000
hill climbs at N=5 K=2 (tools/block_search.py, tools/block_climb.py).

## What would change things (Kayra's call)

1. Drop the keep rule set for A AND NOT B, XOR, NOT and memory: it can never succeed.
2. Add a forgetting rule (leak/decay of idle stored orbs) as a new switch. On spill it turns
   the hand-built blocker into a full A AND NOT B. It would need a fresh search to see what
   else it opens up.
3. Without a rule change, a resettable A AND NOT B would need leftover orbs to always be
   cleaned up by the next events. I found no way to do that; I can't prove it is impossible.

## Update: the leak switch is in (same day)

Kayra said go, so `leak` and `leak_mode` ("all" or "one") are now real rules in sim.py,
reference.py and the compiled scorers (the GPU score refuses a leak for now). Name a rule set like
`no-pushback-spill+leak4-one` in the run tools. The searches now skip keep rules for
A AND NOT B, B AND NOT A, XOR, NOT and memory.

- The hand-built graph scores 1.0 on the real compiled scorer and passes the exact check,
  official and held-out scripts, for leak 2, 4 and 8, in both versions.
- Quick growing runs (spill, leak 4, both versions; results/grow-leak-small and
  results/grow-leak-anotb) found nothing: A AND NOT B best 0.833 in 6 runs, memory 0.875 in 2.
  The best A AND NOT B is the old trap, a 3-node graph that ignores B. That's lower than
  the 0.917 without a leak, because the old near misses relied on stored orbs that now leak
  away. So the gate now exists, but the search can't climb to it yet.
