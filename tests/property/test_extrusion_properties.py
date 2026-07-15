"""使用性质测试验证方向和平移不改变拉伸拓扑语义。"""

import pytest
from hypothesis import given
from hypothesis import strategies as st
from shapely.geometry import Polygon

from shp2model.domain import FeatureRecord
from shp2model.geometry.extrude import extrude_feature
from shp2model.geometry.normalize import normalize_geometry
from shp2model.geometry.validate import validate_mesh


@given(
    width=st.floats(min_value=0.1, max_value=1000, allow_nan=False, allow_infinity=False),
    depth=st.floats(min_value=0.1, max_value=1000, allow_nan=False, allow_infinity=False),
    height=st.floats(min_value=0.1, max_value=500, allow_nan=False, allow_infinity=False),
    east=st.floats(min_value=-10000, max_value=10000, allow_nan=False, allow_infinity=False),
    north=st.floats(min_value=-10000, max_value=10000, allow_nan=False, allow_infinity=False),
)
def test_rectangle_translation_and_input_winding_preserve_quality(
    width: float, depth: float, height: float, east: float, north: float
) -> None:
    clockwise = Polygon(
        [(east, north), (east, north + depth), (east + width, north + depth), (east + width, north)]
    )
    parts, _, _ = normalize_geometry(
        clockwise, feature_id="property", policy="strict", tolerance=1e-10
    )
    mesh, boundary_edges = extrude_feature(FeatureRecord("property", 0, parts[0], height, 0))
    report = validate_mesh(mesh)

    assert boundary_edges == 4
    assert report.passed
    assert report.signed_volume == pytest.approx(width * depth * height, rel=1e-6, abs=1e-6)
