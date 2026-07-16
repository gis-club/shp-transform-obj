"""生成 manifest、structure 与 report，并使用原子文件替换。"""

from __future__ import annotations

import json
import os
import platform
import sys
from importlib import metadata
from pathlib import Path
from typing import Any

from shp2model import __version__
from shp2model.domain import ConversionStats, Diagnostic, GeoAnchor, MeshData
from shp2model.geometry.validate import MeshQualityReport


def build_manifest(
    *,
    source_file: str,
    source_crs: str,
    anchor: GeoAnchor,
    mesh: MeshData,
    wgs84_bounds: dict[str, list[float]],
    stats: ConversionStats,
    formats: tuple[str, ...],
) -> dict[str, Any]:
    """构建可复现加载模型所需的最小公开元数据。"""

    assets: dict[str, str] = {"structure": "model.structure.json", "report": "report.json"}
    if "obj" in formats:
        assets.update({"obj": "model.obj", "mtl": "model.mtl"})
    if "glb" in formats:
        assets["glb"] = "model.glb"
    return {
        "schemaVersion": 1,
        "generator": {"name": "shp2model", "version": __version__},
        "source": {"file": source_file, "crs": source_crs},
        "anchor": {
            "longitude": anchor.longitude,
            "latitude": anchor.latitude,
            "height": anchor.height,
            "localCrs": anchor.local_crs,
        },
        "axes": {
            "internal": {"x": "east", "y": "north", "z": "up"},
            "obj": {"x": "east", "y": "north", "z": "up"},
            "glb": {"x": "east", "y": "up", "z": "south"},
            "unit": "meter",
        },
        "assets": assets,
        "bounds": {"local": _mesh_bounds(mesh), "wgs84": wgs84_bounds},
        "stats": stats.to_dict(),
    }


def build_structure(mesh: MeshData, diagnostics: list[Diagnostic]) -> dict[str, Any]:
    """记录 GLB primitive/三角区间到源要素与表面语义的映射。"""

    primitives = []
    for item in mesh.surface_ranges:
        primitives.append(
            {
                "featureId": item.feature_id,
                "partIndex": item.part_index,
                "surfaceType": item.surface_type,
                "primitive": item.primitive,
                "primitiveName": item.primitive_name,
                "triangleStart": item.triangle_start,
                "triangleCount": item.triangle_count,
                "vertexStart": item.vertex_start,
                "vertexCount": item.vertex_count,
                "height": item.height,
                "baseHeight": item.base_height,
                "area": item.area,
                "bounds": item.bounds,
                "properties": item.properties,
                "diagnosticIds": item.diagnostic_ids,
            }
        )
    return {
        "schemaVersion": 1,
        "coordinateSystem": "ENU_Z_UP",
        "primitives": primitives,
        "diagnostics": [diagnostic.to_dict() for diagnostic in diagnostics],
    }


def build_report(
    *,
    status: str,
    options: dict[str, Any],
    stats: ConversionStats,
    diagnostics: list[Diagnostic],
    quality: MeshQualityReport,
    timings: dict[str, float],
) -> dict[str, Any]:
    """构建包含运行时、诊断、质量门禁和阶段耗时的完整报告。"""

    dependencies = {}
    for package in ("geopandas", "mapbox-earcut", "numpy", "pyproj", "shapely", "trimesh"):
        try:
            dependencies[package] = metadata.version(package)
        except metadata.PackageNotFoundError:
            dependencies[package] = "unknown"
    return {
        "schemaVersion": 1,
        "status": status,
        "generator": {"name": "shp2model", "version": __version__},
        "runtime": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "dependencies": dependencies,
        },
        "options": options,
        "stats": stats.to_dict(),
        "meshQuality": quality.to_dict(),
        "diagnostics": [diagnostic.to_dict() for diagnostic in diagnostics],
        "timingsSeconds": timings,
    }


def write_json(path: Path, data: dict[str, Any]) -> None:
    """先写同目录临时文件，再原子替换最终 JSON。"""

    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    os.replace(temporary, path)


def _mesh_bounds(mesh: MeshData) -> dict[str, list[float]]:
    """输出局部 ENU 包围盒。"""

    return {
        "min": mesh.vertices.min(axis=0).tolist(),
        "max": mesh.vertices.max(axis=0).tolist(),
    }

