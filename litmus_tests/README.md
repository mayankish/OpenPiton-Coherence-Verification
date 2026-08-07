# Litmus tests

Three classic shared-memory litmus tests, run against the protocol-level
coherence model in [`../scoreboard/coherence_monitor.py`](../scoreboard/coherence_monitor.py).

**Scope note (read this first):** these are not RISC-V assembly programs
run on the real, generated CVA6/Ariane + OpenPiton RTL. Driving real
coherence transactions into the real, elaborated
`../platform/generated/l2/l2.v` requires correctly encoding OpenPiton's
real multi-flit NOC1/NOC2/NOC3 packet protocol, which was scoped out as
too large to reverse-engineer correctly in the time available — see
[`../KNOWN_ISSUES.md`](../KNOWN_ISSUES.md) for the full reasoning. What's
"real" here is the protocol itself (state names, directory/sharer-tracking
approach) taken directly from the real RTL's own defines
(`platform/generated/include/l2.tmp.h`: `L2_MESI_I/S/E/M`) and directory
fields (`l2_state.v`: `L2_STATE_OWNER`, `L2_STATE_SDID`); what's modeled in
Python is the coherence *decision logic*, not the RTL implementing it.
Formal verification and mutation testing, by contrast, run against real,
unmodified RTL — see [`../formal/`](../formal/) and
[`../mutation/`](../mutation/).

## Tests

| File | Scenario | Checks |
|---|---|---|
| `mp_message_passing.py` | Core 0 writes DATA then FLAG; Core 1 spins on FLAG then reads DATA | Forbidden: Core 1 sees FLAG set but DATA stale |
| `sb_store_buffering.py` | Both cores store to their own address, then load the other's | Forbidden under Sequential Consistency: both loads read stale |
| `ww_write_write_race.py` | Both cores store different values to the same address, unsynchronized | Forbidden: a torn/blended value, or the directory granting both cores Modified simultaneously |

Each test also passes through `CoherenceDirectory._check_invariants()` on
every operation, which independently checks the MESI safety invariants
(no two Modified copies, Shared implies no owner, Exclusive/Modified
implies exactly one sharer) regardless of the test's own pass/fail
condition.

## Memory model caveat

`sb_store_buffering.py`'s pass condition is checked against **Sequential
Consistency**, because this model's directory serializes all requests
through one global order with no per-core store buffer. Real TSO-like
systems (which OpenPiton's real CVA6 integration may or may not strictly
be, depending on configuration — not verified here) permit the "forbidden
under SC" outcome for exactly this test; that's the standard textbook
purpose of the SB litmus test. See the docstring in that file.

## Running

```
cd litmus_tests
python3 mp_message_passing.py
python3 sb_store_buffering.py
python3 ww_write_write_race.py
```

Or `../scripts/run_litmus.sh` to run all three and check exit codes.
Real captured output from an actual run: [`../docs/results/litmus_tests_log.txt`](../docs/results/litmus_tests_log.txt)
— all three PASS.
