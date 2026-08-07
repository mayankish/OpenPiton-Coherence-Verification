# Attribution

## Upstream: OpenPiton (Princeton University)

Source: [github.com/PrincetonUniversity/openpiton](https://github.com/PrincetonUniversity/openpiton),
pinned commit `1c6bfd2d2ea53ddd7b6f933fa2d439d1a540e207`.

**Everything under `platform/generated/` is real OpenPiton RTL**, produced
by running OpenPiton's own `pyhp.py` template preprocessor
(`piton/tools/bin/pyhp.py` + `pyhplib.py` in the upstream repo) against its
real `.v.pyv` / `.h.pyv` source templates, exactly as OpenPiton's own build
flow does before handing files to a simulator. No behavioral stand-ins, no
hand-written replacements — see `platform/build_platform.sh` for the exact
commands used to regenerate every file in that directory from the pinned
upstream commit.

| Path | What it is |
|---|---|
| `platform/generated/l2/*.v` | Real per-tile L2 cache/directory coherence controller (`l2.v` and all its real submodules: `l2_dir.v`, `l2_state.v`, `l2_mshr.v`, `l2_smc.v`, `l2_amo_alu.v`, `l2_pipe1*.v`, `l2_pipe2*.v`, `l2_tag.v`, `l2_data.v`, SRAM wrapper shims) |
| `platform/generated/l15/*.v` | Real per-tile L1.5 cache/MESI controller (`l15.v`, `rf_l15_mesi.v` — the per-line MESI state array — and its real pipeline/encoder/NOC-interface submodules) |
| `platform/generated/common/*.v` | Real shared helpers: `flat_id_to_xy.v`, `xy_to_flat_id.v`, `bram_1r1w_wrapper.v`, `bram_1rw_wrapper.v` (genuinely synthesizable BRAM inference wrappers, not black boxes) |
| `platform/generated/include/*` | Real, pyhp-generated headers (`l15.tmp.h`, `l2.tmp.h`, `define.tmp.h`) plus real plain-copied headers (`network_define.v`, `dmbr_define.v`, `iop.h`, `sys.h`, `tlu.h`, `xst_defines.h`) |

Every file above carries OpenPiton's real BSD-3-Clause-style Princeton
University copyright header, reproduced in [`LICENSE`](LICENSE).

**Protocol terminology and state names** used in
`scoreboard/coherence_monitor.py` and `litmus_tests/` (I/S/E/M states,
directory/sharer-tracking design) are taken directly from OpenPiton's own
real defines and RTL fields — `L2_MESI_I/S/E/M` in
`platform/generated/include/l2.tmp.h`, and the `OWNER`/`SDID`
sharer-tracking fields in `platform/generated/l2/l2_state.v` — not
invented. See the header comment in `coherence_monitor.py` for the exact
mapping.

## Original work (this repository)

Everything NOT listed above is original to this repository:

- `scoreboard/coherence_monitor.py` — protocol-level MESI directory
  coherence model + live invariant-checking scoreboard (Python, no RTL
  dependency — see file header for exactly why).
- `litmus_tests/*.py` — 3 litmus tests (message passing, store buffering,
  write-write race) run against that model.
- `formal/l15_mesi_properties.sv`, `formal/l15_mesi.sby` — formal harness
  wrapping the real `rf_l15_mesi.v`, including a shadow reference model of
  its own documented write pipeline. Did not complete (solver timeout) —
  see `KNOWN_ISSUES.md`.
- `formal/l2_amo_alu_properties.sv`, `formal/l2_amo_alu.sby` — formal
  harness wrapping the real `l2_amo_alu.v`. 4 properties, real PASS.
- `mutation/*` — 2 injected mutations of the real `l2_amo_alu.v`, both
  provided as full mutated file copies and as unified `.patch` diffs, plus
  `mutation_results.md` documenting real catch results.
- `coverage/gen_coverage.py`, `coverage/coverage_report.md` — real,
  executed coverage collection over the Python coherence model.
- `scripts/*.sh` — automation wrapping the above.
- `platform/build_platform.sh` — documents (does not vendor) the exact
  upstream clone/generation steps.
- All `docs/results/*.txt` logs — real captured tool output, not
  hand-written.
- `README.md`, `KNOWN_ISSUES.md`, `ATTRIBUTION.md`, this file's structure.
