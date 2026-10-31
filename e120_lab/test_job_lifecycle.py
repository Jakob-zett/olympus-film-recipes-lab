"""Admission guards for the exact-size image-job allocation experiment. MIT."""
import unittest
from e120_lab.job_lifecycle import candidate,input_header,Heap,JOB_BYTES


class JobLifecycleAdmission(unittest.TestCase):
    def test_unknown_firmware_never_gets_allocation_patch(self):
        for raw in (b'',bytes(4096),b'unknown firmware'):
            with self.assertRaisesRegex(ValueError,'exact original'):candidate(raw)

    def test_unqualified_header_key_rejected(self):
        for key in (-1,0,True,3.0,0xffffffff):
            with self.assertRaisesRegex(ValueError,'header fixture'):input_header(key)

    def test_padding_is_not_silently_treated_as_real_allocation(self):
        for size in (JOB_BYTES-1,0x3a40,JOB_BYTES+1,JOB_BYTES+64):
            with self.assertRaisesRegex(ValueError,'allocation size'):Heap(size,0xa5)


if __name__=='__main__':unittest.main()
