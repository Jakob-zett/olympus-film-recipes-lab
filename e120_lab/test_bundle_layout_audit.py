import unittest

from e120_lab.bundle_layout_audit import BANK_BYTES, audit
from e120_lab.complete_bundle import END, EXTENSION, REGISTRY, REGISTRY_BYTES, RUNTIME_BYTES
from e120_lab.lab import select_e120
from pathlib import Path


class BundleLayoutAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        stock = Path("firmware_files/e120-catalog/OLY_E_120_1400_0000_0000.BIN").read_bytes()
        _, blocks = select_e120(stock)
        cls.report = audit(blocks[0].payload, import_bytes=319)

    def test_current_layout_matches_36_byte_gap(self):
        current = self.report["variants"][0]
        self.assertEqual(current["used_bytes"], 8156)
        self.assertEqual(current["slack_or_overflow"], 36)
        self.assertEqual(REGISTRY - (EXTENSION + 7644), 36)

    def test_embedded_bank_overflows_current_section(self):
        row = self.report["variants"][1]
        self.assertEqual(row["embedded_bank_bytes"], BANK_BYTES)
        self.assertEqual(row["slack_or_overflow"], -1948)
        self.assertFalse(self.report["physical_space_proven"])

    def test_removing_import_code_is_only_small_saving(self):
        external = self.report["variants"][2]
        embedded = self.report["variants"][3]
        self.assertEqual(external["slack_or_overflow"], 355)
        self.assertEqual(embedded["slack_or_overflow"], -1629)
        self.assertTrue(embedded["exact_link_required"])


if __name__ == "__main__":
    unittest.main()
