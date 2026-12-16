//------------------------------------------------------------------------------
/// \file
/// \brief
/// \copyright (C) Copyright Aquaveo 2018. Distributed under FreeBSD License
/// (See accompanying file LICENSE or https://aqaveo.com/bsd/license.txt)
//------------------------------------------------------------------------------

//----- Included files ---------------------------------------------------------
#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <boost/shared_ptr.hpp>
#include <xmscore/misc/boost_defines.h>
#include <xmscore/python/misc/PyUtils.h>
#include <xmsinterp/interpolate/InterpBase.h>
#include <xmsmesher/meshing/InterpRasterSizeFunction.h>
#include <xmsmesher/python/meshing/meshing_py.h>

//----- Namespace declaration --------------------------------------------------
namespace py = pybind11;

//----- Internal functions -----------------------------------------------------
namespace
{
//------------------------------------------------------------------------------
/// \brief Copies raster size values into one VecFlt, in row-major order.
///
/// A NumPy array must be flat or shaped (a_ny, a_nx). A C-contiguous native
/// float64 or float32 array is read straight from its buffer; any other array
/// (strided, Fortran order, byte-swapped, another type) goes through one
/// float32 C-order copy first. Anything else is read as a Python iterable.
/// \param[in] a_values: NumPy array or iterable of size values.
/// \param[in] a_nx: Number of raster columns.
/// \param[in] a_ny: Number of raster rows.
/// \return The values, in row-major order.
//------------------------------------------------------------------------------
xms::VecFlt iVecFltFromValues(const py::object& a_values, int a_nx, int a_ny)
{
  using DoubleArray = py::array_t<double, py::array::c_style | py::array::forcecast>;
  using FloatArray = py::array_t<float, py::array::c_style | py::array::forcecast>;
  if (py::isinstance<py::array>(a_values))
  {
    py::array array = a_values.cast<py::array>();
    bool flat = array.ndim() == 1;
    bool rowsByColumns = array.ndim() == 2 && array.shape(0) == a_ny && array.shape(1) == a_nx;
    if (!flat && !rowsByColumns)
      throw py::value_error("InterpRasterSizeFunction: a values array must be flat or shaped (ny, nx).");
    if (py::isinstance<py::array_t<double, py::array::c_style>>(array))
    {
      // Already C-contiguous native float64, so this wraps the same buffer without copying.
      DoubleArray doubles(array);
      const double* data = doubles.data();
      xms::VecFlt values(static_cast<size_t>(doubles.size()));
      for (size_t i = 0; i < values.size(); ++i)
        values[i] = static_cast<float>(data[i]);
      return values;
    }
    // Wraps a C-contiguous native float32 array as is; otherwise makes one float32 copy.
    // The constructor, unlike ensure(), keeps the Python error when conversion fails.
    FloatArray floats(array);
    return xms::VecFlt(floats.data(), floats.data() + floats.size());
  }
  if (!py::isinstance<py::iterable>(a_values))
    throw py::type_error("InterpRasterSizeFunction: values must be a NumPy array or an iterable.");
  return std::move(*xms::VecFltFromPyIter(a_values.cast<py::iterable>()));
} // iVecFltFromValues
} // namespace

//----- Python Interface -------------------------------------------------------
PYBIND11_DECLARE_HOLDER_TYPE(T, boost::shared_ptr<T>);

void initInterpRasterSizeFunction(py::module& m)
{
  // xms::InterpBase's py::class_ is registered in the separate _xmsinterp extension module.
  // Force it to load first so pybind11 has the base type registered before we declare a
  // derived class here, regardless of which xms.mesher submodule Python imports first.
  py::module::import("xms.interp.interpolate");

  py::class_<xms::InterpRasterSizeFunction, xms::InterpBase,
    boost::shared_ptr<xms::InterpRasterSizeFunction>>
    iRsf(m, "InterpRasterSizeFunction");

  iRsf.def(
    py::init([](double x0, double y0, double dx, double dy,
                int nx, int ny, py::object values, float nodata) {
      return xms::InterpRasterSizeFunction::New(x0, y0, dx, dy, nx, ny,
                                                iVecFltFromValues(values, nx, ny), nodata);
    }),
    py::arg("x0"), py::arg("y0"),
    py::arg("dx"), py::arg("dy"),
    py::arg("nx"), py::arg("ny"),
    py::arg("values"),
    py::arg("nodata") = -1.0e38f);

  iRsf.def(
    "InterpToPt",
    [](xms::InterpRasterSizeFunction& self, py::tuple pt) -> float {
      xms::Pt3d point = xms::Pt3dFromPyIter(pt);
      return self.InterpToPt(point);
    },
    py::arg("pt"));

  iRsf.def(
    "InterpToPts",
    [](xms::InterpRasterSizeFunction& self, py::iterable pts) -> py::iterable {
      boost::shared_ptr<xms::VecPt3d> vec_pts = xms::VecPt3dFromPyIter(pts);
      boost::shared_ptr<xms::VecFlt> vec_scalars(new xms::VecFlt());
      self.InterpToPts(*vec_pts, *vec_scalars);
      return xms::PyIterFromVecFlt(*vec_scalars, py::isinstance<py::array>(pts));
    },
    py::arg("pts"));

  iRsf.def("SetTrunc", &xms::InterpRasterSizeFunction::SetTrunc,
    py::arg("smax"), py::arg("smin"));

  iRsf.def_property_readonly("GetPts", [](xms::InterpRasterSizeFunction& self) -> py::iterable {
    BSHP<xms::VecPt3d> pts = self.GetPts();
    return xms::PyIterFromVecPt3d(*pts);
  });
  iRsf.def_property_readonly("GetTris", [](xms::InterpRasterSizeFunction& self) -> py::iterable {
    BSHP<xms::VecInt> tris = self.GetTris();
    return xms::PyIterFromVecInt(*tris);
  });
  iRsf.def("GetScalars", &xms::InterpRasterSizeFunction::GetScalars);
  iRsf.def("GetPtActivity", &xms::InterpRasterSizeFunction::GetPtActivity);
  iRsf.def("GetTriActivity", &xms::InterpRasterSizeFunction::GetTriActivity);

  iRsf.def_property_readonly("GetTruncateInterpolatedValues",
    &xms::InterpRasterSizeFunction::GetTruncateInterpolatedValues);
  iRsf.def_property_readonly("GetTruncMin", &xms::InterpRasterSizeFunction::GetTruncMin);
  iRsf.def_property_readonly("GetTruncMax", &xms::InterpRasterSizeFunction::GetTruncMax);

  iRsf.def("__str__", &xms::InterpRasterSizeFunction::ToString);
}
