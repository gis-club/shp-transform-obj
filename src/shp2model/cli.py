"""提供 inspect、convert、validate 和 serve 四个稳定命令。"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from shp2model.config import ConversionOptions
from shp2model.errors import ConfigurationError, Shp2ModelError
from shp2model.io.shapefile import inspect_shapefile
from shp2model.logging import configure_logging
from shp2model.pipeline import convert, validate_exported_model
from shp2model.preview.server import serve_site


def build_parser() -> argparse.ArgumentParser:
    """构建可由测试复用的命令行参数树。"""

    parser = argparse.ArgumentParser(prog="shp2model", description="SHP 三维模型转换与验证")
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser("inspect", help="只读检查 Shapefile")
    inspect_parser.add_argument("input", type=Path)
    inspect_parser.add_argument("--source-crs")

    convert_parser = subparsers.add_parser("convert", help="转换为 OBJ/GLB 和双场景站点")
    convert_parser.add_argument("input", type=Path)
    convert_parser.add_argument("--output", type=Path, required=True)
    convert_parser.add_argument("--formats", default="obj,glb")
    convert_parser.add_argument("--height-field")
    convert_parser.add_argument("--default-height", type=float, default=10.0)
    convert_parser.add_argument("--base-field")
    convert_parser.add_argument("--default-base", type=float, default=0.0)
    convert_parser.add_argument("--height-scale", type=float, default=1.0)
    convert_parser.add_argument("--source-crs")
    convert_parser.add_argument("--anchor", type=_parse_anchor)
    convert_parser.add_argument(
        "--invalid-geometry", choices=("strict", "repair", "skip"), default="repair"
    )
    convert_parser.add_argument(
        "--on-feature-error", choices=("fail", "skip"), default="fail"
    )
    convert_parser.add_argument("--overwrite", action="store_true")
    convert_parser.add_argument("--no-site", action="store_true")
    convert_parser.add_argument("--no-base", action="store_true")
    convert_parser.add_argument("--metadata-field", action="append", default=[])
    convert_parser.add_argument("--log-level", default="INFO")

    validate_parser = subparsers.add_parser("validate", help="独立验证已导出模型")
    validate_parser.add_argument("model", type=Path)
    validate_parser.add_argument("--manifest", type=Path, required=True)

    serve_parser = subparsers.add_parser("serve", help="启动双场景本地预览")
    serve_parser.add_argument("site", type=Path)
    serve_parser.add_argument("--host", default="127.0.0.1")
    serve_parser.add_argument("--port", type=int, default=8000)
    serve_parser.add_argument("--open", action="store_true", dest="open_browser")
    return parser


def run(argv: Sequence[str] | None = None) -> int:
    """执行命令并将业务异常映射到设计文档规定的退出码。"""

    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "inspect":
            print(
                json.dumps(
                    inspect_shapefile(args.input, source_crs=args.source_crs),
                    ensure_ascii=False,
                    indent=2,
                )
            )
        elif args.command == "convert":
            configure_logging(args.log_level)
            formats = tuple(
                item.strip().lower() for item in args.formats.split(",") if item.strip()
            )
            options = ConversionOptions(
                input_path=args.input,
                output_dir=args.output,
                formats=formats,
                height_field=args.height_field,
                default_height=args.default_height,
                base_field=args.base_field,
                default_base=args.default_base,
                height_scale=args.height_scale,
                source_crs=args.source_crs,
                anchor=args.anchor,
                invalid_geometry=args.invalid_geometry,
                on_feature_error=args.on_feature_error,
                overwrite=args.overwrite,
                build_site=not args.no_site,
                include_base=not args.no_base,
                metadata_fields=tuple(args.metadata_field),
            )
            conversion_report = convert(options)
            print(json.dumps(conversion_report["stats"], ensure_ascii=False))
        elif args.command == "validate":
            quality_report = validate_exported_model(args.model, args.manifest)
            print(json.dumps(quality_report.to_dict(), ensure_ascii=False, indent=2))
        elif args.command == "serve":
            serve_site(
                args.site,
                host=args.host,
                port=args.port,
                open_browser=args.open_browser,
            )
        return 0
    except Shp2ModelError as error:
        print(f"错误：{error}", file=sys.stderr)
        return error.exit_code


def main() -> None:
    """console_script 入口。"""

    raise SystemExit(run())


def _parse_anchor(value: str) -> tuple[float, float, float]:
    """解析 lon,lat,height 三元组并提供 CLI 参数级错误。"""

    try:
        parts = tuple(float(part.strip()) for part in value.split(","))
    except ValueError as error:
        raise argparse.ArgumentTypeError("锚点必须是 lon,lat,height") from error
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("锚点必须是 lon,lat,height")
    longitude, latitude, height = parts
    if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
        raise ConfigurationError("锚点经纬度超出有效范围")
    return longitude, latitude, height


if __name__ == "__main__":
    main()
