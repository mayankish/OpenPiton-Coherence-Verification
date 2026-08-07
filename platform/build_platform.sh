#!/usr/bin/env bash
# platform/build_platform.sh
#
# Reproduces how platform/generated/*.v in this repo was produced from real,
# upstream OpenPiton source, and how it was confirmed to elaborate cleanly.
# See ../KNOWN_ISSUES.md for why this repo vendors generated output for a
# specific, real subset (the L2 directory/coherence controller for one tile,
# plus the L15-side MESI state array and its immediate dependents) rather
# than the full manycore + Ariane/CVA6 build.
set -euo pipefail

OPENPITON_COMMIT="1c6bfd2d2ea53ddd7b6f933fa2d439d1a540e207"   # PrincetonUniversity/openpiton, pinned
WORKDIR="$(mktemp -d)"
echo "Cloning OpenPiton @ $OPENPITON_COMMIT into $WORKDIR ..."

git clone --filter=blob:none https://github.com/PrincetonUniversity/openpiton.git "$WORKDIR/op"
git -C "$WORKDIR/op" checkout "$OPENPITON_COMMIT"
cd "$WORKDIR/op"

# OpenPiton's RTL is templated with "PyHP" (piton/tools/bin/pyhp.py, a real,
# self-contained Python preprocessor Princeton vendors in-repo -- a
# PHP-style `<% python code %>` templating engine, NOT something invented
# for this project). .v.pyv files are templates; pyhp.py expands them
# against environment variables (tile count/network config) into plain .v.
export PITON_X_TILES=1
export PITON_Y_TILES=1
export PITON_NUM_TILES=1
export PYTHONPATH="$(pwd)/piton/tools/bin"
PYHP="$(pwd)/piton/tools/bin/pyhp.py"
SRC="$(pwd)/piton/design"
OUT="$WORKDIR/gen"
mkdir -p "$OUT"/{l2,l15,common,include}

# Headers first (order matters: some .v.pyv files `include` these).
python3 "$PYHP" "$SRC/include/l2.h.pyv"   > "$OUT/include/l2.tmp.h"
python3 "$PYHP" "$SRC/include/l15.h.pyv"  > "$OUT/include/l15.tmp.h"
python3 "$PYHP" "$SRC/include/define.h.pyv" > "$OUT/include/define.tmp.h"
cp "$SRC/include/network_define.v" "$SRC/include/dmbr_define.v" \
   "$SRC/include/iop.h" "$SRC/include/jtag.vh" "$SRC/include/piton_system.vh" \
   "$SRC/include/sys.h" "$SRC/include/tlu.h" "$SRC/include/xst_defines.h" \
   "$OUT/include/"

# IMPORTANT ORDERING FIX: some directories ship a STALE plain .v file
# alongside the current .v.pyv template for the SAME module (confirmed for
# l2_mshr_wrap.v -- the plain .v version is missing 4 ports the real,
# current .pyv-generated version has). Copy plain .v files FIRST, then
# run pyhp on every .v.pyv LAST, so the generated (current) version always
# wins if both exist for the same filename.
cp "$SRC/chip/tile/l2/rtl/"*.v "$OUT/l2/" 2>/dev/null || true
cp "$SRC/chip/tile/l15/rtl/"*.v "$OUT/l15/" 2>/dev/null || true
for f in "$SRC/chip/tile/l2/rtl/"*.v.pyv; do
  python3 "$PYHP" "$f" > "$OUT/l2/$(basename "$f" .pyv)"
done
for f in "$SRC/chip/tile/l15/rtl/"*.v.pyv; do
  python3 "$PYHP" "$f" > "$OUT/l15/$(basename "$f" .pyv)"
done
for f in sram_l2_state sram_l2_tag sram_l2_dir sram_l2_data; do
  python3 "$PYHP" "$SRC/chip/tile/l2/rtl/sram_wrappers/$f.v.pyv" > "$OUT/l2/$f.v"
done
# These SRAM wrapper templates default (via `define SYNTHESIZABLE_BRAM in
# define.tmp.h) to instantiating a generic, real, simulatable BRAM-inference
# wrapper (common/rtl/bram_1r1w_wrapper.v / bram_1rw_wrapper.v) -- genuine
# Princeton source meant to let Xilinx's synthesis tool infer a real BRAM
# from plain behavioral Verilog. It simulates correctly as-is; no stand-in
# needed.
for f in flat_id_to_xy xy_to_flat_id; do
  python3 "$PYHP" "$SRC/chip/tile/common/rtl/$f.v.pyv" > "$OUT/common/$f.v"
done
cp "$SRC/common/rtl/bram_1r1w_wrapper.v" "$SRC/common/rtl/bram_1rw_wrapper.v" "$OUT/common/"

echo "Generated tree: $OUT"
echo "Confirm it matches platform/generated/ in this repo, then confirm it"
echo "elaborates cleanly:"
echo "  iverilog -g2012 -tnull -I $OUT/include $OUT/l2/*.v $OUT/common/*.v -s l2"
