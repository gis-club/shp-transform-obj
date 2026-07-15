"""验证高度字段的默认值、缩放和错误策略。"""

import pandas as pd
import pytest

from shp2model.errors import GeometryError, InputError
from shp2model.io.shapefile import parse_height


def test_height_field_and_scale() -> None:
    row = pd.Series({"HEIGHT": 12.5})

    value = parse_height(
        row, field="HEIGHT", default=3, scale=0.1, feature_id="1", positive=True
    )

    assert value == pytest.approx(1.25)


def test_missing_value_uses_default() -> None:
    row = pd.Series({"HEIGHT": None})
    value = parse_height(
        row, field="HEIGHT", default=8, scale=1, feature_id="1", positive=True
    )
    assert value == 8


def test_invalid_field_and_negative_height_fail() -> None:
    row = pd.Series({"HEIGHT": -2})
    with pytest.raises(InputError, match="不存在"):
        parse_height(row, field="MISSING", default=1, scale=1, feature_id="1", positive=True)
    with pytest.raises(GeometryError, match="正数"):
        parse_height(row, field="HEIGHT", default=1, scale=1, feature_id="1", positive=True)

