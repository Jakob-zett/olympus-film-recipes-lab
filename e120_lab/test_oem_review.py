"""Ensure a stopped converter diagnostic cannot become a passed review claim. MIT."""
import json
import tempfile
import unittest
from pathlib import Path

from e120_lab.lab import ROOT, sha
from e120_lab.oem_review import read_boundary, read_static_pointer_anchor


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

class StaticPointerEvidenceAdmission(unittest.TestCase):
    def fixture(self):
        return {
            'probe_completed': True, 'passed': True, 'main_sha256': 'stock',
            'physical_space_proven': False, 'camera_accessed': False,
            'classification': 'cross_boundary_window_of_original_pointer_cells',
            'low_id': 243, 'zero_based_index': 242,
            'cell': '0x6003e33c', 'cell_value': '0x618093b8',
            'next_cell_value': '0x61809430',
            'formula': 'table + 4 * (id & 0xfff) - 4',
            'source_sha256': {'e120_lab/oem_review.py': sha((ROOT/'e120_lab/oem_review.py').read_bytes())},
        }

    def read(self, report):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'report.json'
            path.write_text(json.dumps(report))
            return read_static_pointer_anchor(path, 'stock')

    def test_static_contract_is_admitted_without_ownership(self):
        self.assertFalse(self.read(self.fixture())['physical_space_proven'])

    def test_ownership_claim_is_rejected(self):
        report = self.fixture(); report['physical_space_proven'] = True
        with self.assertRaisesRegex(ValueError, 'ownership or device claim'):
            self.read(report)

    def test_wrong_cell_is_rejected(self):
        report = self.fixture(); report['cell'] = '0x6003e340'
        with self.assertRaisesRegex(ValueError, 'pointer contract changed'):
            self.read(report)


if __name__ == '__main__':
    unittest.main()
