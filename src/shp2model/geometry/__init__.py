"""实现与 GIS 读取和模型格式解耦的二维/三维几何核心。"""

from shp2model.geometry.extrude import extrude_feature, merge_meshes
from shp2model.geometry.normalize import normalize_geometry
from shp2model.geometry.triangulate import triangulate_polygon
from shp2model.geometry.validate import validate_mesh

__all__ = [
    "extrude_feature",
    "merge_meshes",
    "normalize_geometry",
    "triangulate_polygon",
    "validate_mesh",
]

