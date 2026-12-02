"""Chains of library parts deeper than one clock period (Kayra, 2026-11-30: pipelined parts).

    python tools/chain_depth.py --out results/pipelined/chains.txt

Each chain (tools/compose.py, chain) is checked on a clock of 12 with the official and held-out
scripts of its target (copy, or NOT for an odd number of NOTs), in both readings: the window reading
(an answer must come out inside its event's clock period) and the pipelined one (an answer comes out
exactly at the fixed delay d, even when d is longer than P). Expected delay: the parts' delays added
up plus one tick per wire.
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(__file__))

import compose as CO  # noqa: E402
from orbgraph import evolve as E  # noqa: E402
from orbgraph import standard as S  # noqa: E402

CHAINS = [
    ["xor", "anb"],
    ["anb"] * 4,
    ["anb"] * 6,
    ["xor"] * 10,
    ["anb", "xor", "relay", "anb", "xor", "anb", "xor"],
    ["anb"] * 12,
    ["not"] + ["relay"] * 10 + ["not"],   # the second NOT's input arrives on the clock (tick 12)
    ["not"] + ["relay"] * 9 + ["not"],    # one tick early
    ["not"] + ["relay"] * 11 + ["not"],   # one tick late
    ["xor", "not"],                       # the NOT's input 2 ticks after the clock
]


def short(kinds):
    out, i = [], 0
    while i < len(kinds):
        j = i
        while j + 1 < len(kinds) and kinds[j + 1] == kinds[i]:
            j += 1
        out.append(kinds[i] + (f" x{j - i + 1}" if j > i else ""))
        i = j + 1
    return " -> ".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--clock", type=int, default=12)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    lib = CO.chain_parts()
    P = a.clock
    lines = [f"Chains of library parts on a clock of {P}, official + held-out scripts; part delays: "
             + ", ".join(f"{k} {v['delay']}" for k, v in lib.items()), ""]
    for kinds in CHAINS:
        c, want = CO.chain(kinds, lib)
        nt = E.hit_not_test(c)
        sc = E._scripts_for(c["target"], True, not_test=nt)[0] + E._scripts_for(c["target"], False, not_test=nt)[0]
        w = S.check_part(c, sc, P=P, window=True)
        p = S.check_part(c, sc, P=P)
        failed = [S.CHECK_NAMES[k] for k in S.CHECKS if not p["checks"][k]]
        lines.append(f"{short(kinds)} ({c['target']}, {c['N']} nodes): expected delay {want}"
                     f"{' (more than one period: ' + str(want // P + 1) + ' events in flight)' if want >= P else ''} | "
                     f"window reading: {'meets' if w['meets'] else 'misses'} | pipelined: "
                     + (f"MEETS, delay {p['delay']}, settle {p['settle_time']} (every part inside)" if p["meets"]
                        else f"misses {', '.join(failed)}, delay {p['delay']}"))
    text = "\n".join(lines)
    print(text)
    if a.out:
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        with open(a.out, "w") as fh:
            fh.write(text + "\n")


if __name__ == "__main__":
    main()
