"""Firmware identity guard for automatic capture call-site patching. MIT."""
import unittest

from e120_lab.preset_cycle import candidate, callsite_audit


class CycleAdmission(unittest.TestCase):
    def test_unknown_images_rejected_before_patch_or_call_inventory(self):
        for image in (b'', bytes(4096), b'unknown E120 build'):
            with self.assertRaisesRegex(ValueError, 'Exact original E120'):
                candidate(image, None)
            with self.assertRaisesRegex(ValueError, 'Exact original E120'):
                callsite_audit(image)


if __name__ == '__main__':
    unittest.main()
