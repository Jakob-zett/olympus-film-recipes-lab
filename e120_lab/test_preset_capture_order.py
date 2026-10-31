"""Keep outer-route patches limited to the reviewed original E120 image. MIT."""
import unittest
from e120_lab.preset_capture_order import candidate


class CaptureOrderAdmission(unittest.TestCase):
    def test_unknown_image_is_rejected_before_any_patch(self):
        for data in (b'',bytes(4096),b'not E120 firmware'):
            with self.assertRaisesRegex(ValueError,'exact original'):candidate(data,{})


if __name__=='__main__':unittest.main()
