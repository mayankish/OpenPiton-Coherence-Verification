# Execution Guide: OpenPiton Coherence Verification (WSL2)

Step-by-step instructions to run this repo on your own Windows laptop
under WSL2 and get fresh, real output for your own documentation. No
hardware is involved — everything here is RTL elaboration, formal
verification, and a protocol-level Python coherence model.

Expect 20-30 minutes end to end. One step (the `rf_l15_mesi.v` formal
check) did not complete in this project's own build sandbox due to a hard
per-command time ceiling that a real WSL2 shell does not have — see
Section 5, it's worth actually trying on your machine.

---

## 1. One-time environment setup

```bash
sudo apt update
sudo apt install -y iverilog yosys python3 python3-pip git \
  build-essential clang cmake tcl-dev tk-dev libreadline-dev bison flex
pip3 install --user numpy

git clone https://github.com/YosysHQ/sby.git /tmp/sby
cd /tmp/sby && sudo make install PREFIX=/usr/local

sudo apt install -y z3
```

Verify:

```bash
iverilog -V | head -1
yosys -V
sby --version
z3 --version
```

If `sby`'s build gives you trouble, `pip3 install --user yowasp-yosys`
gives you `yowasp-sby`/`yowasp-yosys` as a no-compile fallback — that's
what this repo's own results were produced with, in a sandboxed
environment with no `apt`/root access. On a real WSL2 shell with `sudo`,
the native build above should work fine and is worth having (it's
noticeably faster than the WASM-hosted fallback for anything nontrivial).

**Optional but worth trying — Verilator:** this project's original spec
called for Verilator as the primary simulator. It was not usable in this
project's own build sandbox (the pre-staged binary was broken —
misinstalled, missing its compiled backend — and there was no `apt`/root
access to fix it; see `KNOWN_ISSUES.md` #1). On your own WSL2 machine with
real `sudo`, this limitation doesn't apply:

```bash
sudo apt install -y verilator
verilator --version
```

Nothing in this repo's own scripts requires Verilator — all committed
results use `iverilog`. But if you want to push further than this repo
did (e.g. attempting OpenPiton's own multi-tile regression, which this
project scoped out as too heavy for its sandbox — see `KNOWN_ISSUES.md`
#2), a working Verilator is the natural next step, and you're in a better
position to attempt it than this repo's own build environment was.

## 2. Get the repo into WSL

```bash
# Adjust the source path below to wherever this repo actually lives on
# your Windows filesystem:
cp -r "/mnt/e/path/to/OpenPiton Coherence" ~/openpiton_coherence
cd ~/openpiton_coherence
```

Work from `~/openpiton_coherence`, not the `/mnt/e/...` path — `sby`
writes and re-reads a SQLite status database per run, which does not
tolerate the Windows-filesystem mount well (this repo's own build hit a
`sqlite3.OperationalError: disk I/O error` the one time a formal run was
attempted directly against a mounted, non-native path — see the
`.gitignore` comment and just avoid it by working from your Linux home
directory).

## 3. Confirm the real RTL still elaborates cleanly

The real, generated OpenPiton L2 and L1.5 coherence RTL is already
vendored under `platform/generated/`. Confirm it elaborates with zero
errors (this is the platform bring-up result — see `KNOWN_ISSUES.md` #2
for the real stale-file bug that had to be found and fixed to get here):

```bash
cd platform/generated
iverilog -g2012 -tnull -I include l2/*.v common/*.v -s l2
echo "L2 exit: $?"
iverilog -g2012 -tnull -I include l15/*.v common/*.v -s l15
echo "L15 exit: $?"
cd ../..
```

Both should print `exit: 0` with no errors on stderr.

## 4. Litmus tests (protocol-level model)

**Read `litmus_tests/README.md` first if you haven't** — these run
against a Python model of the real coherence protocol
(`scoreboard/coherence_monitor.py`), not against the RTL directly. See
`KNOWN_ISSUES.md` #4 for exactly why (it's the single biggest scope
decision in this project).

```bash
bash scripts/run_litmus.sh
```

Expect:

```
=== mp_message_passing.py ===
...
PASS: forbidden outcome (r1==1,r2==0) not observed
=== sb_store_buffering.py ===
...
PASS (under SC): not both stale
=== ww_write_write_race.py ===
...
PASS: final value always exactly one writer's value (no tearing), no dual-Modified ownership
All litmus tests PASSED
```

Compare against `docs/results/litmus_tests_log.txt`.

## 5. Formal verification

```bash
export YOSYS=yowasp-yosys        # or just `yosys` if you installed the native build
export SMTBMC=yowasp-yosys-smtbmc  # or `yosys-smtbmc`
bash scripts/run_formal.sh
```

(If you installed native `yosys`/`sby` in Section 1, edit
`scripts/run_formal.sh`'s `YOSYS`/`SMTBMC` defaults or just export them as
shown — the script already respects these env vars.)

Expect `l2_amo_alu.sby` to pass all 4 properties in about a second:

```
SBY ... l2_amo_alu ... summary: engine_0 (smtbmc z3) returned pass
SBY ... l2_amo_alu ... DONE (PASS, rc=0)
```

`scripts/run_formal.sh` deliberately does **not** auto-run `l15_mesi.sby`
— in this project's own build sandbox it hung indefinitely (128-entry
array, expensive for the solver's array-theory reasoning) past a hard
45-second per-command ceiling that sandbox imposed. **Your WSL2 shell has
no such ceiling.** It's genuinely worth trying yourself:

```bash
cd formal
time sby -f l15_mesi.sby      # or: yowasp-sby -f l15_mesi.sby
cd ..
```

Let it run for several minutes before giving up — this repo's own attempt
was cut off by tooling, not by a demonstrated non-termination. If it
completes (either PASS or a real counterexample), that's a genuinely new
result beyond what this repo currently reports — please update
`docs/results/formal_l15_mesi_TIMEOUT_log.txt` and
`KNOWN_ISSUES.md` #5 accordingly if you get a definitive answer. If it's
still running after a long while (say, 30+ minutes), the array-cost
theory in `KNOWN_ISSUES.md` is probably right, and `Ctrl+C` is a
reasonable place to stop.

## 6. Mutation testing

```bash
bash scripts/run_mutation_suite.sh
```

Re-runs the `l2_amo_alu.v` formal harness against 2 deliberately-injected
bugs (`mutation/l2_amo_alu_mutant1_and_or_opcode_swap.v`,
`mutation/l2_amo_alu_mutant2_nop_corrupts_data.v` — also available as
plain unified diffs in that same directory). Expect both to be
**CAUGHT** (a real BMC counterexample, i.e. `sby` exits non-zero):

```
Mutant 1 (AND/OR opcode swap): CAUGHT (sby found a counterexample, exit 2) -- expected
Mutant 2 (NOP corrupts data): CAUGHT (sby found a counterexample, exit 2) -- expected
Both mutations caught (2/2)
```

Compare against `mutation/mutation_results.md`.

## 7. Coverage

```bash
python3 coverage/gen_coverage.py | tee docs/results/coverage_log.txt
```

No dependencies beyond the standard library. Expect:

```
Total distinct (before, op, after) transitions exercised: 11
...
(state,op) pairs exercised: 10 / 12
Missing (state,op) pairs: [('E', 'LOAD'), ('E', 'AMO')]
```

Compare against `coverage/coverage_report.md`. If you're looking for a way
to extend this project, closing those 2 missing pairs (an `Exclusive`-held
line re-loaded by the same core, and an AMO as the very first access to a
fresh address) is a well-scoped, concrete next step — see the report's own
"What this does and doesn't demonstrate" section.

## 8. Optional: regenerate the vendored RTL yourself

Already vendored under `platform/generated/`; regenerate it yourself only
if you want to verify the provenance claim or extend the process:

```bash
bash platform/build_platform.sh
```

Clones OpenPiton at the pinned commit
(`1c6bfd2d2ea53ddd7b6f933fa2d439d1a540e207`) and runs its real `pyhp.py`
template preprocessor against it. Needs network access. Prints the output
directory and a suggested `iverilog` command to confirm it elaborates —
diff the result against `platform/generated/l2/l2.v` etc.

## What to save for your documentation

- `docs/results/litmus_tests_log.txt`, `formal_amo_alu_log.txt`,
  `mutation1_*_log.txt`, `mutation2_*_log.txt`, `coverage_log.txt` — your
  fresh runs should reproduce these.
- If you attempt the `l15_mesi.sby` run yourself (Section 5) with no
  artificial timeout: whatever real result you get (PASS, a real
  counterexample, or a documented "still running after N minutes") is
  new, genuine information this repo doesn't currently have.
- If you install Verilator and attempt anything beyond this repo's own
  scope (Section 1's note): document what you tried and what happened,
  the same honest way the rest of this project's `KNOWN_ISSUES.md` does.

## Troubleshooting

- **`sby: command not found`**: you installed `yosys` via apt but not
  SymbiYosys, which is a separate project — see Section 1. Or use
  `yowasp-sby`.
- **`sby` run fails with "Unimplemented compiler directive or undefined
  macro"**: a header wasn't included — check the `[files]` section of the
  relevant `.sby` for the full list this repo already had to work out by
  trial and error (`l2.tmp.h` alone does not transitively include
  `define.tmp.h`, for example, unlike `l15.tmp.h`).
- **`sqlite3.OperationalError: disk I/O error` from `sby`**: you're
  running from a Windows-filesystem mount (`/mnt/e/...` etc.) — copy the
  repo into your WSL2 Linux home directory first (Section 2).
- **Elaboration error about `l2_mshr_wrap` port mismatch** (only relevant
  if you re-run `platform/build_platform.sh` yourself): a stale plain
  `.v` file and a current `.v.pyv` template exist for the same module
  upstream; the script already handles the correct ordering (plain files
  first, then `.pyv` preprocessing last) — see the comment in
  `platform/build_platform.sh` if you're modifying the generation order.
- **`l15_mesi.sby` seems to hang forever**: see Section 5 — this is a
  known-expensive check; give it real wall-clock time before assuming
  it's actually stuck.
