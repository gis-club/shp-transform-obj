"""集中定义转换配置，并在进入流水线前完成参数校验。"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from shp2model.errors import ConfigurationError

InvalidGeometryPolicy = Literal["strict", "repair", "skip"]
FeatureErrorPolicy = Literal["fail", "skip"]


@dataclass(slots=True)
class ConversionOptions:
    """一次转换的全部可复现参数。"""

    input_path: Path
    output_dir: Path
    formats: tuple[str, ...] = ("obj", "glb")
    height_field: str | None = None
    default_height: float = 10.0
    base_field: str | None = None
    default_base: float = 0.0
    height_scale: float = 1.0
    source_crs: str | None = None
    anchor: tuple[float, float, float] | None = None
    invalid_geometry: InvalidGeometryPolicy = "repair"
    on_feature_error: FeatureErrorPolicy = "fail"
    overwrite: bool = False
    build_site: bool = True
    include_base: bool = True
    coordinate_tolerance: float = 1e-8
    area_abs_tolerance: float = 1e-7
    area_rel_tolerance: float = 1e-7
    max_features: int = 1_000_000
    max_input_bytes: int = 2 * 1024 * 1024 * 1024
    max_local_span_m: float = 500_000.0
    metadata_fields: tuple[str, ...] = field(default_factory=tuple)

    def validate(self) -> None:
        """拒绝含糊或可能产生错误模型的配置。"""

        if self.input_path.suffix.lower() != ".shp":
            raise ConfigurationError("输入文件必须是 .shp 文件")
        if not self.input_path.is_file():
            raise ConfigurationError(f"输入文件不存在：{self.input_path}")
        if self.input_path.stat().st_size > self.max_input_bytes:
            raise ConfigurationError("输入文件超过配置的大小上限")
        invalid_formats = set(self.formats) - {"obj", "glb"}
        if invalid_formats or not self.formats:
            raise ConfigurationError(f"不支持的输出格式：{sorted(invalid_formats)}")
        if self.default_height <= 0 or not _is_finite(self.default_height):
            raise ConfigurationError("默认拉伸高度必须是有限正数")
        if self.height_scale <= 0 or not _is_finite(self.height_scale):
            raise ConfigurationError("高度缩放必须是有限正数")
        if not _is_finite(self.default_base):
            raise ConfigurationError("默认基础高程必须是有限数")
        if self.anchor is not None:
            longitude, latitude, height = self.anchor
            if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
                raise ConfigurationError("锚点经纬度超出有效范围")
            if not _is_finite(height):
                raise ConfigurationError("锚点高程必须是有限数")
        if self.output_dir.exists() and not self.overwrite:
            raise ConfigurationError(
                f"输出目录已存在；如需覆盖请使用 --overwrite：{self.output_dir}"
            )


def _is_finite(value: float) -> bool:
    """避免为了简单数值校验引入 NumPy。"""

    return value == value and value not in (float("inf"), float("-inf"))
