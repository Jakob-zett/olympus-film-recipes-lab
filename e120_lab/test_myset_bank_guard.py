import tempfile
import unittest
from pathlib import Path
from e120_lab.myset_bank_guard import probe

class BankGuardTests(unittest.TestCase):
    def test_crc_oracle_failed_transfer_and_full_block_mismatches(self):
        with tempfile.TemporaryDirectory() as t:
            result=probe(Path(t)/'out')
        self.assertTrue(result['passed'])
        self.assertEqual(result['bank_bytes'],8224)
        self.assertFalse(result['firmware_executed'])
        self.assertFalse(result['camera_accessed'])
