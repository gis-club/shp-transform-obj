"""建立以 WGS84 锚点为中心的局部 AEQD 投影和固定轴转换。"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from pyproj import CRS, Transformer
from shapely.geometry.base import BaseGeometry
from shapely.ops import transform

from shp2model.domain import GeoAnchor
from shp2model.errors import InputError
from shp2model.geo.crs import crs_identifier


@dataclass(slots=True)
class LocalFrame:
    """封装 source、WGS84 与局部米制系之间的确定性转换。"""

    source_crs: CRS
    local_crs: CRS
    anchor: GeoAnchor
    source_to_wgs84: Transformer
    source_to_local: Transformer
    local_to_wgs84: Transformer

    def geometry_to_local(self, geometry: BaseGeometry) -> BaseGeometry:
        """将 GIS 几何投影到以锚点为原点的 East/North 米制平面。"""

        return transform(self.source_to_local.transform, geometry)

    def geometry_to_wgs84(self, geometry: BaseGeometry) -> BaseGeometry:
        """将输入几何转换为可写入 manifest 的经纬度几何。"""

        return transform(self.source_to_wgs84.transform, geometry)

    def local_point_to_wgs84(self, east: float, north: float) -> tuple[float, float]:
        """把局部点反算为经纬度，用于测试和地理包围盒。"""

        longitude, latitude = self.local_to_wgs84.transform(east, north)
        return float(longitude), float(latitude)


def create_local_frame(
    source_crs: CRS,
    source_bounds: tuple[float, float, float, float],
    anchor_override: tuple[float, float, float] | None = None,
) -> tuple[LocalFrame, dict[str, list[float]]]:
    """从源数据范围建立 WGS84 锚点和局部 AEQD 坐标系。"""

    source_to_wgs84 = Transformer.from_crs(source_crs, "EPSG:4326", always_xy=True)
    try:
        west, south, east, north = source_to_wgs84.transform_bounds(
            *source_bounds, densify_pts=21
        )
    except Exception as error:
        raise InputError("无法把输入范围转换到 WGS84") from error
    if not np.isfinite([west, south, east, north]).all():
        raise InputError("输入 CRS 转换得到非有限 WGS84 范围")
    if anchor_override is None:
        longitude = (west + east) / 2
        latitude = (south + north) / 2
        height = 0.0
    else:
        longitude, latitude, height = anchor_override
    local_proj = (
        f"+proj=aeqd +lat_0={latitude:.15g} +lon_0={longitude:.15g} "
        "+datum=WGS84 +units=m +no_defs +type=crs"
    )
    local_crs = CRS.from_proj4(local_proj)
    source_to_local = Transformer.from_crs(source_crs, local_crs, always_xy=True)
    local_to_wgs84 = Transformer.from_crs(local_crs, "EPSG:4326", always_xy=True)
    anchor = GeoAnchor(float(longitude), float(latitude), float(height), local_proj)
    frame = LocalFrame(
        source_crs,
        local_crs,
        anchor,
        source_to_wgs84,
        source_to_local,
        local_to_wgs84,
    )
    return frame, {
        "min": [float(west), float(south)],
        "max": [float(east), float(north)],
    }


def enu_to_gltf(vertices: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    """固定执行 (E,N,U) → (E,U,-N)，不改变三角拓扑。"""

    result = np.empty_like(vertices, dtype=np.float64)
    result[:, 0] = vertices[:, 0]
    result[:, 1] = vertices[:, 2]
    result[:, 2] = -vertices[:, 1]
    return result


def gltf_to_enu(vertices: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    """测试和验证阶段使用的逆轴转换。"""

    result = np.empty_like(vertices, dtype=np.float64)
    result[:, 0] = vertices[:, 0]
    result[:, 1] = -vertices[:, 2]
    result[:, 2] = vertices[:, 1]
    return result


def source_crs_label(frame: LocalFrame) -> str:
    """供 manifest 统一生成源 CRS 标识。"""

    return crs_identifier(frame.source_crs)

