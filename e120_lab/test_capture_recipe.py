"""Admission checks for the image-owned recipe prototype, not camera tests. MIT."""
import tempfile
from pathlib import Path
import unittest

from e120_lab.capture_recipe import build, candidate


class CaptureRecipeAdmission(unittest.TestCase):
    def test_unknown_firmware_cannot_reach_patch_logic(self):
        for image in (b'', b'unknown E120', bytes(4096)):
            with self.subTest(size=len(image)):
                with self.assertRaisesRegex(ValueError, 'Exact original E120'):
                    candidate(image, b'unknown code', {})

    def test_unknown_firmware_cannot_create_build_output(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root)/'must-not-exist'
            with self.assertRaisesRegex(ValueError, 'Exact original E120'):
                build(b'unknown', target)
            self.assertFalse(target.exists())


if __name__ == '__main__': unittest.main()
