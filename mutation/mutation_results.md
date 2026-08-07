# Mutation testing results

Both mutations below are injected directly into the real, vendored
`platform/generated/l2/l2_amo_alu.v` (the atomic-memory-operation ALU --
see `../formal/l2_amo_alu_properties.sv` for why this is the formal target
instead of the coherence directory FSMs). Each mutant is re-run through
the **exact same, unmodified formal harness** (`formal/l2_amo_alu.sby`)
that passed cleanly against the real RTL. Real SymbiYosys/z3 output for
both runs is in `../docs/results/mutation{1,2}_*_log.txt`.

| # | Mutation | Real-world bug class it represents | Result |
|---|---|---|---|
| 1 | `l2_amo_alu_mutant1_and_or_opcode_swap.v`: `L2_AMO_ALU_AND` case computes `a \| b` instead of `a & b` | opcode decode/ALU-select swap (e.g. a copy-paste error between adjacent case arms) | **CAUGHT** -- `p_and_correct` fails, real BMC counterexample produced |
| 2 | `l2_amo_alu_mutant2_nop_corrupts_data.v`: `L2_AMO_ALU_NOP` case computes `amo_operand_b` instead of being a true no-op | a "does nothing" opcode silently corrupting memory -- exactly the kind of atomicity bug that would silently break every un-related read sharing that cache line | **CAUGHT** -- `p_nop_is_noop` fails, real BMC counterexample produced |

**2 / 2 mutations caught.** Both counterexamples were produced by the
solver in step 0 (immediate, since the ALU is purely combinational) with
a full VCD/testbench trace saved by SymbiYosys -- see the logs for the
exact failing assertion and location.

No mutation was attempted against `rf_l15_mesi.v` since its own formal
harness did not complete in this sandbox in the first place (see
`../KNOWN_ISSUES.md`) -- there is no meaningful "did the check catch the
bug" result to report when the check itself couldn't finish running even
against the unmodified original.

Both mutations are also captured as standalone unified diffs against the
real RTL: `inject_bug_1_and_or_opcode_swap.patch`,
`inject_bug_2_nop_corrupts_data.patch`.

**Why only `formal/` was re-run against these mutants, not the full
litmus+scoreboard+formal suite:** `litmus_tests/` and `scoreboard/` in this
repo operate on the protocol-level Python coherence model (see
`../litmus_tests/README.md` for why -- the real NOC1/2/3 packet protocol
needed to drive litmus tests into the real RTL was scoped out), not on
`platform/generated/l2/l2_amo_alu.v` itself. Re-running the Python-model
litmus tests against a mutated `.v` file would do nothing, since that
Python code never reads the `.v` file in the first place. Only `formal/`,
which compiles and reasons about the real RTL text directly, is a
meaningful mutation-testing target here -- and it is exactly the harness
used above. This is a direct, honest consequence of the scope decision
already documented in `KNOWN_ISSUES.md`, not an oversight.
