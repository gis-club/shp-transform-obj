"""读取 Shapefile 要素、属性、编码与 CRS，不承担几何建模。"""

from shp2model.io.shapefile import ShapefileDataset, inspect_shapefile, read_shapefile

__all__ = ["ShapefileDataset", "inspect_shapefile", "read_shapefile"]

