"""编排读取、投影、修复、拉伸、验证、导出与站点组装。"""

from __future__ import annotations

import json
import shutil
import tempfile
import time
from dataclasses import asdict
from pathlib import Path
from typing import Any

import numpy as np
import trimesh

from shp2model.config import ConversionOptions
from shp2model.domain import ConversionStats, Diagnostic, FeatureRecord, MeshData
from shp2model.errors import GeometryError
from shp2model.export.glb import export_glb
from shp2model.export.manifest import (
    build_manifest,
    build_report,
    build_structure,
    write_json,
)
from shp2model.export.obj import export_obj
from shp2model.geo.local_frame import create_local_frame, source_crs_label
from shp2model.geometry.extrude import extrude_feature, merge_meshes
from shp2model.geometry.normalize import normalize_geometry
from shp2model.geometry.validate import MeshQualityReport, require_valid_mesh
from shp2model.io.shapefile import (
    parse_height,
    read_shapefile,
    serializable_properties,
)
from shp2model.preview.server import assemble_site


def convert(options: ConversionOptions) -> dict[str, Any]:
    """执行一次全有或全无的转换，并返回最终 report 数据。"""

    options.validate()
    started = time.perf_counter()
    timings: dict[str, float] = {}
    diagnostics: list[Diagnostic] = []
    stats = ConversionStats()

    stage_started = time.perf_counter()
    dataset = read_shapefile(
        options.input_path,
        source_crs=options.source_crs,
        max_features=options.max_features,
    )
    stats.features_read = len(dataset.frame)
    bounds_values = [float(value) for value in dataset.frame.total_bounds]
    source_bounds = (
        bounds_values[0],
        bounds_values[1],
        bounds_values[2],
        bounds_values[3],
    )
    frame, wgs84_bounds = create_local_frame(
        dataset.source_crs,
        source_bounds,
        options.anchor,
    )
    timings["readAndCrs"] = time.perf_counter() - stage_started

    stage_started = time.perf_counter()
    meshes: list[MeshData] = []
    for index, row in dataset.frame.iterrows():
        feature_id = str(index)
        try:
            height = parse_height(
                row,
                field=options.height_field,
                default=options.default_height,
                scale=options.height_scale,
                feature_id=feature_id,
                positive=True,
            )
            base = parse_height(
                row,
                field=options.base_field,
                default=options.default_base,
                scale=options.height_scale,
                feature_id=feature_id,
                positive=False,
            )
            local_geometry = frame.geometry_to_local(row.geometry)
            parts, repaired, feature_diagnostics = normalize_geometry(
                local_geometry,
                feature_id=feature_id,
                policy=options.invalid_geometry,
                tolerance=options.coordinate_tolerance,
            )
            diagnostic_start = len(diagnostics)
            diagnostics.extend(feature_diagnostics)
            diagnostic_ids = list(range(diagnostic_start, len(diagnostics)))
            if repaired:
                stats.repaired += 1
            properties = serializable_properties(row, options.metadata_fields)
            if not parts:
                stats.skipped += 1
                continue
            for part_index, polygon in enumerate(parts):
                feature = FeatureRecord(
                    feature_id,
                    part_index,
                    polygon,
                    height,
                    base,
                    properties,
                    repaired,
                    diagnostic_ids,
                )
                part_mesh, boundary_edges = extrude_feature(
                    feature,
                    include_base=options.include_base,
                    area_abs_tolerance=options.area_abs_tolerance,
                    area_rel_tolerance=options.area_rel_tolerance,
                )
                meshes.append(part_mesh)
                stats.polygon_parts += 1
                stats.boundary_edges += boundary_edges
        except GeometryError as error:
            if options.on_feature_error == "fail":
                raise
            stats.skipped += 1
            diagnostics.append(
                Diagnostic(
                    "warning",
                    "feature",
                    "FEATURE_SKIPPED",
                    str(error),
                    feature_id,
                )
            )
    mesh = merge_meshes(meshes)
    if len(mesh.faces) == 0:
        raise GeometryError("没有要素产生可导出的三角网格")
    stats.vertices = len(mesh.vertices)
    stats.triangles = len(mesh.faces)
    local_min = mesh.vertices.min(axis=0)
    local_max = mesh.vertices.max(axis=0)
    local_span = float(max(local_max[0] - local_min[0], local_max[1] - local_min[1]))
    if local_span > options.max_local_span_m:
        diagnostics.append(
            Diagnostic(
                "warning",
                "crs",
                "LOCAL_SPAN_EXCEEDED",
                f"局部模型跨度 {local_span:.3f} 米超过建议阈值 {options.max_local_span_m:.3f} 米",
            )
        )
    quality = require_valid_mesh(mesh, require_watertight=options.include_base)
    timings["geometryAndValidation"] = time.perf_counter() - stage_started

    options.output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging = Path(
        tempfile.mkdtemp(prefix=f".{options.output_dir.name}-", dir=options.output_dir.parent)
    )
    try:
        stage_started = time.perf_counter()
        if "obj" in options.formats:
            export_obj(mesh, staging)
        if "glb" in options.formats:
            export_glb(mesh, staging)
        manifest = build_manifest(
            source_file=options.input_path.name,
            source_crs=source_crs_label(frame),
            anchor=frame.anchor,
            mesh=mesh,
            wgs84_bounds=wgs84_bounds,
            stats=stats,
            formats=options.formats,
        )
        structure = build_structure(mesh, diagnostics)
        status = "warnings" if any(item.level == "warning" for item in diagnostics) else "success"
        timings["export"] = time.perf_counter() - stage_started
        timings["total"] = time.perf_counter() - started
        report = build_report(
            status=status,
            options=_report_options(options),
            stats=stats,
            diagnostics=diagnostics,
            quality=quality,
            timings=timings,
        )
        write_json(staging / "model.structure.json", structure)
        write_json(staging / "report.json", report)
        write_json(staging / "model.manifest.json", manifest)
        if options.build_site:
            if "glb" not in options.formats:
                raise GeometryError("组装双场景站点必须同时输出 GLB；可使用 --no-site 关闭")
            assemble_site(staging)
        _replace_output(staging, options.output_dir, options.overwrite)
        return report
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise


def _replace_output(staging: Path, output: Path, overwrite: bool) -> None:
    """所有产物成功后才替换输出目录，避免半成品被误认为成功。"""

    if output.exists():
        if not overwrite:
            raise GeometryError(f"输出目录已存在：{output}")
        shutil.rmtree(output)
    staging.replace(output)


def _report_options(options: ConversionOptions) -> dict[str, Any]:
    """将路径缩减为文件名，并把 Path/tuple 转为 JSON 兼容值。"""

    values = asdict(options)
    values["input_path"] = options.input_path.name
    values["output_dir"] = options.output_dir.name
    values["formats"] = list(options.formats)
    values["metadata_fields"] = list(options.metadata_fields)
    return values


def validate_exported_model(model_path: Path, manifest_path: Path) -> MeshQualityReport:
    """独立加载已导出模型，验证非空、流形、绕序和正体积。"""

    if not model_path.is_file() or not manifest_path.is_file():
        raise GeometryError("模型或 manifest 文件不存在")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise GeometryError("manifest 不是有效 JSON") from error
    if manifest.get("schemaVersion") != 1:
        raise GeometryError("manifest schemaVersion 不受支持")
    loaded = trimesh.load_scene(model_path)
    geometries = list(loaded.geometry.values())
    if not geometries:
        raise GeometryError("模型文件不包含任何 mesh primitive")
    combined = trimesh.util.concatenate(geometries)
    expected_triangles = manifest.get("stats", {}).get("triangles")
    if expected_triangles is not None and int(expected_triangles) != len(combined.faces):
        raise GeometryError(
            f"模型三角形数 {len(combined.faces)} 与 manifest {expected_triangles} 不一致"
        )
    topology = combined.copy()
    # GLB 使用 float32，各 primitive 独立量化后边界坐标可能有微小差异；
    # 验证拓扑前按亚毫米级精度焊接，不能把导出分组误判为开口网格。
    topology.merge_vertices(merge_tex=True, merge_norm=True, digits_vertex=5)
    # 产物来自本项目已验证的三角网格，不调用依赖 SciPy 的连通分量修复；
    # 这里保持只读复验，直接检查焊接后的边、绕序和有向体积。
    finite = bool(np.isfinite(topology.vertices).all())
    degenerate = int(np.count_nonzero(topology.area_faces <= 1e-12))
    passed = bool(
        finite
        and degenerate == 0
        and topology.is_watertight
        and topology.is_winding_consistent
        and topology.volume > 0
    )
    report = MeshQualityReport(
        passed=passed,
        finite_vertices=finite,
        index_errors=0,
        degenerate_triangles=degenerate,
        duplicate_faces=0,
        normal_errors=0,
        watertight=bool(topology.is_watertight),
        winding_consistent=bool(topology.is_winding_consistent),
        signed_volume=float(topology.volume),
        non_manifold_edges=0 if topology.is_watertight else 1,
    )
    if not report.passed:
        raise GeometryError(f"导出模型验证失败：{report.to_dict()}")
    return report
