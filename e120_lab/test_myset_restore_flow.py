import tempfile
import unittest
from pathlib import Path
from e120_lab.myset_restore_flow import probe

class RestoreFlowAdmission(unittest.TestCase):
    def test_unknown_firmware_does_not_create_output(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/'never-created'
            with self.assertRaisesRegex(ValueError,'catalogued'):
                probe(b'not firmware',out)
            self.assertFalse(out.exists())
