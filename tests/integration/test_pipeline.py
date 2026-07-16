"""从真实 Shapefile sidecar 一次转换并核对全部核心产物。"""

import json
from pathlib import Path

import geopandas as gpd
import trimesh
from shapely.geometry import Polygon

from shp2model.config import ConversionOptions
from shp2model.pipeline import convert, validate_exported_model


def test_shapefile_to_obj_glb_manifest_structure_report(tmp_path: Path) -> None:
    input_path = tmp_path / "fixture.shp"
    polygon = Polygon(
        [(106.50, 29.50), (106.501, 29.50), (106.501, 29.501), (106.50, 29.501)],
        holes=[
            [
                (106.5003, 29.5003),
                (106.5003, 29.5006),
                (106.5006, 29.5006),
                (106.5006, 29.5003),
            ]
        ],
    )
    frame = gpd.GeoDataFrame({"HEIGHT": [15.0]}, geometry=[polygon], crs="EPSG:4326")
    frame.to_file(input_path, engine="pyogrio")
    output = tmp_path / "nested" / "result"

    report = convert(
        ConversionOptions(
            input_path,
            output,
            height_field="HEIGHT",
        )
    )

    expected = {
        "model.obj",
        "model.mtl",
        "model.glb",
        "model.manifest.json",
        "model.structure.json",
        "report.json",
        "site",
    }
    assert expected == {path.name for path in output.iterdir()}
    manifest = json.loads((output / "model.manifest.json").read_text(encoding="utf-8"))
    structure = json.loads((output / "model.structure.json").read_text(encoding="utf-8"))
    scene = trimesh.load(output / "model.glb", force="scene")
    exported_quality = validate_exported_model(
        output / "model.glb", output / "model.manifest.json"
    )

    assert report["status"] == "success"
    assert report["meshQuality"]["passed"]
    assert manifest["axes"]["glb"] == {"x": "east", "y": "up", "z": "south"}
    assert {item["surfaceType"] for item in structure["primitives"]} == {
        "roof",
        "wall",
        "hole-wall",
        "base",
    }
    assert len(scene.geometry) == 4
    assert exported_quality.passed
    assert (output / "site/viewer/index.html").is_file()
    assert (output / "site/cesium/index.html").is_file()
    assert (output / "site/assets/model.glb").read_bytes() == (output / "model.glb").read_bytes()
