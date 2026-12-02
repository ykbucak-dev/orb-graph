"""Controllers and labels (Kayra, 2026-11-26). Run with:  python -m pytest -q"""

import numpy as np
import pytest

from orbgraph import controllers as C
from orbgraph import reference
from orbgraph.sim import rules

R_OFFICIAL = rules(overflow="fit", inputs="inlet")


def test_the_highest_kind_of_help_names_the_run():
    assert C.label_of() == "self-sustained"
    assert C.label_of(orbs_fed=True) == "blind-controlled"
    assert C.label_of(settings_edited=True) == "blind-controlled"
    assert C.label_of(orbs_fed=True, settings_edited=True, agent=True) == "agent-controlled"
    assert C.record(orbs_fed=True)["outside"] == {"orbs_fed": True, "settings_edited": False, "agent": False}


def test_a_graph_on_its_own_wells_is_self_sustained():
    out, rec = C.run([[0, 2]], R_OFFICIAL, 14, wells=[[1, 3]])
    assert rec["label"] == "self-sustained"
    assert np.nonzero(out[:, 0])[0].tolist() == [5, 11]  # the well is a clock


def test_feeding_orbs_makes_it_blind_controlled():
    _, rec = C.run([[0, 2]], R_OFFICIAL, 5, inputs=lambda t: [2] if t == 1 else None)
    assert rec["label"] == "blind-controlled" and rec["outside"]["orbs_fed"]


def test_a_lever():
    """Node 0 pumps 1 orb a tick (well (1, 1)) and passes it to node 1, a ground node. A blind
    controller owning node 0 adds a give to the exit at tick 5 and removes the one to node 1 at
    tick 6: from then on the orbs come out. That is a lever someone flips."""
    W = [[0, 1, 0], [0, 0, 0]]
    lever = C.BlindController([0], [(5, 0, 2, +1), (6, 0, 1, -1)])
    out, rec = C.run(W, R_OFFICIAL, 12, wells=[[1, 1], [0, 0]], controllers=[lever])
    assert rec["label"] == "blind-controlled" and rec["outside"]["settings_edited"]
    assert not out[:6, 0].any() and out[6:, 0].all()


def test_controlled_run_matches_the_reference():
    """Random graphs and random valid plans: the controlled numpy run and the plain reference,
    with the same changes made to its weights, agree tick for tick."""
    rng = np.random.default_rng(51)
    for trial in range(60):
        N = int(rng.integers(2, 5))
        W = rng.integers(0, 3, (N, N + 1)) * (rng.random((N, N + 1)) < 0.5)
        Rr = rng.integers(-2, N + 1, (N, N)) * (rng.random((N, N)) < 0.4)
        wells = np.stack([rng.integers(0, 3, N), rng.integers(0, 4, N)], 1) * (rng.random((N, 1)) < 0.5)
        owned = [int(n) for n in rng.permutation(N)[: rng.integers(1, N + 1)]]
        plan, Wt = [], W.copy()
        for t in range(0, 40, 2):
            n, c = int(rng.choice(owned)), int(rng.integers(0, N + 1))
            d = 1 if Wt[n, c] == 0 or rng.random() < 0.5 else -1
            Wt[n, c] += d
            plan.append((t, n, c, d))
        ctrl = C.BlindController(owned, plan, every=2)
        xs = [list(rng.integers(0, 3, N) * (rng.random(N) < 0.3)) for _ in range(40)]
        out, _ = C.run(W, R_OFFICIAL, 40, inputs=lambda t: xs[t], R=Rr, wells=wells, controllers=[ctrl])
        Wr = W.tolist()
        state = {"stored": [0] * N, "flight": {}, "returned": [0] * N, "reservoir": 10**12}
        for t in range(40):
            ch = ctrl.act(t)
            if ch:
                Wr[ch[0]][ch[1]] += ch[2]
            o = reference.step(Wr, R_OFFICIAL, state, xs[t], Rr.tolist(), wells.tolist())
            assert o == out[t].tolist(), (trial, t)


def test_controllers_are_checked():
    with pytest.raises(ValueError):
        C.BlindController([0], [(1, 1, 0, 1)])  # changes a node it doesn't own
    with pytest.raises(ValueError):
        C.BlindController([0], [(1, 0, 0, 2)])  # a change is +1 or -1
    with pytest.raises(ValueError):
        C.BlindController([0], [(1, 0, 0, 1), (2, 0, 0, 1)], every=3)  # too close together
    with pytest.raises(ValueError):  # node 0 has two owners
        C.run([[0, 1], [0, 1]], R_OFFICIAL, 3, controllers=[C.BlindController([0], []), C.BlindController([0, 1], [])])
    with pytest.raises(ValueError):  # a weight below 0
        C.run([[0, 1]], R_OFFICIAL, 3, controllers=[C.BlindController([0], [(0, 0, 0, -1)])])
