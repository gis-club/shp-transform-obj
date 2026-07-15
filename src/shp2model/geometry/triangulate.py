"""使用 Mapbox Earcut 对凹多边形和多孔洞进行受约束三角剖分。"""

from __future__ import annotations

import mapbox_earcut
import numpy as np
import numpy.typing as npt
from shapely.geometry import Polygon
from shapely.ops import unary_union

from shp2model.domain import TriangulatedSurface
from shp2model.errors import GeometryError


def triangulate_polygon(
    polygon: Polygon,
    *,
    area_abs_tolerance: float = 1e-7,
    area_rel_tolerance: float = 1e-7,
) -> TriangulatedSurface:
    """剖分规范化 Polygon，并验证覆盖、面积和索引不变量。"""

    rings = _extract_rings(polygon)
    vertices = np.vstack(rings).astype(np.float64, copy=False)
    ring_ends = np.cumsum([len(ring) for ring in rings], dtype=np.uint32)
    raw_indices = mapbox_earcut.triangulate_float64(vertices, ring_ends)
    if len(raw_indices) == 0 or len(raw_indices) % 3:
        raise GeometryError("Earcut 未返回有效的三角形索引")
    triangles = np.asarray(raw_indices, dtype=np.int64).reshape((-1, 3))
    _orient_triangles_counterclockwise(vertices, triangles)
    _validate_triangulation(
        polygon,
        vertices,
        triangles,
        area_abs_tolerance=area_abs_tolerance,
        area_rel_tolerance=area_rel_tolerance,
    )
    return TriangulatedSurface(vertices, triangles, rings, float(polygon.area))


def _extract_rings(polygon: Polygon) -> tuple[npt.NDArray[np.float64], ...]:
    """按 exterior + holes 顺序生成 Earcut 的显式 rings 输入。"""

    exterior = np.asarray(polygon.exterior.coords[:-1], dtype=np.float64)[:, :2]
    holes = tuple(
        np.asarray(interior.coords[:-1], dtype=np.float64)[:, :2]
        for interior in polygon.interiors
    )
    return (exterior, *holes)


def _orient_triangles_counterclockwise(
    vertices: npt.NDArray[np.float64], triangles: npt.NDArray[np.int64]
) -> None:
    """把顶面三角形统一为从 +Z 观察时逆时针。"""

    for triangle in triangles:
        a, b, c = vertices[triangle]
        cross_z = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if cross_z < 0:
            triangle[1], triangle[2] = triangle[2], triangle[1]


def _validate_triangulation(
    polygon: Polygon,
    vertices: npt.NDArray[np.float64],
    triangles: npt.NDArray[np.int64],
    *,
    area_abs_tolerance: float,
    area_rel_tolerance: float,
) -> None:
    """防止越界、退化、跨孔洞、漏面或重叠三角形进入三维阶段。"""

    if triangles.min() < 0 or triangles.max() >= len(vertices):
        raise GeometryError("三角剖分索引超出顶点缓冲区")
    triangle_polygons: list[Polygon] = []
    for indices in triangles:
        if len(set(int(index) for index in indices)) != 3:
            raise GeometryError("三角剖分包含重复顶点索引")
        triangle = Polygon(vertices[indices])
        if triangle.area <= area_abs_tolerance:
            raise GeometryError("三角剖分包含零面积或近零面积三角形")
        if not polygon.covers(triangle.representative_point()):
            raise GeometryError("三角形覆盖了多边形外部或孔洞")
        triangle_polygons.append(triangle)
    area_sum = sum(triangle.area for triangle in triangle_polygons)
    tolerance = max(area_abs_tolerance, polygon.area * area_rel_tolerance)
    if abs(area_sum - polygon.area) > tolerance:
        raise GeometryError(
            f"三角形面积和与多边形不一致：polygon={polygon.area}, triangles={area_sum}"
        )
    union_area = unary_union(triangle_polygons).area
    if abs(union_area - area_sum) > tolerance:
        raise GeometryError("三角形之间存在面积重叠")
    if abs(union_area - polygon.area) > tolerance:
        raise GeometryError("三角剖分未完整覆盖多边形")
