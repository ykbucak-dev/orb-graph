"""The GPU score must be exactly the CPU score (not just close) on random graphs, every target
and every rule set. Skipped when numba sees no graphics card; to run it anyway without one,
set NUMBA_ENABLE_CUDASIM=1 (numba's simulator, slow, so the population is kept small)."""

import os

import numpy as np
import pytest

from orbgraph import evolve as E
from orbgraph import gpu
from orbgraph.sim import rules as make_rules

pytestmark = pytest.mark.skipif(not gpu.available(), reason="no CUDA graphics card (set NUMBA_ENABLE_CUDASIM=1)")

SIM = os.environ.get("NUMBA_ENABLE_CUDASIM") == "1"
P = 24 if SIM else 4096
RULES = [make_rules(True, True), make_rules(False, True), make_rules(False, False)]


@pytest.mark.parametrize("target", ["AND", "NOT", "memory"] if SIM else E.TARGETS)
@pytest.mark.parametrize("N", [4] if SIM else [3, 5, 6, 8])
def test_gpu_scores_equal_cpu(target, N):
    rng = np.random.default_rng(N * 100 + len(target))
    pk = E.packed(target)
    sizes = np.array(E.X.PROTOCOL["pulse_sizes"])
    for r in RULES:
        for K in (2, 3):
            M = E.random_graphs(rng, P, N, K, zero=0.5)
            pulses = rng.choice(sizes, P)
            cpu = E.score(M, pulses, r, pk)
            g = gpu.score(M, pulses, r, pk)
            assert np.array_equal(cpu, g), (r, K, np.nonzero(cpu != g)[0][:5])
            # the group counts must match evolve.groups too, for a few graphs
            ok, n = gpu.counts(M[:3], pulses[:3], r, pk)
            for i in range(3):
                want = E.groups(M[i], int(pulses[i]), r, pk)
                got = {nm: [int(a), int(b)] for nm, a, b in zip(pk["gnames"], ok[i], n[i]) if b}
                assert got == want
