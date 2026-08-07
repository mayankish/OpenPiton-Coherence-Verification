#!/bin/bash
# Re-run the formal harness against both injected-bug mutants of
# l2_amo_alu.v and confirm each is caught (BMC finds a counterexample,
# i.e. sby exits non-zero). See ../mutation/mutation_results.md.
set -uo pipefail
cd "$(dirname "$0")/../mutation"

export YOSYS=${YOSYS:-yowasp-yosys}
export SMTBMC=${SMTBMC:-yowasp-yosys-smtbmc}

run_mutant () {
    local mutant_file="$1"
    local label="$2"
    local workdir
    workdir=$(mktemp -d)
    cp "$mutant_file" "$workdir/l2_amo_alu.v"
    cp ../formal/l2_amo_alu_properties.sv "$workdir/"
    cp ../platform/generated/include/l2.tmp.h "$workdir/"
    cp ../platform/generated/include/define.tmp.h "$workdir/"
    cp ../platform/generated/include/iop.h "$workdir/"
    cp ../platform/generated/include/network_define.v "$workdir/"
    cp ../platform/generated/include/dmbr_define.v "$workdir/"
    cp ../platform/generated/include/sys.h "$workdir/"
    cp ../platform/generated/include/tlu.h "$workdir/"
    cp ../platform/generated/include/xst_defines.h "$workdir/"
    cat > "$workdir/mutant.sby" << SBYEOF
[options]
mode bmc
depth 2

[engines]
smtbmc z3

[script]
read_verilog -sv define.tmp.h l2.tmp.h l2_amo_alu.v l2_amo_alu_properties.sv
prep -top l2_amo_alu_formal_top

[files]
l2.tmp.h
define.tmp.h
iop.h
network_define.v
dmbr_define.v
sys.h
tlu.h
xst_defines.h
l2_amo_alu.v
l2_amo_alu_properties.sv
SBYEOF
    echo "=== $label ==="
    (cd "$workdir" && yowasp-sby -f mutant.sby)
    rc=$?
    if [ $rc -ne 0 ]; then
        echo "$label: CAUGHT (sby found a counterexample, exit $rc) -- expected"
    else
        echo "$label: NOT CAUGHT (sby reported PASS against a mutant!) -- unexpected, investigate"
    fi
    rm -rf "$workdir"
    return $rc
}

run_mutant l2_amo_alu_mutant1_and_or_opcode_swap.v "Mutant 1 (AND/OR opcode swap)"
m1=$?
run_mutant l2_amo_alu_mutant2_nop_corrupts_data.v "Mutant 2 (NOP corrupts data)"
m2=$?

if [ $m1 -ne 0 ] && [ $m2 -ne 0 ]; then
    echo "Both mutations caught (2/2)"
    exit 0
else
    echo "Not all mutations were caught -- see mutation_results.md"
    exit 1
fi
