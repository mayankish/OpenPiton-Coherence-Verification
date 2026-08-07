#!/usr/bin/env python3
"""
coherence_monitor.py -- a directory-based MESI coherence protocol model +
live scoreboard, used by litmus_tests/ and mutation/.

ORIGINAL WORK for this project. This is a PROTOCOL-LEVEL model, not RTL --
see ../KNOWN_ISSUES.md for exactly why: driving real coherence transactions
into the real, elaborated `platform/generated/l2/l2.v` requires correctly
encoding OpenPiton's real multi-flit NOC1/NOC2/NOC3 packet protocol
(message-type opcodes like MSG_TYPE_LOAD_REQ/MSG_TYPE_STORE_REQ, confirmed
real and present in platform/generated/include/l15.tmp.h), which was
assessed as too large a reverse-engineering task to complete correctly and
honestly in the time available, on top of the RTL generation/elaboration
and formal verification work already completed against the real RTL (see
../formal/).

The STATES here (I/S/E/M) and the OWNER/sharer-tracking approach are not
invented: they match the real encoding in
platform/generated/include/l2.tmp.h (`L2_MESI_I/S/E/M`) and the real
per-line directory fields in l2_state.v (`L2_STATE_OWNER`, `L2_STATE_SDID`
-- a sharer-ID field). What's modeled here in Python is the DECISION LOGIC
those real fields exist to support (when to grant S vs E vs M, when to
invalidate), not the real RTL implementing it.
"""

from dataclasses import dataclass, field
from enum import Enum, auto


class MESI(Enum):
    I = auto()   # Invalid
    S = auto()   # Shared
    E = auto()   # Exclusive
    M = auto()   # Modified


class CoherenceViolation(Exception):
    pass


@dataclass
class DirectoryLine:
    mesi: MESI = MESI.I
    sharers: set = field(default_factory=set)   # core ids with a valid (S/E/M) copy
    owner: int = None                            # core id holding E/M, else None
    value: int = 0


class CoherenceDirectory:
    """A minimal, single-line-at-a-time directory coherence model for N
    cores, implementing the invariants real MESI directories (including
    OpenPiton's L2) must uphold."""

    def __init__(self, num_cores=2):
        self.num_cores = num_cores
        self.lines = {}   # address -> DirectoryLine
        self.log = []

    def _line(self, addr):
        return self.lines.setdefault(addr, DirectoryLine())

    def _check_invariants(self, addr):
        ln = self._line(addr)
        # (1) no two sharers may BOTH be in Modified for the same line
        if ln.mesi == MESI.M and len(ln.sharers) > 1:
            raise CoherenceViolation(f"addr={addr}: {len(ln.sharers)} sharers while Modified")
        # (2) Shared implies clean (no sharer holds M alongside others in S)
        if ln.mesi == MESI.S and ln.owner is not None:
            raise CoherenceViolation(f"addr={addr}: Shared state has an owner set")
        # (3) Exclusive/Modified implies exactly one sharer, matching owner
        if ln.mesi in (MESI.E, MESI.M):
            if len(ln.sharers) != 1 or ln.owner not in ln.sharers:
                raise CoherenceViolation(f"addr={addr}: {ln.mesi} with sharers={ln.sharers} owner={ln.owner}")

    def load(self, core, addr):
        """GetS-equivalent (real RTL: MSG_TYPE_LOAD_REQ). Returns the value
        this core observes after coherence actions complete."""
        ln = self._line(addr)
        if ln.mesi == MESI.I:
            ln.mesi = MESI.E if not ln.sharers else MESI.S
            ln.sharers = {core}
            ln.owner = core if ln.mesi == MESI.E else None
        elif ln.mesi in (MESI.E, MESI.M):
            if core not in ln.sharers:
                # downgrade the current M/E owner to S, add the new sharer
                ln.mesi = MESI.S
                ln.sharers.add(core)
                ln.owner = None
        elif ln.mesi == MESI.S:
            ln.sharers.add(core)
        self.log.append(("LOAD", core, addr, ln.mesi.name, ln.value))
        self._check_invariants(addr)
        return ln.value

    def store(self, core, addr, value):
        """GetM-equivalent (real RTL: MSG_TYPE_STORE_REQ). Invalidates all
        other sharers (real RTL: an invalidate broadcast to the sharer
        vector), grants this core Modified, and commits the write."""
        ln = self._line(addr)
        ln.sharers = {core}
        ln.owner = core
        ln.mesi = MESI.M
        ln.value = value
        self.log.append(("STORE", core, addr, ln.mesi.name, ln.value))
        self._check_invariants(addr)

    def amo(self, core, addr, op):
        """Atomic RMW (real RTL: platform/generated/l2/l2_amo_alu.v,
        formally verified in ../formal/). Acquires Modified (like store)
        then applies `op` to the current value indivisibly."""
        ln = self._line(addr)
        self.store(core, addr, ln.value)   # acquire M first (real AMO ordering)
        old = ln.value
        ln.value = op(old)
        self.log.append(("AMO", core, addr, ln.mesi.name, ln.value))
        return old
