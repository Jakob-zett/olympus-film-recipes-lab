"""Refuse unsupported color-grain inputs before native execution. SPDX-License-Identifier: MIT"""
import struct
import unittest
from e120_lab.grain_color import candidate
from e120_lab.grain_color_pixels import bridge,ICM


def block_fixture():
    block=bytearray(164)
    struct.pack_into('<I',block,4,0x0EEE2001)
    for at in (64,108):struct.pack_into('<I',block,at,0x002A0000)
    for at in (56,80,100,124):struct.pack_into('<3h',block,at,0,-128,-128)
    for at in (88,132):struct.pack_into('<3h',block,at,255,127,127)
    for at in (68,112):struct.pack_into('<3h',block,at,1024,0,0)
    struct.pack_into('<3h',block,140,0,128,128)
    return block


class ColorGrainGuards(unittest.TestCase):
    def test_unknown_firmware_is_rejected(self):
        for data in (b'',b'not firmware',bytes(2048)):
            with self.assertRaisesRegex(ValueError,'exact original'):candidate(data)

    def test_wrong_block_size_and_operation_rejected(self):
        with self.assertRaises(ValueError):bridge(bytes(163))
        block=block_fixture();struct.pack_into('<I',block,4,0)
        with self.assertRaisesRegex(ValueError,'operation'):bridge(block)

    def test_unreviewed_offset_or_gain_selection_rejected(self):
        for at in (56,64,140):
            block=block_fixture();block[at]^=1
            with self.assertRaises(ValueError):bridge(block)

    def test_invalid_pixels_rejected_before_library_calls(self):
        uninitialized=ICM.__new__(ICM)
        for source,noise in (((-1,0,0),0),((0,65536,0),0),((0,0,0),-1),((0,True,0),0)):
            with self.assertRaisesRegex(ValueError,'unsigned pixel'):uninitialized.pixel(source,noise)


if __name__=='__main__':unittest.main()
