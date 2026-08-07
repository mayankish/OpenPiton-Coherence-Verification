#!/usr/bin/env python3
"""
gen_coverage.py -- drives coherence_monitor.CoherenceDirectory through the
3 litmus tests plus a randomized stress phase, recording which (state,
event)->state' transitions were exercised. Real, executed coverage
collection -- not hand-written percentages. See ../coverage/coverage_report.md
for the generated output this script produces.
"""
import random
import sys
sys.path.insert(0, "..")
from scoreboard.coherence_monitor import CoherenceDirectory, MESI, CoherenceViolation

TRANSITIONS = set()   # (before_state_name, op, after_state_name)
VIOLATIONS = []


class TrackedDirectory(CoherenceDirectory):
    def load(self, core, addr):
        before = self._line(addr).mesi.name
        val = super().load(core, addr)
        after = self._line(addr).mesi.name
        TRANSITIONS.add((before, "LOAD", after))
        return val

    def store(self, core, addr, value):
        before = self._line(addr).mesi.name
        super().store(core, addr, value)
        after = self._line(addr).mesi.name
        TRANSITIONS.add((before, "STORE", after))

    def amo(self, core, addr, op):
        before = self._line(addr).mesi.name
        result = super().amo(core, addr, op)
        after = self._line(addr).mesi.name
        TRANSITIONS.add((before, "AMO", after))
        return result


def run_litmus_tests():
    d = TrackedDirectory(num_cores=2)
    # MP
    d.store(0, 0x100, 1); d.store(0, 0x200, 1)
    d.load(1, 0x200); d.load(1, 0x100)
    # SB
    d.store(0, 0x300, 1); d.load(0, 0x400)
    d.store(1, 0x400, 1); d.load(1, 0x300)
    # WW
    d.store(0, 0x500, 0xAA); d.store(1, 0x500, 0xBB); d.load(0, 0x500)
    d.store(1, 0x500, 0xBB); d.store(0, 0x500, 0xAA); d.load(1, 0x500)
    # AMO (exercise the l2_amo_alu.v-modeled path)
    d.amo(0, 0x600, lambda v: v + 1)
    d.amo(1, 0x600, lambda v: v ^ 0xFF)


def run_random_stress(num_ops=500, num_cores=4, num_addrs=6, seed=20260803):
    rng = random.Random(seed)
    d = TrackedDirectory(num_cores=num_cores)
    for _ in range(num_ops):
        core = rng.randrange(num_cores)
        addr = 0x1000 + 0x100 * rng.randrange(num_addrs)
        op = rng.choice(["load", "store", "amo"])
        try:
            if op == "load":
                d.load(core, addr)
            elif op == "store":
                d.store(core, addr, rng.randrange(256))
            else:
                d.amo(core, addr, lambda v: (v + 1) & 0xFF)
        except CoherenceViolation as e:
            VIOLATIONS.append(str(e))


def main():
    run_litmus_tests()
    run_random_stress()

    all_states = [s.name for s in MESI]
    print("=== Coverage run ===")
    print(f"Total distinct (before, op, after) transitions exercised: {len(TRANSITIONS)}")
    for t in sorted(TRANSITIONS):
        print("  ", t)
    print(f"Coherence invariant violations during stress: {len(VIOLATIONS)}")
    for v in VIOLATIONS:
        print("  VIOLATION:", v)

    # Coverage denominator: all (state, op) combinations reachable in this
    # model regardless of resulting state (I/S/E/M x LOAD/STORE/AMO = 12)
    ops = ["LOAD", "STORE", "AMO"]
    denom = [(s, o) for s in all_states for o in ops]
    hit_pairs = {(b, o) for (b, o, a) in TRANSITIONS}
    print(f"(state,op) pairs exercised: {len(hit_pairs)} / {len(denom)}")
    missing = [p for p in denom if p not in hit_pairs]
    print("Missing (state,op) pairs:", missing if missing else "none")


if __name__ == "__main__":
    main()
