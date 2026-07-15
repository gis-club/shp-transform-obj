"""锁定凹多边形、孔洞、墙面数量、绕序和网格质量。"""

import numpy as np
import pytest
from shapely.geometry import MultiPolygon, Polygon

from shp2model.domain import FeatureRecord
from shp2model.geometry.extrude import extrude_feature
from shp2model.geometry.normalize import normalize_geometry
from shp2model.geometry.triangulate import triangulate_polygon
from shp2model.geometry.validate import validate_mesh


def _feature(polygon: Polygon, *, height: float = 2.0) -> FeatureRecord:
    return FeatureRecord("fixture", 0, polygon, height, 0.0)


def test_concave_polygon_triangulation_matches_area() -> None:
    polygon = Polygon([(0, 0), (4, 0), (4, 1), (1, 1), (1, 4), (0, 4)])

    surface = triangulate_polygon(polygon)

    areas = []
    for face in surface.triangles:
        areas.append(Polygon(surface.vertices[face]).area)
    assert sum(areas) == pytest.approx(polygon.area)


def test_hole_is_not_covered_and_walls_only_use_boundary() -> None:
    polygon = Polygon(
        [(0, 0), (6, 0), (6, 6), (0, 6)],
        holes=[[(2, 2), (2, 4), (4, 4), (4, 2)]],
    )

    mesh, boundary_edges = extrude_feature(_feature(polygon))
    quality = validate_mesh(mesh)
    wall_triangles = sum(
        item.triangle_count
        for item in mesh.surface_ranges
        if item.surface_type in {"wall", "hole-wall"}
    )

    assert boundary_edges == 8
    assert wall_triangles == boundary_edges * 2
    assert quality.passed, quality.to_dict()


def test_roof_and_base_have_opposite_normals() -> None:
    mesh, _ = extrude_feature(_feature(Polygon([(0, 0), (3, 0), (3, 2), (0, 2)])))
    roof = next(item for item in mesh.surface_ranges if item.surface_type == "roof")
    base = next(item for item in mesh.surface_ranges if item.surface_type == "base")

    roof_normals = mesh.normals[
        roof.triangle_start : roof.triangle_start + roof.triangle_count, 2
    ]
    base_normals = mesh.normals[
        base.triangle_start : base.triangle_start + base.triangle_count, 2
    ]
    assert np.all(roof_normals > 0)
    assert np.all(base_normals < 0)


def test_normalize_expands_multipolygon_and_repairs_bow_tie() -> None:
    multi = MultiPolygon(
        [Polygon([(0, 0), (1, 0), (1, 1), (0, 1)]), Polygon([(2, 0), (3, 0), (3, 1)])]
    )
    parts, repaired, diagnostics = normalize_geometry(
        multi, feature_id="multi", policy="repair", tolerance=1e-9
    )
    bow_tie = Polygon([(0, 0), (2, 2), (0, 2), (2, 0)])
    repaired_parts, was_repaired, repair_diagnostics = normalize_geometry(
        bow_tie, feature_id="bow", policy="repair", tolerance=1e-9
    )

    assert len(parts) == 2
    assert not repaired
    assert not diagnostics
    assert len(repaired_parts) == 2
    assert was_repaired
    assert repair_diagnostics[0].code == "GEOMETRY_REPAIRED"
