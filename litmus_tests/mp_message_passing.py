#!/usr/bin/env python3
"""
mp_message_passing.py -- Message Passing litmus test, run against the
protocol-level coherence_monitor.py model (see that file's header for why
this is protocol-level rather than RTL-driven).

Classic MP litmus test (2 cores, 2 addresses: DATA, FLAG):

    Core 0                  Core 1
    store DATA, 1           load r1, FLAG
    store FLAG, 1           load r2, DATA   (only after observing r1==1)

FORBIDDEN outcome: r1==1 (core1 saw the flag) but r2==0 (core1 did not see
the data write that happened-before the flag write on core0). A coherent
memory system serializes accesses to the SAME location, so this test also
depends on program order being preserved within each core -- which the
real per-core issue logic (outside this model's scope) is responsible for;
this model checks the DIRECTORY's obligation: once core1's GetS for FLAG
is ordered after core0's GetM for FLAG (which is itself ordered after
core0's GetM for DATA, by core0's own program order), core1's subsequent
GetS for DATA must return core0's write, because the directory serializes
per-line requests in a single global order and core0's DATA store strictly
precedes its FLAG store in that order.
"""
import sys
sys.path.insert(0, "..")
from scoreboard.coherence_monitor import CoherenceDirectory, CoherenceViolation

DATA, FLAG = 0x100, 0x200
CORE0, CORE1 = 0, 1


def run_once():
    d = CoherenceDirectory(num_cores=2)

    # Core 0 program order: store DATA=1, then store FLAG=1
    d.store(CORE0, DATA, 1)
    d.store(CORE0, FLAG, 1)

    # Core 1 program order: load FLAG, then (having observed it set) load DATA
    r1 = d.load(CORE1, FLAG)
    r2 = d.load(CORE1, DATA)

    return r1, r2, d.log


def main():
    r1, r2, log = run_once()
    print("=== Message Passing litmus test ===")
    for entry in log:
        print("  ", entry)
    print(f"r1 (FLAG) = {r1}, r2 (DATA) = {r2}")

    forbidden = (r1 == 1 and r2 == 0)
    if forbidden:
        print("FAIL: forbidden outcome observed (r1==1, r2==0) -- coherence violated")
        sys.exit(1)
    else:
        print("PASS: forbidden outcome (r1==1,r2==0) not observed")
        sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except CoherenceViolation as e:
        print(f"FAIL: coherence invariant violated: {e}")
        sys.exit(1)
