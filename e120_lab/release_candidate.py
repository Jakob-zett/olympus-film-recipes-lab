"""Revised data-only candidate, outside the adjacent-table LUT tail.

SPDX-License-Identifier: MIT
No output or device API. A caller must independently qualify packaging.
"""
import struct

from e120_lab.lab import sha, require
from e120_lab.native_probe import MAIN_SHA, BASE, TABLE, differences

RECORD = 2
FIELD = TABLE + RECORD * 28 + 16
BEFORE, AFTER = -64, -39
OUTPUT_FIELD = 676 + RECORD * 24 + 22
CONFIG_FIELD = 0x20C + OUTPUT_FIELD
BANK_FIELD = 728 + RECORD * 24 + 22


def make(image):
    require(sha(image) == MAIN_SHA, "Requires the exact E120 1400 stock main")
    offset = FIELD - BASE
    require(struct.unpack_from("<h", image, offset)[0] == BEFORE, "Original field mismatch")
    altered = bytearray(image)
    struct.pack_into("<h", altered, offset, AFTER)
    altered = bytes(altered)
    require(differences(image, altered) == [offset], "Candidate must change one decoded byte")
    return altered


def specification():
    return {"record": RECORD, "table": hex(TABLE), "runtime_field": hex(FIELD),
            "decoded_offset": hex(FIELD - BASE), "before_i16": BEFORE, "after_i16": AFTER,
            "before_hex": struct.pack("<h", BEFORE).hex(), "after_hex": struct.pack("<h", AFTER).hex(),
            "changed_decoded_bytes": 1, "reason": "Move outside the preceding table's 128-halfword upload tail"}
