"""Ensure a stopped converter diagnostic cannot become a passed review claim. MIT."""
import json
import tempfile
import unittest
from pathlib import Path

from e120_lab.lab import ROOT, sha
from e120_lab.oem_review import read_boundary


class BoundaryEvidenceAdmission(unittest.TestCase):
    def fixture(self):
        source = ROOT/'e120_lab/oem_review.py'
        return dict(probe_completed=True, camera_accessed=False, firmware_exported=False,
                    source_sha256={str(source.relative_to(ROOT)):sha(source.read_bytes())})

    def read(self, report):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'report.json'
            path.write_text(json.dumps(report))
            return read_boundary(path)

    def test_completed_boundary_is_not_promoted_to_passed(self):
        result = self.read(self.fixture())
        self.assertTrue(result['probe_completed'])
        self.assertNotIn('passed', result)

    def test_source_change_is_rejected(self):
        report = self.fixture()
        report['source_sha256']['e120_lab/oem_review.py'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'source changed'):
            self.read(report)

    def test_passed_claim_is_rejected(self):
        report = self.fixture()
        report['passed'] = True
        with self.assertRaisesRegex(ValueError, 'bounded diagnostic'):
            self.read(report)

    def test_source_escape_is_rejected_before_read(self):
        report = self.fixture()
        report['source_sha256'] = {'../outside-repository': '0'*64}
        with self.assertRaisesRegex(ValueError, 'escapes repository'):
            self.read(report)

    def test_device_action_is_rejected(self):
        for field in ('camera_accessed', 'firmware_exported'):
            with self.subTest(field=field):
                report = self.fixture()
                report[field] = True
                with self.assertRaisesRegex(ValueError, 'device action or firmware export'):
                    self.read(report)


if __name__ == '__main__':
    unittest.main()
