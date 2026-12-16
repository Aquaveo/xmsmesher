"""Test InterpRasterSizeFunction_py.cpp."""
import unittest

import numpy as np

from xms.mesher.meshing import InterpRasterSizeFunction


class TestInterpRasterSizeFunction(unittest.TestCase):
    """Test InterpRasterSizeFunction Class."""

    def setUp(self):
        """Set up for each test case."""
        # 2x2 raster, north-up (dy < 0), origin at upper-left corner (0, 10)
        self.values = (1.0, 2.0, 3.0, 4.0)
        self.interp = InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 2, 2, self.values)

    def test_interp_to_pt_on_cell_center(self):
        """Interpolate to a point that lands exactly on a raster cell."""
        val = self.interp.interpolate_to_point((0.0, 10.0, 0.0))
        self.assertEqual(1.0, val)

    def test_interp_to_pts(self):
        """Interpolate to multiple points."""
        pts = ((0.0, 10.0, 0.0), (5.0, 10.0, 0.0))
        ret = self.interp.interpolate_to_points(pts)
        np.testing.assert_array_almost_equal((1.0, 2.0), ret)

    def test_set_truncation(self):
        """Test set_truncation and the truncation getters."""
        t_min = 1.5
        t_max = 3.5

        self.assertFalse(self.interp.truncate_interpolation_values)

        self.interp.set_truncation(t_max, t_min)

        self.assertTrue(self.interp.truncate_interpolation_values)
        self.assertEqual(t_min, self.interp.truncate_min)
        self.assertEqual(t_max, self.interp.truncate_max)

    def test_set_truncation_max_less_than_min_raises(self):
        """Test set_truncation raises when maximum < minimum."""
        with self.assertRaises(ValueError):
            self.interp.set_truncation(1.0, 2.0)

    def _assert_grid_values(self, interp, expected):
        """Assert interp returns expected (a 2x3 row-major grid) at its six grid points."""
        pts = [(5.0 * col, 10.0 - 5.0 * row, 0.0) for row in range(2) for col in range(3)]
        np.testing.assert_array_almost_equal(expected, interp.interpolate_to_points(pts))

    def test_numpy_arrays(self):
        """Arrays of each NumPy float type and shape give the same grid as a list."""
        grid = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]
        cases = {
            'float64 flat': np.array(grid, dtype=np.float64),
            'float32 flat': np.array(grid, dtype=np.float32),
            'float64 (ny, nx)': np.array(grid, dtype=np.float64).reshape(2, 3),
            'float32 (ny, nx)': np.array(grid, dtype=np.float32).reshape(2, 3),
            'int64 flat': np.array([1, 2, 3, 4, 5, 6], dtype=np.int64),
            'byte-swapped float64': np.array(grid, dtype=np.dtype(np.float64).newbyteorder()),
            'list': grid,
            'tuple': tuple(grid),
        }
        for name, values in cases.items():
            with self.subTest(name):
                interp = InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 3, 2, values)
                self._assert_grid_values(interp, grid)

    def test_non_contiguous_array_is_read_in_row_major_order(self):
        """A transposed or strided array is read in its own row-major order, not its memory order."""
        grid = np.array([[1.0, 2.0, 3.0], [4.0, 5.0, 6.0]])
        transposed = np.ascontiguousarray(grid.T).T  # shape (2, 3), Fortran order in memory
        strided = np.array([[1.0, 0.0, 2.0, 0.0, 3.0], [4.0, 0.0, 5.0, 0.0, 6.0]])[:, ::2]
        for name, values in {'transposed float64': transposed, 'strided float64': strided,
                             'transposed float32': transposed.astype(np.float32)}.items():
            with self.subTest(name):
                self.assertFalse(values.flags.c_contiguous)
                interp = InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 3, 2, values)
                self._assert_grid_values(interp, grid.ravel())

    def test_numpy_array_of_wrong_size_or_shape_raises(self):
        """An array without nx * ny values, or not flat or shaped (ny, nx), raises ValueError."""
        cases = {
            'wrong size flat': np.ones(5),
            'wrong size 2D': np.ones((3, 3)),
            '(nx, ny) instead of (ny, nx)': np.ones((3, 2)),
            '3D band stack': np.ones((1, 2, 3)),
        }
        for name, values in cases.items():
            with self.subTest(name):
                with self.assertRaises(ValueError):
                    InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 3, 2, values)

    def test_array_that_cannot_convert_keeps_its_error(self):
        """An array numpy can't convert to float raises numpy's own ValueError, not an internal error."""
        with self.assertRaisesRegex(ValueError, 'could not convert'):
            InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 2, 2, np.array(['a', 'b', 'c', 'd']))

    def test_non_iterable_values_raises(self):
        """Values that are neither an array nor an iterable raise TypeError."""
        with self.assertRaises(TypeError):
            InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 2, 2, 4.0)

    def test_mismatched_values_length_raises(self):
        """Test constructing with a values array of the wrong length raises."""
        with self.assertRaises(ValueError):
            InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 2, 2, (1.0, 2.0, 3.0))

    def test_non_positive_grid_size_raises(self):
        """Test constructing with non-positive nx/ny raises."""
        with self.assertRaises(ValueError):
            InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 0, 2, ())

    def test_zero_pixel_size_raises(self):
        """Test constructing with a zero dx/dy raises."""
        with self.assertRaises(ValueError):
            InterpRasterSizeFunction(0.0, 10.0, 0.0, -5.0, 2, 2, self.values)

    def test_instance_kwarg_round_trip(self):
        """Test constructing from an existing instance (used by round-trip wrappers)."""
        wrapped = InterpRasterSizeFunction(instance=self.interp._instance)
        self.assertEqual(str(self.interp), str(wrapped))
        self.assertEqual(self.interp, wrapped)

    def test_equality(self):
        """Test __eq__/__ne__."""
        other = InterpRasterSizeFunction(0.0, 10.0, 5.0, -5.0, 2, 2, self.values)
        self.assertNotEqual(self.interp, other)
        self.assertNotEqual(self.interp, "not an interpolator")

    def test_str(self):
        """Test the string representation."""
        self.assertIn('InterpRasterSizeFunction', str(self.interp))
        self.assertIn('InterpRasterSizeFunction', repr(self.interp))


if __name__ == '__main__':
    unittest.main()
