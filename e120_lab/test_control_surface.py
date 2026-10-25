"""Control-study bounds. SPDX-License-Identifier: MIT."""
import struct
import unittest

from e120_lab.control_surface import art_request, parameter_job, CONTROLS


class ControlSurfaceTests(unittest.TestCase):
    def test_art_key_is_split_into_native_fields(self):
        request = art_request(0x01020068, 0x100, 3)
        self.assertEqual(len(request), 624)
        self.assertEqual(len(art_request(0x01020068, 0x100, 0)), 1116)
        self.assertEqual(request[8:14], b'\x01\x02\x68\x00\x00\x01')
        self.assertEqual(request[16], 3)

    def test_invalid_art_inputs_are_rejected(self):
        for key, stage, kind in ((-1,0,0),(1<<32,0,0),(True,0,0),(5,-1,0),(5,65536,0),(5,0,4)):
            with self.subTest(key=key, stage=stage, kind=kind), self.assertRaises(ValueError):
                art_request(key,stage,kind)

    def test_stock_slider_ranges_are_bounded(self):
        for value in (-3,3,True,0.5):
            with self.subTest(value=value), self.assertRaises(ValueError):
                parameter_job(3,'sharpness',value,1280)
        with self.assertRaises(ValueError):
            parameter_job(3,'invented-grain-control',0,1280)

    def test_controls_do_not_overwrite_each_other_in_job(self):
        offsets = [36 + value[0] for value in CONTROLS.values()]
        self.assertEqual(len(set(offsets)),3)
        for name,(offset,_) in CONTROLS.items():
            job = parameter_job(3,name,-2,2560)
            self.assertEqual(struct.unpack_from('<b',job,36+offset)[0],-2)
            self.assertEqual(struct.unpack_from('<H',job,36+268)[0],2560)
            for other in offsets:
                if other != 36+offset:
                    self.assertEqual(job[other],0)


if __name__ == '__main__':
    unittest.main()
