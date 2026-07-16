"""通过 GeoPandas/Pyogrio 读取完整 Shapefile 及其属性。"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from pyproj import CRS

from shp2model.errors import GeometryError, InputError
from shp2model.geo.crs import crs_identifier, resolve_source_crs


@dataclass(slots=True)
class ShapefileDataset:
    """读取阶段结果，保持原始几何和字段，不提前解释坐标。"""

    path: Path
    frame: gpd.GeoDataFrame
    source_crs: CRS


def read_shapefile(
    path: Path,
    *,
    source_crs: str | None = None,
    max_features: int = 1_000_000,
) -> ShapefileDataset:
    """校验必要 sidecar 后读取数据，缺 CRS 时拒绝猜测。"""

    _require_components(path)
    try:
        frame = gpd.read_file(path, engine="pyogrio")
    except Exception as error:
        raise InputError(f"读取 Shapefile 失败：{path}") from error
    if len(frame) > max_features:
        raise InputError(f"要素数量 {len(frame)} 超过上限 {max_features}")
    if frame.empty:
        raise InputError("Shapefile 不包含任何要素")
    resolved_crs = resolve_source_crs(frame.crs, source_crs)
    return ShapefileDataset(path, frame, resolved_crs)


def inspect_shapefile(path: Path, *, source_crs: str | None = None) -> dict[str, Any]:
    """返回只读检查摘要，不创建任何模型产物。"""

    dataset = read_shapefile(path, source_crs=source_crs)
    frame = dataset.frame
    geometry_types = frame.geometry.geom_type.value_counts(dropna=False).to_dict()
    numeric_fields = [
        column
        for column in frame.columns
        if column != frame.geometry.name and pd.api.types.is_numeric_dtype(frame[column])
    ]
    invalid = int(sum(not geometry.is_valid for geometry in frame.geometry if geometry is not None))
    empty = int(sum(geometry is None or geometry.is_empty for geometry in frame.geometry))
    return {
        "file": path.name,
        "crs": crs_identifier(dataset.source_crs),
        "encoding": _read_cpg(path),
        "featureCount": len(frame),
        "fields": [
            {"name": column, "dtype": str(frame[column].dtype)}
            for column in frame.columns
            if column != frame.geometry.name
        ],
        "heightFieldCandidates": numeric_fields,
        "geometryTypes": {str(key): int(value) for key, value in geometry_types.items()},
        "invalidGeometries": invalid,
        "emptyGeometries": empty,
        "sourceBounds": {
            "min": [float(frame.total_bounds[0]), float(frame.total_bounds[1])],
            "max": [float(frame.total_bounds[2]), float(frame.total_bounds[3])],
        },
    }


def parse_height(
    row: pd.Series,
    *,
    field: str | None,
    default: float,
    scale: float,
    feature_id: str,
    positive: bool,
) -> float:
    """按字段/默认值语义解析高度，拒绝字符串、NaN、负拉伸和异常大值。"""

    value: Any = default
    if field is not None:
        if field not in row.index:
            raise InputError(f"高度字段不存在：{field}")
        field_value = row[field]
        if not pd.isna(field_value):
            value = field_value
    if isinstance(value, bool) or not isinstance(value, (int, float, np.number)):
        raise GeometryError(f"要素 {feature_id} 的高度不是数值：{value!r}")
    result = float(value) * scale
    if not math.isfinite(result):
        raise GeometryError(f"要素 {feature_id} 的高度不是有限数")
    if positive and result <= 0:
        raise GeometryError(f"要素 {feature_id} 的拉伸高度必须为正数")
    if abs(result) > 100_000:
        raise GeometryError(f"要素 {feature_id} 的高度绝对值超过 100000 米")
    return result


def serializable_properties(row: pd.Series, fields: tuple[str, ...]) -> dict[str, Any]:
    """只复制允许展示且可安全 JSON 序列化的源属性摘要。"""

    selected = fields or tuple(str(name) for name in row.index if name != "geometry")
    properties: dict[str, Any] = {}
    for field in selected:
        if field not in row.index:
            continue
        value = row[field]
        if pd.isna(value):
            properties[field] = None
        elif isinstance(value, np.generic):
            properties[field] = value.item()
        elif isinstance(value, (str, int, float, bool)):
            properties[field] = value
        else:
            properties[field] = str(value)
    return properties


def _require_components(path: Path) -> None:
    """SHP、SHX 与 DBF 缺一不可；PRJ 可由显式 CRS 覆盖。"""

    for suffix in (".shp", ".shx", ".dbf"):
        component = path.with_suffix(suffix)
        if not component.is_file():
            raise InputError(f"Shapefile 缺少必要组件：{component.name}")


def _read_cpg(path: Path) -> str | None:
    """读取可选的 CPG 编码声明，失败时保留未知。"""

    cpg_path = path.with_suffix(".cpg")
    if not cpg_path.is_file():
        return None
    try:
        return cpg_path.read_text(encoding="ascii").strip()
    except UnicodeDecodeError:
        return cpg_path.read_text(encoding="utf-8", errors="replace").strip()

