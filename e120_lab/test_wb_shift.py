"""Independent WB arithmetic witnesses and fail-closed probe bounds. SPDX-License-Identifier: MIT."""
import unittest
from e120_lab.wb_shift import expected, preprocess


class WBShiftTests(unittest.TestCase):
    def test_neutral_preserves_unequal_last_channels(self):
        self.assertEqual(expected((640,512,256,320),0,0),(640,512,256,320))

    def test_direction_and_integer_rounding(self):
        self.assertEqual(expected((512,384,256,256),1,0),(522,376,256,256))
        self.assertEqual(expected((512,384,256,256),0,1),(500,376,256,256))
        self.assertEqual(expected((640,512,256,320),-7,-7),(626,662,256,320))

    def test_unreviewed_inputs_fail_before_emulation(self):
        good=(512,384,256,256)
        for gains,rb,gm in (((1,2,3),0,0),((512,384,0,256),0,0),
                            ((4096,4096,1,1),0,0),(good,8,0),(good,0,True)):
            with self.subTest(gains=gains,rb=rb,gm=gm),self.assertRaises(ValueError):
                preprocess(b'',gains,good,rb,gm)
