"""验证 WGS84/投影输入、局部锚点和 glTF 轴映射。"""

import numpy as np
import pytest
from pyproj import CRS

from shp2model.geo.local_frame import create_local_frame, enu_to_gltf, gltf_to_enu


def test_wgs84_anchor_maps_to_local_origin() -> None:
    frame, bounds = create_local_frame(CRS.from_epsg(4326), (106.5, 29.5, 106.6, 29.6))

    east, north = frame.source_to_local.transform(
        frame.anchor.longitude, frame.anchor.latitude
    )

    assert east == pytest.approx(0, abs=1e-8)
    assert north == pytest.approx(0, abs=1e-8)
    assert bounds["min"] == pytest.approx([106.5, 29.5])
    assert bounds["max"] == pytest.approx([106.6, 29.6])


def test_projected_crs_round_trip_preserves_direction() -> None:
    frame, _ = create_local_frame(CRS.from_epsg(3857), (0, 0, 1000, 1000))
    origin = np.asarray(frame.source_to_local.transform(500, 500))
    east = np.asarray(frame.source_to_local.transform(600, 500))
    north = np.asarray(frame.source_to_local.transform(500, 600))

    assert east[0] > origin[0]
    assert north[1] > origin[1]


def test_enu_gltf_axis_mapping_is_invertible() -> None:
    enu = np.asarray([[1.0, 2.0, 3.0], [-4.0, 5.0, 6.0]])

    gltf = enu_to_gltf(enu)

    assert gltf.tolist() == [[1.0, 3.0, -2.0], [-4.0, 6.0, -5.0]]
    np.testing.assert_allclose(gltf_to_enu(gltf), enu)

