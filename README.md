# OpenPiton Coherence Verification: Real RTL Bring-Up + Formal + Protocol-Level Litmus Testing

A verification environment built around real, generated coherence RTL from
**[OpenPiton](https://github.com/PrincetonUniversity/openpiton)** (Princeton
University's silicon-adjacent, scalable cache-coherent many-core RISC-V
research platform), combining real-RTL formal verification with a
protocol-level Python model for dynamic coherence testing.

## Why this design, and why this scope

OpenPiton's real, directory-based MESI coherence protocol is the point:
verifying it means the correctness ground truth exists independently of
whoever wrote the testbench. Getting OpenPiton's own full multi-tile
Verilator regression running turned out to require a working Verilator
build (unavailable in this project's build sandbox — see
`KNOWN_ISSUES.md`) and correctly driving its real multi-flit NOC1/NOC2/NOC3
packet protocol, which was assessed as too large to reverse-engineer
*correctly* in the time available. Rather than fake that protocol driver
and risk silently-wrong PASS/FAIL results, this project split into two
tracks that are each fully real on their own terms: (1) real RTL bring-up
and formal verification against OpenPiton's actual, generated L2/L1.5
coherence controllers, and (2) a protocol-level Python coherence model —
using OpenPiton's own real state names and directory design — for litmus
testing, a live scoreboard, and coverage. See `KNOWN_ISSUES.md` for the
full reasoning; this is the single biggest scope decision in this project
and it's documented there in detail, not buried.

## Architecture

```
 REAL RTL TRACK (platform/generated/, from OpenPiton @ 1c6bfd2d2)     PROTOCOL-LEVEL TRACK
 ------------------------------------------------------------------   (litmus_tests/, scoreboard/, coverage/)
                                                                        Python model of the SAME
   l2/l2.v  (per-tile L2 cache/directory coherence controller)         protocol: I/S/E/M states +
     |-- l2_dir.v, l2_state.v (real OWNER/SDID sharer-tracking)         directory/sharer-tracking,
     |-- l2_mshr.v, l2_smc.v                                            taken from l2.tmp.h's real
     |-- l2_amo_alu.v  <----------------------+                        L2_MESI_* defines and
     |-- l2_pipe1*.v, l2_pipe2*.v, l2_tag.v    |                        l2_state.v's real field
     `-- l2_data.v, sram_l2_*.v                |                        names (see ATTRIBUTION.md)
                                                |
   l15/rf_l15_mesi.v (per-line MESI state       |    formal/               scoreboard/
     array, 128 entries) + l15.v pipeline        |    l2_amo_alu_          coherence_monitor.py
     and NOC encoder/decoder submodules          +--- properties.sv  ---> (CoherenceDirectory:
                                                       (4 properties,       load/store/amo +
   common/  (flat_id_to_xy, bram wrappers)             PASS in ~1s)        live invariant check)
   include/ (l2.tmp.h, l15.tmp.h, define.tmp.h)                                    |
                                                  l15_mesi_properties.sv    litmus_tests/
   Both l2.v and rf_l15_mesi.v elaborate          (rf_l15_mesi.v --         mp_message_passing.py
   with ZERO errors under iverilog -g2012.        TIMED OUT, see           sb_store_buffering.py
                                                   KNOWN_ISSUES.md #5)      ww_write_write_race.py
                                                                            (all 3 PASS)
   mutation/ re-runs formal/ against 2                                            |
   injected bugs in l2_amo_alu.v -- both                                   coverage/
   CAUGHT (real BMC counterexamples)                                       gen_coverage.py
                                                                            (10/12 state x op
                                                                            pairs, 0 violations)
```

## Repo layout

See `ATTRIBUTION.md` for exactly which files are real generated OpenPiton
RTL vs. original work.

```
platform/            build_platform.sh (documents the pyhp.py-based
                      generation from real upstream source) +
                      generated/ (the real, vendored, generated RTL —
                      l2/, l15/, common/, include/)
litmus_tests/         3 litmus tests + README.md (protocol-level, see
                      KNOWN_ISSUES.md #4 for why)
scoreboard/           coherence_monitor.py — the protocol-level MESI
                      directory model + live invariant scoreboard
formal/               formal properties + .sby files for rf_l15_mesi.v
                      (timed out) and l2_amo_alu.v (PASS)
mutation/             2 injected bugs (as full files + .patch diffs) +
                      mutation_results.md (2/2 caught)
coverage/             gen_coverage.py + coverage_report.md (real numbers)
scripts/              run_litmus.sh, run_formal.sh, run_mutation_suite.sh
docs/results/         real captured logs for every claim in this repo
```

## How to run

```bash
pip install numpy
# yosys + SymbiYosys + a z3-backed smtbmc for the formal layer:
pip install yowasp-yosys sby   # or your distro's yosys/symbiyosys packages
# iverilog for RTL elaboration checks (this project's Verilator
# substitute — see KNOWN_ISSUES.md #1):
sudo apt install iverilog

./scripts/run_litmus.sh            # 3 litmus tests against the Python model
./scripts/run_formal.sh            # l2_amo_alu.sby (PASS); notes on l15_mesi.sby
./scripts/run_mutation_suite.sh    # re-runs formal/ against both mutants
python3 coverage/gen_coverage.py   # regenerate the coverage numbers
```

`platform/build_platform.sh` is separate — run it only if you want to
reproduce `platform/generated/*.v` yourself from a fresh OpenPiton clone
(requires network access; the generated output is already vendored here).

## Results

All real, captured output; see `docs/results/` for the full logs.

**Platform bring-up:** the real, generated `l2.v` (full per-tile L2
coherence directory controller) and `rf_l15_mesi.v` (per-line MESI state
array) both elaborate with **zero errors** under `iverilog -g2012`, after
finding and fixing a real stale-file-vs-generated-file collision in the
build ordering (`l2_mshr_wrap.v` — see `KNOWN_ISSUES.md` #3).

**Litmus tests** (`docs/results/litmus_tests_log.txt`): **3/3 PASS** —
message passing, store buffering (checked against Sequential Consistency),
and write-write race, all run against the protocol-level coherence model.

**Formal verification:** `l2_amo_alu.v` (real RTL) — **4/4 properties
PASS** in ~1 second (`docs/results/formal_amo_alu_log.txt`).
`rf_l15_mesi.v` (real RTL, 128-entry array) — **timed out**, inconclusive,
reported plainly rather than glossed over
(`docs/results/formal_l15_mesi_TIMEOUT_log.txt`).

**Mutation testing** (`mutation/mutation_results.md`): **2/2 injected
bugs caught** by the `l2_amo_alu.v` formal harness, with real BMC
counterexamples for both.

**Coverage** (`coverage/coverage_report.md`): **10/12** `(MESI state,
operation)` pairs exercised across the litmus tests plus a 500-operation
randomized stress run; **0 coherence invariant violations**; the 2 missing
pairs are named, not hidden.

## Known issues

Every scope decision — Verilator's unavailability, the protocol-level
litmus/scoreboard pivot, the formal timeout, and more — is documented
plainly in [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md).

## Upstream

- OpenPiton: https://github.com/PrincetonUniversity/openpiton (BSD-3-Clause-style, per-file headers)

See [`ATTRIBUTION.md`](ATTRIBUTION.md) and [`LICENSE`](LICENSE).
