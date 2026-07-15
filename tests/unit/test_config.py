"""验证转换参数会在读数据之前拒绝危险输入。"""

from pathlib import Path

import pytest

from shp2model.config import ConversionOptions
from shp2model.errors import ConfigurationError


def test_rejects_missing_input(tmp_path: Path) -> None:
    options = ConversionOptions(tmp_path / "missing.shp", tmp_path / "out")

    with pytest.raises(ConfigurationError, match="不存在"):
        options.validate()


def test_rejects_non_positive_height(tmp_path: Path) -> None:
    input_path = tmp_path / "input.shp"
    input_path.touch()
    options = ConversionOptions(input_path, tmp_path / "out", default_height=0)

    with pytest.raises(ConfigurationError, match="正数"):
        options.validate()

