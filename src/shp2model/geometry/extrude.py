"""把已剖分表面拉伸为顶面、底面和仅来自边界的墙面。"""

from __future__ import annotations

from collections.abc import Iterable

import numpy as np
import numpy.typing as npt

from shp2model.domain import FeatureRecord, MeshData, SurfaceRange, SurfaceType
from shp2model.geometry.triangulate import triangulate_polygon

FloatArray = npt.NDArray[np.float64]
IntArray = npt.NDArray[np.int64]


def extrude_feature(
    feature: FeatureRecord,
    *,
    include_base: bool = True,
    area_abs_tolerance: float = 1e-7,
    area_rel_tolerance: float = 1e-7,
) -> tuple[MeshData, int]:
    """拉伸一个 Polygon 部件，并返回边界边数量用于统计门禁。"""

    surface = triangulate_polygon(
        feature.polygon,
        area_abs_tolerance=area_abs_tolerance,
        area_rel_tolerance=area_rel_tolerance,
    )
    blocks: list[tuple[FloatArray, IntArray, SurfaceType, float]] = []
    top_height = feature.base_height + feature.height

    roof_vertices = _with_height(surface.vertices, top_height)
    blocks.append((roof_vertices, surface.triangles.copy(), "roof", surface.polygon_area))

    if include_base:
        base_vertices = _with_height(surface.vertices, feature.base_height)
        blocks.append(
            (base_vertices, surface.triangles[:, ::-1].copy(), "base", surface.polygon_area)
        )

    exterior_walls, exterior_faces, exterior_area = _wall_block(
        [surface.rings[0]], feature.base_height, top_height
    )
    blocks.append((exterior_walls, exterior_faces, "wall", exterior_area))
    if len(surface.rings) > 1:
        hole_walls, hole_faces, hole_area = _wall_block(
            surface.rings[1:], feature.base_height, top_height
        )
        blocks.append((hole_walls, hole_faces, "hole-wall", hole_area))

    mesh = _assemble_blocks(feature, blocks)
    boundary_edges = sum(len(ring) for ring in surface.rings)
    return mesh, boundary_edges


def merge_meshes(meshes: Iterable[MeshData]) -> MeshData:
    """按输入顺序合并 mesh，并重写全局顶点/三角形/primitive 区间。"""

    vertices: list[FloatArray] = []
    faces: list[IntArray] = []
    normals: list[FloatArray] = []
    ranges: list[SurfaceRange] = []
    vertex_offset = 0
    triangle_offset = 0
    primitive_offset = 0
    for mesh in meshes:
        vertices.append(mesh.vertices)
        faces.append(mesh.faces + vertex_offset)
        normals.append(mesh.normals)
        for surface_range in mesh.surface_ranges:
            surface_range.vertex_start += vertex_offset
            surface_range.triangle_start += triangle_offset
            surface_range.primitive += primitive_offset
            ranges.append(surface_range)
        vertex_offset += len(mesh.vertices)
        triangle_offset += len(mesh.faces)
        primitive_offset += len(mesh.surface_ranges)
    if not vertices:
        return MeshData.empty()
    return MeshData(
        np.vstack(vertices),
        np.vstack(faces),
        np.vstack(normals),
        ranges,
    )


def _with_height(vertices: FloatArray, height: float) -> FloatArray:
    """把二维局部 EN 坐标提升到 ENU Z-up。"""

    return np.column_stack((vertices, np.full(len(vertices), height, dtype=np.float64)))


def _wall_block(
    rings: Iterable[FloatArray], base_height: float, top_height: float
) -> tuple[FloatArray, IntArray, float]:
    """每条边使用四个独立顶点，确保相邻墙角保持硬边法线。"""

    vertices: list[list[float]] = []
    faces: list[list[int]] = []
    wall_area = 0.0
    for ring in rings:
        for index, point_a in enumerate(ring):
            point_b = ring[(index + 1) % len(ring)]
            offset = len(vertices)
            vertices.extend(
                [
                    [point_a[0], point_a[1], base_height],
                    [point_b[0], point_b[1], base_height],
                    [point_b[0], point_b[1], top_height],
                    [point_a[0], point_a[1], top_height],
                ]
            )
            faces.extend([[offset, offset + 1, offset + 2], [offset, offset + 2, offset + 3]])
            wall_area += float(np.linalg.norm(point_b - point_a)) * (top_height - base_height)
    return (
        np.asarray(vertices, dtype=np.float64).reshape((-1, 3)),
        np.asarray(faces, dtype=np.int64).reshape((-1, 3)),
        wall_area,
    )


def _assemble_blocks(
    feature: FeatureRecord,
    blocks: list[tuple[FloatArray, IntArray, SurfaceType, float]],
) -> MeshData:
    """把表面块组装为一个部件网格，同时记录结构查看器索引。"""

    all_vertices: list[FloatArray] = []
    all_faces: list[IntArray] = []
    all_normals: list[FloatArray] = []
    ranges: list[SurfaceRange] = []
    vertex_offset = 0
    triangle_offset = 0
    for primitive, (vertices, faces, surface_type, area) in enumerate(blocks):
        shifted_faces = faces + vertex_offset
        normals = _face_normals(vertices, faces)
        primitive_name = _primitive_name(feature, surface_type)
        ranges.append(
            SurfaceRange(
                feature_id=feature.feature_id,
                part_index=feature.part_index,
                surface_type=surface_type,
                primitive=primitive,
                primitive_name=primitive_name,
                triangle_start=triangle_offset,
                triangle_count=len(faces),
                vertex_start=vertex_offset,
                vertex_count=len(vertices),
                area=area,
                bounds=_bounds(vertices),
                height=feature.height,
                base_height=feature.base_height,
                properties=feature.properties,
                diagnostic_ids=feature.diagnostic_ids.copy(),
            )
        )
        all_vertices.append(vertices)
        all_faces.append(shifted_faces)
        all_normals.append(normals)
        vertex_offset += len(vertices)
        triangle_offset += len(faces)
    return MeshData(
        np.vstack(all_vertices),
        np.vstack(all_faces),
        np.vstack(all_normals),
        ranges,
    )


def _face_normals(vertices: FloatArray, faces: IntArray) -> FloatArray:
    """直接从最终顶点和绕序计算单位面法线。"""

    first = vertices[faces[:, 0]]
    second = vertices[faces[:, 1]]
    third = vertices[faces[:, 2]]
    normals = np.cross(second - first, third - first)
    lengths = np.linalg.norm(normals, axis=1)
    return np.asarray(normals / lengths[:, np.newaxis], dtype=np.float64)


def _bounds(vertices: FloatArray) -> dict[str, list[float]]:
    """生成结构文件可直接展示的局部包围盒。"""

    return {"min": vertices.min(axis=0).tolist(), "max": vertices.max(axis=0).tolist()}


def _primitive_name(feature: FeatureRecord, surface_type: SurfaceType) -> str:
    """使用稳定且适合作为 glTF node 名称的 primitive 标识。"""

    safe_id = "".join(character if character.isalnum() else "_" for character in feature.feature_id)
    return f"feature_{safe_id}_part_{feature.part_index}_{surface_type.replace('-', '_')}"
