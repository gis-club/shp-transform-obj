"""执行发布前必须通过的网格质量门禁。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt
import trimesh

from shp2model.domain import MeshData
from shp2model.errors import GeometryError


@dataclass(slots=True)
class MeshQualityReport:
    """网格验证结果，字段同时供 report.json 和 Web 页面使用。"""

    passed: bool
    finite_vertices: bool
    index_errors: int
    degenerate_triangles: int
    duplicate_faces: int
    normal_errors: int
    watertight: bool
    winding_consistent: bool
    signed_volume: float
    non_manifold_edges: int

    def to_dict(self) -> dict[str, Any]:
        """输出稳定的 camelCase 协议。"""

        return {
            "passed": self.passed,
            "finiteVertices": self.finite_vertices,
            "indexErrors": self.index_errors,
            "degenerateTriangles": self.degenerate_triangles,
            "duplicateFaces": self.duplicate_faces,
            "normalErrors": self.normal_errors,
            "watertight": self.watertight,
            "windingConsistent": self.winding_consistent,
            "signedVolume": self.signed_volume,
            "nonManifoldEdges": self.non_manifold_edges,
        }


def validate_mesh(
    mesh: MeshData,
    *,
    require_watertight: bool = True,
    area_tolerance: float = 1e-12,
) -> MeshQualityReport:
    """验证数值、索引、面积、重复面、法向、流形和体积。"""

    finite_vertices = bool(len(mesh.vertices)) and bool(np.isfinite(mesh.vertices).all())
    if len(mesh.faces):
        invalid_indices = np.logical_or(mesh.faces < 0, mesh.faces >= len(mesh.vertices))
        index_errors = int(np.count_nonzero(invalid_indices))
    else:
        index_errors = 1
    if not finite_vertices or index_errors:
        return MeshQualityReport(
            False, finite_vertices, index_errors, 0, 0, 0, False, False, 0.0, 0
        )

    areas = _triangle_areas(mesh.vertices, mesh.faces)
    degenerate = int(np.count_nonzero(areas <= area_tolerance))
    duplicate_faces = _count_duplicate_faces(mesh.vertices, mesh.faces)
    normal_errors = _count_normal_errors(mesh)

    topology = trimesh.Trimesh(vertices=mesh.vertices.copy(), faces=mesh.faces.copy(), process=True)
    watertight = bool(topology.is_watertight)
    winding_consistent = bool(topology.is_winding_consistent)
    volume = float(topology.volume)
    non_manifold = _count_non_manifold_edges(topology.faces)
    passed = (
        degenerate == 0
        and duplicate_faces == 0
        and normal_errors == 0
        and winding_consistent
        and volume > 0
        and (watertight or not require_watertight)
        and (non_manifold == 0 or not require_watertight)
    )
    return MeshQualityReport(
        passed,
        finite_vertices,
        index_errors,
        degenerate,
        duplicate_faces,
        normal_errors,
        watertight,
        winding_consistent,
        volume,
        non_manifold,
    )


def require_valid_mesh(mesh: MeshData, *, require_watertight: bool = True) -> MeshQualityReport:
    """把质量报告转为流水线失败边界。"""

    report = validate_mesh(mesh, require_watertight=require_watertight)
    if not report.passed:
        raise GeometryError(f"网格质量门禁失败：{report.to_dict()}")
    return report


def _triangle_areas(
    vertices: npt.NDArray[np.float64], faces: npt.NDArray[np.int64]
) -> npt.NDArray[np.float64]:
    """计算三角形面积，供退化面统计。"""

    vectors_a = vertices[faces[:, 1]] - vertices[faces[:, 0]]
    vectors_b = vertices[faces[:, 2]] - vertices[faces[:, 0]]
    return np.asarray(np.linalg.norm(np.cross(vectors_a, vectors_b), axis=1) * 0.5)


def _count_duplicate_faces(
    vertices: npt.NDArray[np.float64], faces: npt.NDArray[np.int64]
) -> int:
    """按坐标而不是顶点索引识别跨表面块的重复共面三角形。"""

    rounded = np.round(vertices, decimals=9)
    keys = [
        tuple(sorted(tuple(float(value) for value in rounded[index]) for index in face))
        for face in faces
    ]
    return len(keys) - len(set(keys))


def _count_normal_errors(mesh: MeshData) -> int:
    """根据 surface range 检查顶面、底面和墙面的预期方向。"""

    errors = 0
    for surface in mesh.surface_ranges:
        normals = mesh.normals[
            surface.triangle_start : surface.triangle_start + surface.triangle_count
        ]
        if surface.surface_type == "roof":
            errors += int(np.count_nonzero(normals[:, 2] <= 0.999999))
        elif surface.surface_type == "base":
            errors += int(np.count_nonzero(normals[:, 2] >= -0.999999))
        else:
            errors += int(np.count_nonzero(np.abs(normals[:, 2]) > 1e-9))
    return errors


def _count_non_manifold_edges(faces: npt.NDArray[np.int64]) -> int:
    """统计焊接拓扑中不恰好连接两个三角形的边。"""

    counts: dict[tuple[int, int], int] = {}
    for face in faces:
        for first, second in ((face[0], face[1]), (face[1], face[2]), (face[2], face[0])):
            first_index, second_index = int(first), int(second)
            edge = (min(first_index, second_index), max(first_index, second_index))
            counts[edge] = counts.get(edge, 0) + 1
    return sum(1 for count in counts.values() if count != 2)
