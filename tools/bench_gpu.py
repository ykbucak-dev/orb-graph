"""How fast is the GPU score compared with the CPU score? Times one generation's scoring
(no search, nothing is looked for) for several population sizes and graph sizes.

    python tools/bench_gpu.py                     # N = 6 and 8, populations 2k to 128k
    python tools/bench_gpu.py --N 6 --pops 2048,65536 --target memory
"""

import argparse
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from orbgraph import evolve as E  # noqa: E402
from orbgraph import gpu  # noqa: E402
from orbgraph.sim import rules as make_rules  # noqa: E402


def best_time(fn, reps):
    t = []
    for _ in range(reps):
        t0 = time.perf_counter()
        fn()
        t.append(time.perf_counter() - t0)
    return min(t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--N", default="6,8")
    ap.add_argument("--K", type=int, default=2)
    ap.add_argument("--pops", default="2048,8192,32768,131072")
    ap.add_argument("--target", default="AND")
    ap.add_argument("--reps", type=int, default=3)
    a = ap.parse_args()
    r = make_rules(True, True)
    pk = E.packed(a.target)
    sizes = np.array(E.X.PROTOCOL["pulse_sizes"])
    try:
        from numba import cuda
        name = cuda.get_current_device().name
        print("GPU:", name.decode() if isinstance(name, bytes) else name)
    except Exception:
        print("GPU: (name unknown; simulator?)")
    print(f"CPU threads: {os.cpu_count()}, target {a.target}, K={a.K}, rules pushback")
    print(f"{'N':>2} {'pop':>7} {'CPU us/graph':>13} {'GPU us/graph':>13} {'GPU faster by':>14} {'same scores':>12}")
    for N in [int(n) for n in a.N.split(",")]:
        rng = np.random.default_rng(N)
        warm = E.random_graphs(rng, 256, N, a.K)
        wp = rng.choice(sizes, 256)
        E.score(warm, wp, r, pk)          # compile both before timing
        gpu.score(warm, wp, r, pk)
        for P in [int(p) for p in a.pops.split(",")]:
            M = E.random_graphs(rng, P, N, a.K)
            pulses = rng.choice(sizes, P)
            tc = best_time(lambda: E.score(M, pulses, r, pk), a.reps)
            tg = best_time(lambda: gpu.score(M, pulses, r, pk), a.reps)
            same = np.array_equal(E.score(M, pulses, r, pk), gpu.score(M, pulses, r, pk))
            print(f"{N:>2} {P:>7} {tc / P * 1e6:>13.2f} {tg / P * 1e6:>13.2f} {tc / tg:>13.1f}x {str(same):>12}",
                  flush=True)


if __name__ == "__main__":
    main()
