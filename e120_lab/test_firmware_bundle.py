"""Reject unknown firmware before emitting a linked extension. MIT."""
from pathlib import Path
import tempfile
import unittest

from e120_lab.firmware_bundle import build, candidate


class BundleAdmission(unittest.TestCase):
    def test_unknown_image_does_not_create_build_or_candidate(self):
        with tempfile.TemporaryDirectory() as root:
            out=Path(root)/'must-not-exist'
            for image in (b'',bytes(4096),b'unknown E120 build'):
                with self.assertRaisesRegex(ValueError,'Exact original E120'):
                    build(image,out)
                self.assertFalse(out.exists())
                with self.assertRaisesRegex(ValueError,'Exact original E120'):
                    candidate(image,b'',{})


if __name__=='__main__':unittest.main()
