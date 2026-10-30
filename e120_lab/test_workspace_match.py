"""Guard correspondence claims and read-only input handling. SPDX-License-Identifier: MIT"""
import tempfile
from pathlib import Path
import unittest

from e120_lab.workspace_match import locate, scan_file, patterns, MAX_BYTES


class WorkspaceMatchTests(unittest.TestCase):
    def test_overlapping_matches_and_exact_cap_are_distinct(self):
        self.assertEqual(locate(b'abababa',b'aba',2),dict(offsets=[0,2],truncated=True))
        self.assertEqual(locate(b'ababa',b'aba',2),dict(offsets=[0,2],truncated=False))

    def test_absence_and_zero_signatures(self):
        self.assertEqual(locate(b'abcd',b'xyz'),dict(offsets=[],truncated=False))
        for needle in (b'',bytes(28)):
            with self.assertRaises(ValueError):locate(b'abcd',needle)

    def test_signatures_must_match_all_bytes(self):
        needle=bytes(range(32))
        altered=bytearray(needle);altered[-1]^=1
        self.assertEqual(locate(bytes(altered),needle)['offsets'],[])
        self.assertEqual(locate(b'prefix'+needle+b'suffix',needle)['offsets'],[6])

    def test_file_scan_does_not_modify_or_execute_input(self):
        with tempfile.TemporaryDirectory() as root:
            path=Path(root)/'test.dylib';original=b'not executable\0TEST-COLOR\0'
            path.write_bytes(original)
            result=scan_file(path,{'color':b'TEST-COLOR','absent':b'GRAIN'})
            self.assertEqual(result['matching_signatures'],1)
            self.assertEqual(path.read_bytes(),original)
            self.assertIn('not proof',result['interpretation'])

    def test_archive_and_oversize_inputs_rejected(self):
        with tempfile.TemporaryDirectory() as root:
            archive=Path(root)/'OWSetup.dmg';archive.write_bytes(b'installer')
            with self.assertRaisesRegex(ValueError,'Extract'):scan_file(archive,{'test':b'test'})
            big=Path(root)/'large.dylib'
            with big.open('wb') as out:out.truncate(MAX_BYTES+1)
            with self.assertRaisesRegex(ValueError,'size'):scan_file(big,{'test':b'test'})

    def test_wrong_firmware_rejected(self):
        with self.assertRaises(ValueError):patterns(b'not an original E120 firmware')


if __name__ == '__main__':unittest.main()
