"""Manual-defined search direction, wrap and no-match cases. SPDX-License-Identifier: MIT."""
import unittest
from e120_lab.instructions import bit_search


class BitSearchTests(unittest.TestCase):
    def test_every_single_bit_and_start(self):
        for bit in range(32):
            for start in range(32):
                expected = (bit, 0) if start == 0 or bit < start else (0, 1)
                self.assertEqual(bit_search(1 << bit, start), expected)

    def test_descending_priority_and_high_bits_ignored(self):
        for start, value in ((0,31),(31,7),(8,7),(7,0),(1,0)):
            self.assertEqual(bit_search(0x80000081, start), (value,0))
            self.assertEqual(bit_search(0x80000081, 0xFFFFFFE0 | start), (value,0))
        self.assertEqual(bit_search(0,0),(0,1))

    def test_invalid_operands(self):
        for value in (-1,1<<32,True,1.5):
            with self.assertRaises(ValueError): bit_search(value,0)
            with self.assertRaises(ValueError): bit_search(0,value)
