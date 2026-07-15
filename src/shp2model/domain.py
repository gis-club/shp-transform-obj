"""定义各处理阶段共享、与文件格式无关的数据对象。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

import numpy as np
import numpy.typing as npt
from shapely.geometry import Polygon

SurfaceType = Literal["roof", "wall", "hole-wall", "base"]
DiagnosticLevel = Literal["info", "warning", "error"]


@dataclass(slots=True, frozen=True)
class GeoAnchor:
    """WGS84 地理锚点以及对应局部投影的公开参数。"""

    longitude: float
    latitude: float
    height: float
    local_crs: str


@dataclass(slots=True)
class Diagnostic:
    """可在报告和 Web 查看器之间传递的结构化诊断。"""

    level: DiagnosticLevel
    stage: str
    code: str
    message: str
    feature_id: str | None = None
    target: dict[str, Any] | None = None

    def to_dict(self) -> dict[str, Any]:
        """转换为稳定的 JSON 字段命名。"""

        return {
            "level": self.level,
            "stage": self.stage,
            "code": self.code,
            "message": self.message,
            "featureId": self.feature_id,
            "target": self.target,
        }


@dataclass(slots=True)
class FeatureRecord:
    """已投影到局部米制坐标的单个多边形部件。"""

    feature_id: str
    part_index: int
    polygon: Polygon
    height: float
    base_height: float
    properties: dict[str, Any] = field(default_factory=dict)
    repaired: bool = False
    diagnostic_ids: list[int] = field(default_factory=list)


@dataclass(slots=True)
class TriangulatedSurface:
    """带孔二维多边形的顶点、三角形和规范化边界环。"""

    vertices: npt.NDArray[np.float64]
    triangles: npt.NDArray[np.int64]
    rings: tuple[npt.NDArray[np.float64], ...]
    polygon_area: float


@dataclass(slots=True)
class SurfaceRange:
    """统一网格中一个可拾取表面的连续三角形区间。"""

    feature_id: str
    part_index: int
    surface_type: SurfaceType
    primitive: int
    primitive_name: str
    triangle_start: int
    triangle_count: int
    vertex_start: int
    vertex_count: int
    area: float
    bounds: dict[str, list[float]]
    height: float
    base_height: float
    properties: dict[str, Any] = field(default_factory=dict)
    diagnostic_ids: list[int] = field(default_factory=list)


@dataclass(slots=True)
class MeshData:
    """OBJ 与 GLB 共用的最终 ENU Z-up 顶点和拓扑。"""

    vertices: npt.NDArray[np.float64]
    faces: npt.NDArray[np.int64]
    normals: npt.NDArray[np.float64]
    surface_ranges: list[SurfaceRange]

    @classmethod
    def empty(cls) -> MeshData:
        """创建形状稳定的空缓冲区，便于增量合并。"""

        return cls(
            vertices=np.empty((0, 3), dtype=np.float64),
            faces=np.empty((0, 3), dtype=np.int64),
            normals=np.empty((0, 3), dtype=np.float64),
            surface_ranges=[],
        )


@dataclass(slots=True)
class ConversionStats:
    """转换各阶段累积的可审计统计。"""

    features_read: int = 0
    polygon_parts: int = 0
    repaired: int = 0
    skipped: int = 0
    vertices: int = 0
    triangles: int = 0
    boundary_edges: int = 0

    def to_dict(self) -> dict[str, int]:
        """输出协议使用 camelCase，避免导出模块重复映射。"""

        return {
            "featuresRead": self.features_read,
            "polygonParts": self.polygon_parts,
            "repaired": self.repaired,
            "skipped": self.skipped,
            "vertices": self.vertices,
            "triangles": self.triangles,
            "boundaryEdges": self.boundary_edges,
        }

