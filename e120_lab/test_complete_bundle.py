"""Unknown inputs cannot reach code generation or candidate mutation. MIT."""
import tempfile
from pathlib import Path
import unittest

from e120_lab import complete_bundle as bundle


class CompleteBundleAdmission(unittest.TestCase):
    def test_unknown_main_rejected_before_build_directory(self):
        with tempfile.TemporaryDirectory() as root:
            out=Path(root)/'absent'
            with self.assertRaisesRegex(ValueError, 'Exact original E120'):
                bundle.build(b'wrong firmware',out)
            self.assertFalse(out.exists())

    def test_unknown_main_rejected_before_symbol_access(self):
        with self.assertRaisesRegex(ValueError, 'Exact original E120'):
            bundle.candidate(b'wrong firmware',None)


if __name__ == '__main__':unittest.main()
