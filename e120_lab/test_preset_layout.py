"""Admission and native-prefix preservation for the revised recipe layout. MIT."""
import struct
import unittest

from e120_lab import preset_layout as layout, preset_publication as pub


class LayoutAdmission(unittest.TestCase):
    def components(self):
        return (pub.SLOTS[0], bytes(29), bytes(range(99)), bytes(3088),
                struct.pack('<256H', *range(256)))

    def test_metadata_cannot_modify_native_extra_parameters(self):
        args = self.components()
        outputs = [layout.compile_payload(*args, wb, grain)
                   for wb, grain in (((-7, 7), 0), ((0, 0), 512), ((7, -7), 1024))]
        for data in outputs:
            self.assertEqual(data[29:128], args[2])
            self.assertEqual(data[:128], outputs[0][:128])
            self.assertEqual(data[256:], outputs[0][256:])
        self.assertEqual(len({x[128:152] for x in outputs}), 3)

    def test_incomplete_native_table_is_rejected(self):
        args = list(self.components())
        for size in (0, 98, 100):
            args[2] = bytes(size)
            with self.assertRaisesRegex(ValueError, 'Complete preset components'):
                layout.compile_payload(*args, (0, 0))

    def test_invalid_controls_rejected_before_publication(self):
        args = self.components()
        for wb, grain in (((8, 0), 0), ((0, -8), 0), ((0, 0), -1), ((0, 0), 1025), ((0, 0), True)):
            with self.assertRaises(ValueError):
                layout.compile_payload(*args, wb, grain)

    def test_unknown_firmware_cannot_supply_native_parameters(self):
        with self.assertRaisesRegex(ValueError, 'exact original'):
            layout.native_extra(b'unknown firmware', bytes(1116))


if __name__ == '__main__':
    unittest.main()
