"""验证 CLI 参数解析和稳定错误退出码。"""

from pathlib import Path

from shp2model.cli import run


def test_convert_missing_input_returns_configuration_exit_code(tmp_path: Path) -> None:
    exit_code = run(
        ["convert", str(tmp_path / "missing.shp"), "--output", str(tmp_path / "out")]
    )

    assert exit_code == 2

