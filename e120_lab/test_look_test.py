"""Input-free checks for the desktop look test (needs numpy and scipy)."""
import unittest

import numpy as np

from e120_lab import look_test as lt


class LookTestMaths(unittest.TestCase):
    def test_flog2_is_continuous_and_places_middle_grey(self):
        cut = 0.000889
        self.assertAlmostEqual(float(lt.flog2(np.array(cut - 1e-9))), float(lt.flog2(np.array(cut))), places=5)
        self.assertAlmostEqual(float(lt.flog2(np.array(0.18))), 0.391, places=3)

    def test_identity_cube_is_identity(self):
        n = 5
        axis = np.linspace(0, 1, n, dtype=np.float32)
        b, g, r = np.meshgrid(axis, axis, axis, indexing='ij')
        cube = np.stack([r, g, b], -1)
        rgb = np.random.default_rng(1).random((50, 3)).astype(np.float32)
        np.testing.assert_allclose(lt.apply_cube(cube, rgb), rgb, atol=1e-6)

    def test_lab_round_trip(self):
        rgb = np.random.default_rng(2).random((200, 3))
        np.testing.assert_allclose(lt.encoded_from_lab(lt.lab_from_encoded(rgb)), rgb, atol=1e-6)

    def test_ciede2000_reference_pairs(self):
        # Sharma, Wu & Dalal (2005) test data, pairs 1, 7 and 17.
        a = np.array([[50, 2.6772, -79.7751], [50, 0, 0], [50, 2.5, 0]])
        b = np.array([[50, 0, -82.7485], [50, -1, 2], [73, 25, -18]])
        np.testing.assert_allclose(lt.delta_e2000(a, b), [2.0425, 2.3669, 27.1492], atol=1e-4)

    def test_zero_parameters_leave_image_unchanged(self):
        rgb = np.random.default_rng(3).random((100, 3)) * 0.9 + 0.05
        for kind in lt.MODELS:
            params = np.zeros(lt.model_size(kind))
            np.testing.assert_allclose(lt.apply_model(params, rgb, kind), lt.lab_from_encoded(rgb), atol=1e-6)


if __name__ == '__main__':
    unittest.main()
