"""Admission checks for raw grain payloads and native image patches. MIT."""
import unittest
from e120_lab.preset_grain_bind import candidate,grain_header


class GrainPresetAdmission(unittest.TestCase):
    def test_out_of_range_or_noninteger_gain_rejected(self):
        for value in (-1,1025,True,False,0.5,'512',None):
            with self.assertRaisesRegex(ValueError,'integer'):grain_header(value)

    def test_unqualified_image_never_reaches_patch(self):
        for image in (b'',bytes(4096),b'not official E120 firmware'):
            with self.assertRaisesRegex(ValueError,'exact original'):candidate(image,{})


if __name__=='__main__':unittest.main()
