"""Scoped E120 instruction corrections; the pinned GNU binary is unchanged.

SPDX-License-Identifier: MIT
Source: Panasonic MN103SA7D/A7G, 232A7-012E, XVI-67 (PDF page 519).
https://mk4-wiki.denkdose.de/_media/artikel/nav_nx/teardown/mn103s.pdf
Only the exact BSCH D0,D1 site followed immediately by BCC is supported.
Undefined V/N/Z flags are preserved, not assigned hardware meanings. This
does not emulate delayed PSW visibility for arbitrary subsequent instructions.
"""
from e120_lab.lab import require

BSCH = 0x604BE46B
MANUAL_URL = 'https://mk4-wiki.denkdose.de/_media/artikel/nav_nx/teardown/mn103s.pdf'


def bit_search(source, position):
    require(all(type(v) is int and 0 <= v <= 0xFFFFFFFF for v in (source, position)),
            'BSCH operands must be unsigned 32-bit integers')
    start = (position & 31) - 1
    if start < 0:
        start = 31
    candidates = source & ((1 << (start + 1)) - 1)
    return (candidates.bit_length() - 1, 0) if candidates else (0, 1)


def correct_bsch(state):
    require(state.regs['pc'] == BSCH and state.read(BSCH, 4) == b'\xf6\x71\xc6\x04',
            'Unreviewed BSCH instruction or flag consumer')
    value, carry = bit_search(state.regs['d0'], state.regs['d1'])
    state.regs['d1'] = value
    state.regs['psw'] = (state.regs['psw'] & ~4) | (carry << 2)
    state.regs['pc'] += 2
    state.events.append(dict(kind='model', name='Manual-backed exact BSCH site',
                            entry=hex(BSCH), result=value, C=carry))


def qualify(image):
    """Run the real E120 helper for empty/full and all single-free-bit maps."""
    from e120_lab.runtime import E120State
    from e120_lab.native_probe import CALLER, SP, SAVED
    rows = []
    cases = [(0, 31), (0xFFFFFFFF, 255)]
    cases += [(0xFFFFFFFF ^ (1 << bit), bit) for bit in range(32)]
    for bitmap, expected in cases:
        state = E120State(image, 0x604BE468, 0, 0, {'d0': bitmap})
        result = state.run({BSCH}, limit=20)
        require(result['status'] == 'breakpoint' and state.regs['pc'] == BSCH,
                'Helper did not reach its reviewed BSCH site')
        correct_bsch(state)
        result = state.run({CALLER + 7}, limit=20)
        require(result['status'] == 'breakpoint' and state.regs['pc'] == CALLER + 7,
                'Corrected helper did not return')
        require(state.regs['d0'] == expected and state.regs['sp'] == SP and
                all(state.regs[k] == v for k, v in SAVED.items()),
                'Helper result or calling convention differs')
        rows.append(dict(bitmap=hex(bitmap), result=expected, passed=True))
    return rows
