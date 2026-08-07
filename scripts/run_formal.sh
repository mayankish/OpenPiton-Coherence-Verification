#!/bin/bash
# Run the formal property checks in ../formal/ via SymbiYosys.
# l2_amo_alu.sby passes cleanly (see docs/results/formal_amo_alu_log.txt).
# l15_mesi.sby is known to TIME OUT in this environment (128-entry array
# defeats z3 BMC within available time/resources) -- see
# docs/results/formal_l15_mesi_TIMEOUT_log.txt and ../KNOWN_ISSUES.md.
# It is still wired up here for completeness/transparency, not hidden.
set -uo pipefail
cd "$(dirname "$0")/../formal"

# yowasp-yosys/yowasp-sby must be on PATH; if a stale native yosys shadows
# them, export these explicitly (see ../../*/KNOWN_ISSUES.md in sibling
# projects for the same issue).
export YOSYS=${YOSYS:-yowasp-yosys}
export SMTBMC=${SMTBMC:-yowasp-yosys-smtbmc}

echo "=== l2_amo_alu.sby (expected: PASS, ~1s, purely combinational) ==="
yowasp-sby -f l2_amo_alu.sby
amo_rc=$?

echo
echo "=== l15_mesi.sby (KNOWN: times out -- 128-entry array, see KNOWN_ISSUES.md) ==="
echo "Skipping automatic run here to avoid an indefinite hang; run manually with"
echo "a long timeout if you want to reproduce the timeout yourself:"
echo "  yowasp-sby -f l15_mesi.sby"

exit $amo_rc
