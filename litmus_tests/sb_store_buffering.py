#!/usr/bin/env python3
"""
sb_store_buffering.py -- Store Buffering litmus test, run against the
protocol-level coherence_monitor.py model.

Classic SB litmus test (2 cores, 2 addresses: X, Y):

    Core 0                  Core 1
    store X, 1              store Y, 1
    load r1, Y              load r2, X

Under Sequential Consistency, the forbidden outcome is r1==0 AND r2==0
(both cores would have to see the OTHER core's store as not-yet-happened,
which is impossible under any single global total order of these 4
operations -- one of the two stores must come first in that order, and
whichever one does, the OTHER core's subsequent load of it must see it).

NOTE ON MEMORY MODEL: real multicore RISC-V/OpenPiton systems commonly
implement TSO-like ordering with store buffers, under which r1==0 AND
r2==0 IS in fact an architecturally legal outcome (that's the whole point
of the SB test -- it's the classic example distinguishing SC from TSO).
This model implements a single global per-request order at the directory
(no per-core store buffer/forwarding delay is modeled), which corresponds
to Sequential Consistency, not TSO. This is a real, documented
simplification -- see ../KNOWN_ISSUES.md. The test below asserts the SC
outcome; it is explicitly NOT a claim about what OpenPiton's real
integrated Ariane/CVA6 core does under its actual memory model.
"""
import sys
sys.path.insert(0, "..")
from scoreboard.coherence_monitor import CoherenceDirectory, CoherenceViolation

X, Y = 0x300, 0x400
CORE0, CORE1 = 0, 1


def run_once():
    d = CoherenceDirectory(num_cores=2)

    d.store(CORE0, X, 1)
    r1 = d.load(CORE0, Y)

    d.store(CORE1, Y, 1)
    r2 = d.load(CORE1, X)

    return r1, r2, d.log


def main():
    r1, r2, log = run_once()
    print("=== Store Buffering litmus test (checked against SC, see header) ===")
    for entry in log:
        print("  ", entry)
    print(f"r1 (Y) = {r1}, r2 (X) = {r2}")

    forbidden_under_sc = (r1 == 0 and r2 == 0)
    if forbidden_under_sc:
        print("FAIL (under SC): both loads read stale (0) -- would be forbidden under SC")
        sys.exit(1)
    else:
        print("PASS (under SC): not both stale")
        sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except CoherenceViolation as e:
        print(f"FAIL: coherence invariant violated: {e}")
        sys.exit(1)
