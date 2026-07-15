"""把 ENU 网格固定旋转为 glTF Y-up，并按可拾取表面写 GLB。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from trimesh.visual.material import PBRMaterial

from shp2model.domain import MeshData
from shp2model.errors import ExportError
from shp2model.export.obj import MATERIALS
from shp2model.geo.local_frame import enu_to_gltf


def export_glb(mesh: MeshData, output_dir: Path) -> Path:
    """每个 SurfaceRange 对应一个命名 primitive，供查看器拾取和过滤。"""

    glb_path = output_dir / "model.glb"
    scene = trimesh.Scene()
    gltf_vertices = enu_to_gltf(mesh.vertices)
    gltf_normals = enu_to_gltf(mesh.normals)
    for surface in mesh.surface_ranges:
        vertex_slice = slice(surface.vertex_start, surface.vertex_start + surface.vertex_count)
        face_slice = slice(
            surface.triangle_start, surface.triangle_start + surface.triangle_count
        )
        vertices = gltf_vertices[vertex_slice]
        faces = mesh.faces[face_slice] - surface.vertex_start
        normals = gltf_normals[face_slice]
        color = MATERIALS[surface.surface_type]
        material = PBRMaterial(  # type: ignore[no-untyped-call]
            name=surface.surface_type,
            baseColorFactor=np.asarray([*color, 1.0]),
            metallicFactor=0.0,
            roughnessFactor=0.78,
            doubleSided=False,
        )
        primitive = trimesh.Trimesh(vertices=vertices, faces=faces, process=False)
        primitive.face_normals = normals
        primitive.visual = trimesh.visual.TextureVisuals(  # type: ignore[no-untyped-call]
            material=material
        )
        scene.add_geometry(
            primitive,
            geom_name=surface.primitive_name,
            node_name=surface.primitive_name,
        )
    try:
        payload = scene.export(file_type="glb")  # type: ignore[no-untyped-call]
        if not isinstance(payload, bytes):
            raise ExportError("Trimesh 未返回二进制 GLB 数据")
        glb_path.write_bytes(payload)
    except Exception as error:
        if isinstance(error, ExportError):
            raise
        raise ExportError(f"GLB 写出失败：{error}") from error
    return glb_path
