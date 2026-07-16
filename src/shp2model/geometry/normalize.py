"""清洗多边形环、统一方向，并按策略修复无效几何。"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
from shapely import make_valid
from shapely.geometry import GeometryCollection, MultiPolygon, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient

from shp2model.config import InvalidGeometryPolicy
from shp2model.domain import Diagnostic
from shp2model.errors import GeometryError


def normalize_geometry(
    geometry: BaseGeometry | None,
    *,
    feature_id: str,
    policy: InvalidGeometryPolicy,
    tolerance: float,
) -> tuple[list[Polygon], bool, list[Diagnostic]]:
    """把任意面状输入展开为方向稳定的 Polygon 列表。"""

    diagnostics: list[Diagnostic] = []
    if geometry is None or geometry.is_empty:
        diagnostics.append(
            Diagnostic("warning", "normalize", "EMPTY_GEOMETRY", "要素几何为空", feature_id)
        )
        return [], False, diagnostics

    repaired = False
    candidate = geometry
    if not candidate.is_valid:
        if policy == "strict":
            raise GeometryError(f"要素 {feature_id} 的几何无效：strict 策略拒绝修复")
        if policy == "skip":
            diagnostics.append(
                Diagnostic(
                    "warning",
                    "normalize",
                    "INVALID_GEOMETRY_SKIPPED",
                    "无效几何已按 skip 策略跳过",
                    feature_id,
                )
            )
            return [], False, diagnostics
        candidate = make_valid(candidate)
        repaired = True
        diagnostics.append(
            Diagnostic(
                "warning",
                "normalize",
                "GEOMETRY_REPAIRED",
                "使用 GEOS make_valid 修复了无效几何",
                feature_id,
            )
        )

    polygons: list[Polygon] = []
    for polygon in _polygonal_parts(candidate):
        cleaned = _clean_polygon(polygon, tolerance)
        if cleaned is None:
            diagnostics.append(
                Diagnostic(
                    "warning",
                    "normalize",
                    "DEGENERATE_PART_SKIPPED",
                    "多边形部件清洗后不足三个非退化点",
                    feature_id,
                )
            )
            continue
        if not cleaned.is_valid:
            if policy != "repair":
                raise GeometryError(f"要素 {feature_id} 清洗后仍为无效多边形")
            repaired = True
            repaired_geometry = make_valid(cleaned)
            for repaired_part in _polygonal_parts(repaired_geometry):
                normalized = _clean_polygon(repaired_part, tolerance)
                if normalized is not None and normalized.is_valid:
                    polygons.append(normalized)
            continue
        polygons.append(cleaned)

    if not polygons:
        diagnostics.append(
            Diagnostic(
                "warning",
                "normalize",
                "NO_POLYGONAL_PART",
                "要素未产生可建模的面状部件",
                feature_id,
            )
        )
    return polygons, repaired, diagnostics


def _polygonal_parts(geometry: BaseGeometry) -> Iterable[Polygon]:
    """递归提取修复结果中的 Polygon，显式忽略线和点。"""

    if isinstance(geometry, Polygon):
        yield geometry
    elif isinstance(geometry, (MultiPolygon, GeometryCollection)):
        for child in geometry.geoms:
            yield from _polygonal_parts(child)


def _clean_polygon(polygon: Polygon, tolerance: float) -> Polygon | None:
    """只移除闭合重复点与零长度边，不主动简化共线边界。"""

    exterior = _clean_ring(polygon.exterior.coords, tolerance)
    if exterior is None:
        return None
    holes = []
    for interior in polygon.interiors:
        ring = _clean_ring(interior.coords, tolerance)
        if ring is not None:
            holes.append(ring)
    normalized = orient(Polygon(exterior, holes), sign=1.0)
    if normalized.area <= tolerance * tolerance:
        return None
    return normalized


def _clean_ring(
    coordinates: Iterable[tuple[float, float] | tuple[float, float, float]],
    tolerance: float,
) -> list[tuple[float, float]] | None:
    """将显式闭合环转换为隐式闭合的二维坐标序列。"""

    cleaned: list[tuple[float, float]] = []
    for coordinate in coordinates:
        point = (float(coordinate[0]), float(coordinate[1]))
        if cleaned and np.linalg.norm(np.asarray(point) - np.asarray(cleaned[-1])) <= tolerance:
            continue
        cleaned.append(point)
    if len(cleaned) > 1 and (
        np.linalg.norm(np.asarray(cleaned[0]) - np.asarray(cleaned[-1])) <= tolerance
    ):
        cleaned.pop()
    if len(cleaned) < 3:
        return None
    # 用鞋带面积拒绝全部共线的环，但保留合法环内的共线点。
    values = np.asarray(cleaned, dtype=np.float64)
    signed_twice_area = np.sum(
        values[:, 0] * np.roll(values[:, 1], -1)
        - values[:, 1] * np.roll(values[:, 0], -1)
    )
    if abs(float(signed_twice_area)) <= tolerance * tolerance * 2:
        return None
    return cleaned
