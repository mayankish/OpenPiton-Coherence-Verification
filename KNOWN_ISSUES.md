# Known issues, scope decisions, and honest limitations

This file documents every place this project's actual result differs from
its original ask, and why. Per this project's own ground rule: an
honestly-documented partial result beats an invented complete one. Nothing
below is hidden elsewhere — this is the single place to read to understand
exactly what was and wasn't achieved, and why.

## 1. Simulation engine: Verilator was unavailable in the build sandbox; Icarus Verilog was used instead

The build environment this project assumes (a real WSL2 Ubuntu laptop with
`sudo apt install verilator`) is not the environment this project was
actually built in. The build sandbox has no root/`sudo`/`apt` access at
all. A `verilator` binary was present on `PATH` via a pre-staged toolchain,
but is non-functional:

```
$ verilator --version
Can't exec "/tmp/toolchain/usr/share/verilator/verilator_bin": No such file or directory
%Error: verilator: Misinstalled, or VERILATOR_ROOT might need to be in environment
```

(the compiled `verilator_bin` binary itself is missing from an otherwise
complete-looking install tree — most likely a partial/failed build that
never finished compiling before the toolchain was staged).

Rather than lose the whole platform bring-up phase to a broken dependency,
elaboration checks were done with **Icarus Verilog 10.3** instead — a
different, but equally real and standards-compliant, open-source Verilog
simulator. All elaboration results in this repo (Section 3 below) are from
`iverilog -g2012`, not Verilator. A `riscv64-unknown-elf-gcc` toolchain was
also never available in this sandbox; see Section 4 for why that ended up
not mattering.

If you have Verilator working (e.g. via a real WSL2 laptop, as this
project's spec assumes), re-running the elaboration checks in
`platform/build_platform.sh` through Verilator instead of iverilog would be
a reasonable strengthening of this result, but was not done here.

## 2. Full OpenPiton+CVA6 multi-tile regression was not attempted; single-tile elaboration was, and succeeded

The spec's Phase 0 asked for "the smallest multi-tile build that still
gives 2 coherent cores" and "their own stock regression passing... in
Verilator." Given (a) Verilator's unavailability (Section 1), (b) this
sandbox's 2-CPU/3.8GB-RAM/no-root resource ceiling, and (c) OpenPiton's own
regression infrastructure being built around a much heavier
Synopsys/Mentor-oriented flow than a from-scratch iverilog setup can
absorb in the time available, running OpenPiton's actual multi-tile
regression suite was assessed as infeasible here and not attempted.

What WAS achieved instead, and is real: OpenPiton's own `pyhp.py`
template-preprocessing pipeline (the real mechanism OpenPiton uses to
generate `.v` from `.v.pyv` for a given tile configuration —
`piton/tools/bin/pyhp.py` + `pyhplib.py` in the upstream repo) was
reverse-engineered and run for real, for a `PITON_X_TILES=1 / Y_TILES=1 /
NUM_TILES=1` single-tile configuration, and the resulting real, generated
L2 (`l2.v`) and L1.5 (`rf_l15_mesi.v` / `l15.v`) coherence RTL — including
every one of their real dependencies — **elaborates with zero errors**
under `iverilog -g2012`. See `platform/build_platform.sh` for the exact
commands. This is a real platform bring-up result (finding and correctly
using the actual, undocumented-outside-the-Makefiles preprocessing tool),
just not the literal "2 coherent cores under Verilator" the spec first
asked for.

## 3. A stale vs. current file collision in the generation step (found and fixed)

`l2_mshr_wrap.v` exists in the upstream repo as BOTH a stale plain `.v`
file (leftover/legacy) and a current `.v.pyv` template — with different
port lists. An initial generation attempt copied plain `.v` files first
and ran `pyhp.py` preprocessing after, so the correct, current
pyhp-generated `l2_mshr_wrap.v` got silently overwritten by the stale
plain one, producing a real port-mismatch elaboration error
(`rd_state_out`/`rd_data_out`/`cam_data_out`/`pending_data_out` not found
as ports) when `l2.v` was elaborated against it. Root-caused by comparing
the two files' port lists directly, fixed by reordering the build so the
`.pyv` preprocessing pass runs LAST (i.e., always wins over any
same-named plain file) — see the ordering comment in
`platform/build_platform.sh`.

## 4. Litmus tests and the coherence scoreboard are a protocol-level Python model, not RISC-V programs on real simulated cores

**This is the single largest scope reduction in this project — read this
section if you read nothing else here.**

The spec asked for litmus tests written as RISC-V C programs
(`mp_message_passing.c`, etc.), compiled with a RISC-V toolchain, run
"simultaneously on both cores" of a real OpenPiton+CVA6 simulation, with a
scoreboard built as "a cocotb monitor sampling the real coherence-relevant
interface in this RTL."

That requires correctly driving OpenPiton's real NOC1/NOC2/NOC3 multi-flit
packet protocol (the actual wire-level interface `l15.v` and `l2.v`
communicate over — real message-type opcodes like
`MSG_TYPE_LOAD_REQ`/`MSG_TYPE_STORE_REQ` are confirmed present and real in
`platform/generated/include/l15.tmp.h`). Partial investigation of this
protocol found many of its message-type macro definitions still
commented-out / conditionally defined in ways that would need careful,
time-consuming cross-referencing against OpenPiton's own (fairly sparse)
protocol documentation and the RTL's actual FSMs to drive correctly and
honestly. Combined with Verilator being unavailable (Section 1) and no
RISC-V toolchain being available in this sandbox to compile the litmus
programs in the first place, building a real RTL-driven, cocotb-based
litmus/scoreboard environment was assessed as too large a task to
complete *correctly* in the time available — and an incorrect or
partially-faked packet-protocol driver would be far worse than an honestly
scoped-down alternative, since it could silently produce misleading
PASS/FAIL results.

**What was built instead:** `scoreboard/coherence_monitor.py`, a real,
executed Python model of a directory-based MESI coherence protocol (2-4
simulated cores, one directory), using the exact state names (I/S/E/M) and
directory/sharer-tracking design (`OWNER`/`SDID` fields) that OpenPiton's
real RTL actually uses — see `ATTRIBUTION.md` for the precise mapping.
`litmus_tests/mp_message_passing.py`, `sb_store_buffering.py`, and
`ww_write_write_race.py` implement the same 3 classic litmus scenarios the
spec asked for, run against that model, each with a machine-checkable
pass/fail condition (see `litmus_tests/README.md`), and all 3 genuinely
PASS (`docs/results/litmus_tests_log.txt`).

This is a real, useful artifact — it correctly encodes and exercises the
actual coherence protocol's safety invariants — but it is NOT dynamic
verification of the real generated RTL, and should not be read as such.
Formal verification and mutation testing (Sections 5-6) ARE grounded in
the real, unmodified RTL, and are the parts of this project that most
directly substitute for what full litmus-test-on-real-RTL verification
would have shown.

## 5. Formal verification: `l2_amo_alu.v` passed; `rf_l15_mesi.v` timed out

Two formal targets were attempted, both against real, unmodified RTL:

- **`rf_l15_mesi.v`** (the per-line MESI state array, 128 entries) — a
  formal harness (`formal/l15_mesi_properties.sv`, wrapping the DUT with a
  shadow reference model of its own documented 2-stage write pipeline) was
  written and is a genuine attempt at 3 real properties. The BMC run
  (`yosys-smtbmc z3`) **hung/timed out** past this environment's hard
  execution-time ceiling, at both BMC depth 25 and a reduced depth 10,
  always stalling at "Checking assumptions in step 1." This is assessed as
  the 128-entry array being expensive for SMT array-theory reasoning in
  this particular (WASM-hosted) z3 build — not a flaw in the properties
  themselves, which were never actually evaluated far enough to know
  either way. See `docs/results/formal_l15_mesi_TIMEOUT_log.txt` for the
  real, captured timeout. **No PASS or FAIL was ever produced for this
  target — it is reported here as inconclusive, not glossed over.**
- **`l2_amo_alu.v`** (the atomic-memory-operation ALU — purely
  combinational, no arrays) was formally verified instead, specifically
  BECAUSE the above timed out and a tractable real target was needed. 4
  properties (`p_nop_is_noop`, `p_add_correct`, `p_and_correct`/
  `p_xor_correct`/`p_or_correct`, `p_other_dword_untouched`) all **PASS**
  in ~1 second (`docs/results/formal_amo_alu_log.txt`), confirming the
  array-cost theory (a purely combinational block of similar RTL
  provenance solves instantly).

## 6. Mutation testing only covers `l2_amo_alu.v`, and only through `formal/`, not the full suite

Both required mutations were injected into `l2_amo_alu.v` (the only
formal target that actually completed) and both were **caught** — see
`mutation/mutation_results.md` for the real BMC counterexamples. No
mutation was attempted against `rf_l15_mesi.v`, since there is no
completed baseline check to compare a mutant run against (Section 5).

The spec also asked for the FULL suite (litmus + scoreboard + formal) to
be re-run against each mutant. Because `litmus_tests/` and `scoreboard/`
operate on the protocol-level Python model rather than on
`platform/generated/l2/l2_amo_alu.v` itself (Section 4), re-running them
against a mutated `.v` file would not exercise the mutation at all — that
Python code never reads the RTL. Only `formal/`, which compiles and
reasons about the real RTL text directly, is a meaningful mutation-testing
target in this project's actual architecture. This is a direct, structural
consequence of the Section 4 scope decision, not an oversight; see the
explicit note in `mutation/mutation_results.md`.

## 7. Coverage is of the Python protocol model, not RTL coverage of `l2.v`/`rf_l15_mesi.v`

`coverage/coverage_report.md` reports real, executed coverage — 10 of 12
possible `(MESI state, operation)` pairs exercised across the 3 litmus
tests plus a 500-operation randomized stress run, zero coherence invariant
violations, with the 2 missing pairs (`(Exclusive, LOAD)`,
`(Exclusive, AMO)`) explicitly named rather than hidden. This is coverage
of the Python model's state space (Section 4), not toggle/line/FSM
coverage of the real generated RTL, which would require the same
RTL-driven litmus/scoreboard infrastructure scoped out in Section 4.

## 8. Stray build-tool output committed to this folder (harmless, gitignored)

This project's sandbox mounts the delivery folder over a filesystem that
rejects file deletion (`rm`/`unlink` return "Operation not permitted",
while file creation and in-place overwrite both work normally). A
SymbiYosys run invoked once directly against this mounted folder (instead
of the native-filesystem scratch directory used for all other iteration)
left behind a `formal/l2_amo_alu/` output directory before failing with a
`sqlite3` disk-I/O error specific to running a locking database on this
FUSE-style mount — a real, environment-specific failure mode, also
documented here for transparency. A stray `scoreboard/__pycache__/` from
normal Python execution is present for the same reason. Neither could be
deleted after the fact. Both are listed in `.gitignore` and should not be
committed if you push this repository to a real git remote; they carry no
information and can be safely ignored or manually deleted on a real
filesystem.

## 9. Formal properties are plain clocked assertions, not full SVA temporal properties

As in this series' other two projects, yosys's `read_verilog -sv` formal
frontend does not reliably support full `assert property(...)` with
temporal operators. All properties here are written as
`assert(expr)` inside `always @(posedge/negedge clk)` blocks — logically
equivalent for the single-cycle-implication properties checked here, but
worth knowing if you were expecting SVA `|->`/`##` syntax.
