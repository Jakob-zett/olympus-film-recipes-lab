"""Fail closed on unrecognized simulator sources or default-output targets. MIT."""
import unittest
from pathlib import Path
from e120_lab import mulqu_engine as engine

class MulquBuildAdmission(unittest.TestCase):
    def test_default_engine_cannot_be_an_output(self):
        with self.assertRaisesRegex(ValueError,'stable project path'):
            engine.build(engine.ENGINE)

    def test_missing_or_duplicated_replacement_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'expected one'):
            engine.patch_semantics('unrelated simulator source')
        with self.assertRaisesRegex(ValueError,'found 2'):
            engine.patch_semantics('(uint64_t)EXTEND8 (IMM8)\n'*2)

if __name__=='__main__':unittest.main()
