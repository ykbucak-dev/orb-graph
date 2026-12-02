# Starting the growing search from the blocker (2026-11-26)

Question: if part of the population starts from the hand-built 7-node "B blocks A" piece
(orbgraph/pieces.py, explained in tools/hand_block.py), does the growing search climb past the
0.833 "ignore B" trap on A AND NOT B, and does the piece help memory?

Rules: no-pushback-spill with leak 4, both versions (all at once, one at a time). K = 2, pop 1024,
up to 300 generations, 2 runs per search, max 8 nodes. Seeds: half the first generation and
half of each generation's newcomers (3% of the population) start from the blocker, its inputs
on a random choice of the input nodes, then `seed_noise` rounds of random weight changes.

## Results

| Search | Seed noise | Hits | Best scores |
|---|---|---|---|
| A AND NOT B, no seed (results/seed-none) | - | 0/4 | 0.833 everywhere |
| A AND NOT B, blocker | 2 | 4/4, all at generation 0 | 1.0 |
| A AND NOT B, blocker | 4 | 4/4, generation 0 to 10 | 1.0 |
| A AND NOT B, blocker | 6 | 3/4, generation 43 to 203 | 1.0 / 0.833 |
| A AND NOT B, blocker | 8 | 0/4 | 0.833 |
| memory, no seed | - | 0/4 | 0.875 everywhere |
| memory, blocker | 2 | 0/4 | 0.875 everywhere |

## What it means (blunt version)

- **The search does not climb.** In every run the best score jumps straight from 0.833 to 1.0,
  never anything in between. The hits at generation 0 are copies that the noise left
  undamaged (or changed harmlessly).
- **The later hits are lucky fresh copies, not repairs.** With noise 6 and no newcomers at all
  (immigrants 0, 4 seeds per rule version), the only hits were in generation 0; damaged copies
  were never fixed in 300 generations. So the seeded newcomers act as random sampling around the
  blocker, and a damaged blocker scores below the 0.833 trap and dies out.
- **Memory gains nothing.** The best is still "answer every Read" (0.875). Likely reason: with a
  leak of 4 ticks and waits of up to 24, any stored orb is gone before the next Read, so a bit
  would have to live in a loop that keeps firing. The blocker has no loop.

So the score landscape around the blocker is flat: being "almost a blocker" earns nothing over
ignoring B. Seeding works as a mechanism (and is useful for checking parts), but a known part
alone does not teach the search to build around it.

Ideas, not done: a score that rewards partial blocking (for example a share of AB events
silenced even when other answers are wrong), a loop piece for memory, or a longer leak for memory.

## Update: the gradual score (same day, Kayra's go)

`packed(target, gradual=True)` / `run_grow.py --gradual` (explained in `GRADUAL`, orbgraph/evolve.py).
A "should be silent" group now scores half its plain share plus half of
max(0, 1 - its mean output / the mean output of the should-answer events). A 1.0 still means an
exact pass. Check: the blocker with Z -> exit weight 1 (A alone 2 orbs, A and B 1 orb, "half a
blocker") scored 0.833 like ignoring B; it now scores 0.875. Ignoring B still scores 0.833.

Small runs, same settings as above (spill, leak 4, 300 generations, pop 1024):

| Search | Plain score | Gradual score |
|---|---|---|
| A AND NOT B, no seed, 2 runs per leak version | 0.833 in all 4 | 0.833, 0.833 (all); 0.851, 0.833 (one) |
| memory, no seed | 0.875 in all 4 | 0.875, 0.875 (all); 0.884, 0.883 (one) |
| A AND NOT B, damaged blockers (noise 6), no newcomers, 4 runs per version | hit only in the run whose first generation held a working copy; others 0.833 | the same hit (generation 0); others 0.833 to 0.871 |

What it means:
- The gradual score does give the search steps to climb: several runs now move up in small
  steps (0.833, 0.839, 0.843, 0.848, 0.851), which never happened before. Mostly with the
  one-at-a-time leak; with the all-at-once leak it barely moved.
- The steps are small and the climbs are slow: none got near 1.0 in 300 generations, and no
  damaged blocker was repaired. The climbing graphs still never fully silence A and B; they
  only answer it with fewer orbs.
- Memory moved from 0.875 to 0.884 by being slightly quieter on Read-while-0, still not storing a bit.

Gradual is off by default, so earlier results are unchanged.
