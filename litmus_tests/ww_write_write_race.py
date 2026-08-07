#!/usr/bin/env python3
"""
ww_write_write_race.py -- Write-Write race litmus test, run against the
protocol-level coherence_monitor.py model.

Two cores race to store DIFFERENT values to the SAME address with no
synchronization between them:

    Core 0: store ADDR, 0xAA
    Core 1: store ADDR, 0xBB

There is no defined "correct" final value (that's the nature of a race --
this is testing the coherence protocol's SAFETY property, not a
correctness-of-outcome property). The FORBIDDEN outcome is a torn/blended
value (e.g. 0xAB, or any bit-pattern that isn't exactly one of the two
written values), which would indicate the directory allowed both stores'
writes to interleave at a finer granularity than a whole coherence
transaction -- a real coherence bug. It also re-checks (via
CoherenceDirectory's internal _check_invariants, invoked on every
load/store) that the directory never granted both cores Modified
ownership of the line simultaneously.
"""
import sys
sys.path.insert(0, "..")
from scoreboard.coherence_monitor import CoherenceDirectory, CoherenceViolation

ADDR = 0x500
CORE0, CORE1 = 0, 1
VAL0, VAL1 = 0xAA, 0xBB


def run_once(order):
    d = CoherenceDirectory(num_cores=2)
    if order == 0:
        d.store(CORE0, ADDR, VAL0)
        d.store(CORE1, ADDR, VAL1)
    else:
        d.store(CORE1, ADDR, VAL1)
        d.store(CORE0, ADDR, VAL0)
    final = d.load(CORE0 if order == 0 else CORE1, ADDR)
    return final, d.log


def main():
    print("=== Write-Write race litmus test ===")
    ok = True
    for order in (0, 1):
        final, log = run_once(order)
        for entry in log:
            print("  ", entry)
        print(f"order={order}: final value = {hex(final)}")
        if final not in (VAL0, VAL1):
            print(f"FAIL: torn/blended value {hex(final)} observed -- neither writer's value")
            ok = False
    if ok:
        print("PASS: final value always exactly one writer's value (no tearing), no dual-Modified ownership")
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    try:
        main()
    except CoherenceViolation as e:
        print(f"FAIL: coherence invariant violated: {e}")
        sys.exit(1)
