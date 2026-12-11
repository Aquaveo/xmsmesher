"""Test InterpLinear_py.cpp."""
import unittest

from xms import mesher

from xms.mesher.meshing import PolyInput
from xms.mesher.meshing import RefinePoint


class TestMeshApi(unittest.TestCase):
    """Tests for the xmsmesher api."""
    def test_generate_mesh_api(self):
        """Test generating a mesh using the api."""
        outside_polygon = [
            (0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0),
            (3, 1, 0), (3, 2, 0), (3, 3, 0),
            (2, 3, 0), (1, 3, 0), (0, 3, 0),
            (0, 2, 0), (0, 1, 0), (0, 0, 0),
        ]
        polygon_input = PolyInput(outside_polygon=outside_polygon)
        xm_grid = mesher.generate_mesh(polygon_inputs=[polygon_input])
        self.assertEqual(20, xm_grid.cell_count)
        self.assertEqual(100, len(xm_grid.cellstream))
        self.assertEqual(((0, 0, 0), (3, 3, 0)), xm_grid.extents)

    def test_generate_mesh_api_with_refine(self):
        """Test generating a mesh with a refine point using the api."""
        outside_polygon = [
            (0, 0, 0), (1, 0, 0), (2, 0, 0), (3, 0, 0),
            (3, 1, 0), (3, 2, 0), (3, 3, 0),
            (2, 3, 0), (1, 3, 0), (0, 3, 0),
            (0, 2, 0), (0, 1, 0), (0, 0, 0),
        ]
        refine_point = RefinePoint((1.5, 1.5, 0), size=0.25)
        polygon_input = PolyInput(outside_polygon=outside_polygon)
        xm_grid = mesher.generate_mesh(polygon_inputs=[polygon_input], refine_points=[refine_point])
        self.assertEqual(50, xm_grid.cell_count)
        self.assertEqual(250, len(xm_grid.cellstream))
        self.assertEqual(((0, 0, 0), (3, 3, 0)), xm_grid.extents)

    def test_fix_point_connections_leaves_hole_empty(self):
        """Fixing point connections must not mesh the hole or the convex hull (Mantis 16380).

        For this polygon the point connection fixer removes as many points as it adds, which used to leave its
        untrimmed triangulation in the mesh.
        """
        outside_polygon = [
            (9.83, -5.7, 0.0), (6.05, -9.39, 0.0), (4.17, -8.94, 0.0), (-2.85, -9.11, 0.0), (-4.23, -10.42, 0.0),
            (-5.53, -9.67, 0.0), (-6.39, -9.88, 0.0), (-4.37, 10.78, 0.0), (3.13, 7.63, 0.0), (3.88, 7.19, 0.0),
        ]
        hole = [(2.34, 2.87, 0.0), (-1.31, 3.21, 0.0), (-1.99, 1.18, 0.0), (-1.69, -0.11, 0.0), (2.41, 1.04, 0.0)]
        polygon_input = PolyInput(outside_polygon=outside_polygon, inside_polygons=[hole], bias=0.1,
                                  remove_internal_four_triangle_points=True, fix_point_connections=True)

        xm_grid = mesher.generate_mesh(polygon_inputs=[polygon_input])

        def area(points):
            return abs(sum(x0 * y1 - x1 * y0 for (x0, y0, _), (x1, y1, _) in zip(points, points[1:] + points[:1]))) / 2

        def inside(x, y, ring):
            crossings = 0
            for (x0, y0, _), (x1, y1, _) in zip(ring, ring[1:] + ring[:1]):
                if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                    crossings += 1
            return crossings % 2 == 1

        locations = xm_grid.locations
        cells = [[locations[i] for i in xm_grid.get_cell_points(c)] for c in range(xm_grid.cell_count)]
        mesh_area = sum(area(list(cell)) for cell in cells)
        cells_in_hole = [c for c, cell in enumerate(cells)
                         if inside(sum(p[0] for p in cell) / len(cell), sum(p[1] for p in cell) / len(cell), hole)]
        self.assertEqual([], cells_in_hole)
        self.assertAlmostEqual(area(outside_polygon) - area(hole), mesh_area, places=6)

    def test_generate_mesh_api_assert(self):
        """Ensure we get expected exception with bad input."""
        outside_polygon = []
        polygon_input = PolyInput(outside_polygon=outside_polygon)

        runtime_error = "---Error: Outer polygon index 0 is empty."
        with self.assertRaises(RuntimeError) as context:
            _ = mesher.generate_mesh(polygon_inputs=[polygon_input])
        err = context.exception

        self.assertIn(runtime_error, str(err))
