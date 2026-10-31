"""Fail-closed admission for the combined image/job patch. MIT."""
import tempfile
from pathlib import Path
import unittest

from e120_lab.image_job_bridge import build,candidate


class ImageJobAdmission(unittest.TestCase):
    def test_unknown_main_cannot_reach_patch_composition(self):
        for image in (b'',b'unknown E120',bytes(4096)):
            with self.assertRaisesRegex(ValueError,'Exact original E120'):
                candidate(image,None)

    def test_unknown_main_cannot_create_build_tree(self):
        with tempfile.TemporaryDirectory() as root:
            target = Path(root)/'must-not-exist'
            with self.assertRaisesRegex(ValueError,'Exact original E120'):
                build(b'unknown',target)
            self.assertFalse(target.exists())


if __name__ == '__main__':unittest.main()
