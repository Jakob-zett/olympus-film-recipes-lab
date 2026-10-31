"""Admission checks for the read-only importer build. MIT."""
import tempfile
from pathlib import Path
import unittest

from e120_lab.bank_import import build


class ImportAdmission(unittest.TestCase):
    def test_unknown_firmware_cannot_create_build_output(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'must-not-exist'
            with self.assertRaisesRegex(ValueError,'Exact original E120'):
                build(b'unknown firmware',path)
            self.assertFalse(path.exists())

    def test_empty_firmware_is_not_an_import_environment(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'must-not-exist'
            with self.assertRaisesRegex(ValueError,'Exact original E120'):
                build(b'',path)
            self.assertFalse(path.exists())


if __name__ == '__main__':unittest.main()
