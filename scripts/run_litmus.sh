#!/bin/bash
# Run all 3 litmus tests against the protocol-level coherence model.
# See ../litmus_tests/README.md for scope notes.
set -uo pipefail
cd "$(dirname "$0")/../litmus_tests"

fail=0
for t in mp_message_passing.py sb_store_buffering.py ww_write_write_race.py; do
    echo "=== $t ==="
    python3 "$t"
    rc=$?
    if [ $rc -ne 0 ]; then
        echo "*** $t FAILED (exit $rc) ***"
        fail=1
    fi
    echo
done

if [ $fail -eq 0 ]; then
    echo "All litmus tests PASSED"
else
    echo "One or more litmus tests FAILED"
fi
exit $fail
