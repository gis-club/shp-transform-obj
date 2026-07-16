"""解析输入 CRS，并为缺失或冲突的坐标定义提供明确失败边界。"""

from __future__ import annotations

from typing import Any

from pyproj import CRS
from pyproj.exceptions import CRSError

from shp2model.errors import InputError


def resolve_source_crs(dataset_crs: Any, override: str | None = None) -> CRS:
    """优先使用显式覆盖，否则要求数据集自身包含有效 CRS。"""

    candidate = override if override is not None else dataset_crs
    if candidate is None:
        raise InputError("Shapefile 缺少 CRS；请提供 .prj 或 --source-crs")
    try:
        return CRS.from_user_input(candidate)
    except CRSError as error:
        raise InputError(f"无法解析输入 CRS：{candidate}") from error


def crs_identifier(crs: CRS) -> str:
    """优先输出 EPSG，无法归一化时保留完整 WKT。"""

    authority = crs.to_authority()
    if authority:
        return f"{authority[0]}:{authority[1]}"
    return crs.to_wkt()

