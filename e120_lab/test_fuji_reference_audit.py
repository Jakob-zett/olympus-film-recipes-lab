"""Reject malformed color references before interpreting their values. SPDX-License-Identifier: MIT"""
import unittest
import numpy as np
from e120_lab.fuji_reference_audit import cube


def tiny(rows=None,header='LUT_3D_SIZE 2'):
    rows=rows if rows is not None else ['0 0 0']*8
    return (header+'\n'+'\n'.join(rows)+'\n').encode()


class FujiReferenceTests(unittest.TestCase):
    def test_valid_cube_and_comments(self):
        data,comments=cube(b'#source: test\n'+tiny())
        self.assertEqual(data.shape,(2,2,2,3));self.assertEqual(comments,['source: test'])
        self.assertTrue(np.isfinite(data).all())

    def test_truncated_and_extra_samples_rejected(self):
        for count in (7,9):
            with self.assertRaises(ValueError):cube(tiny(['0 0 0']*count))

    def test_nonfinite_and_nonrgb_rejected(self):
        for row in ('nan 0 0','inf 0 0','0 0','0 0 0 0'):
            with self.assertRaises(ValueError):cube(tiny([row]+['0 0 0']*7))

    def test_nonstandard_domain_not_silently_treated_as_normalized(self):
        with self.assertRaises(ValueError):cube(tiny(header='DOMAIN_MAX 2 2 2\nLUT_3D_SIZE 2'))

    def test_duplicate_grid_rejected(self):
        with self.assertRaises(ValueError):cube(tiny(header='LUT_3D_SIZE 2\nLUT_3D_SIZE 2'))


if __name__=='__main__':unittest.main()
