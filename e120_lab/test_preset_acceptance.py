"""Tests for the read-only preset acceptance audit. SPDX-License-Identifier: MIT."""
import tempfile
import unittest
from pathlib import Path

from e120_lab import preset_acceptance as audit


class AcceptanceAuditTests(unittest.TestCase):
    def test_current_reports_cannot_claim_camera_ready(self):
        result = audit.run()
        self.assertFalse(result["ready_for_camera_test"])
        self.assertFalse(result["pixel_product_ready"])
        self.assertTrue(result["first_preset_requires_grain"])
        self.assertIn("capture_order", result["next_blockers"])
        self.assertIn("myset_complete", result["next_blockers"])
        self.assertIn("recovery_verified", result["next_blockers"])
        self.assertIn("grain_pixels", result["product_blockers"])

    def test_source_hash_guard_detects_changed_evidence_dependency(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "source.py"
            path.write_text("old")
            report = {"source_sha256": {str(path): "0" * 64}}
            self.assertEqual(audit.verify_sources(report)[0]["reason"], "sha256_mismatch")

    def test_missing_report_is_not_a_pass(self):
        path, report = audit.read_report("definitely-missing-report.json")
        self.assertIsNone(report)
        self.assertFalse(audit.truth(report, "passed"))

    def test_missing_hash_map_is_unverifiable(self):
        self.assertEqual(audit.verify_sources({"passed": True})[0]["reason"],
                         "source_hash_map_missing")


if __name__ == "__main__":
    unittest.main()
