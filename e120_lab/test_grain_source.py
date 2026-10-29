"""Fail-closed resource and native-input bounds. SPDX-License-Identifier: MIT."""
from types import SimpleNamespace
import unittest

from e120_lab.grain_source import package_read, geometry, descriptor


class GrainSourceBoundsTests(unittest.TestCase):
    def setUp(self):
        self.block = SimpleNamespace(kind=0x106, address=0x1000,
                                     header=b'HEAD', payload=b'payload', trailer=b'TAIL')

    def test_exact_extent_includes_original_container_boundaries(self):
        self.assertEqual(package_read([self.block], 0x1000, 15), b'HEADpayloadTAIL')
        self.assertEqual(package_read([self.block], 0x1004, 7), b'payload')

    def test_missing_or_partial_extent_never_becomes_zero_filled_data(self):
        for address, size in ((0xFFF, 4), (0x1000, 16), (0x100F, 1),
                              (0x1000, 0), (0x1000, -1), (True, 1), (0x1000, 1.5)):
            with self.subTest(address=address, size=size), self.assertRaises(ValueError):
                package_read([self.block], address, size)
        self.block.kind = 0x101
        with self.assertRaises(ValueError):
            package_read([self.block], 0x1000, 4)

    def test_out_of_range_native_inputs_rejected_before_execution(self):
        for args in ((-1,), (65536,), (True,), (2, 256), (2, 0, -1), (2, 0, 0, 1.5)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                geometry(b'', *args)

    def test_truncated_or_oversized_descriptors_rejected(self):
        for length in (0, 63, 65, 1116):
            with self.subTest(length=length), self.assertRaises(ValueError):
                descriptor(bytes(length))


if __name__ == '__main__':
    unittest.main()
