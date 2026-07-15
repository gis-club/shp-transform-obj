"""复制静态查看器资产并提供无缓存的开发期 HTTP 服务。"""

from __future__ import annotations

import contextlib
import shutil
import sys
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path

from shp2model.errors import PreviewError


def assemble_site(output_dir: Path) -> Path:
    """把查看器模板和同一次转换的 JSON/GLB 组装为可部署站点。"""

    template = _template_directory()
    site_dir = output_dir / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    for name in ("index.html", "viewer", "cesium", "shared"):
        source = template / name
        target = site_dir / name
        if source.is_dir():
            shutil.copytree(source, target, dirs_exist_ok=True)
        elif source.is_file():
            shutil.copy2(source, target)
        else:
            raise PreviewError(f"Web 模板缺少必要资源：{name}")
    assets = site_dir / "assets"
    assets.mkdir(exist_ok=True)
    for name in ("model.glb", "model.manifest.json", "model.structure.json", "report.json"):
        source = output_dir / name
        if source.is_file():
            shutil.copy2(source, assets / name)
    return site_dir


def serve_site(
    site_dir: Path,
    *,
    host: str = "127.0.0.1",
    port: int = 8000,
    open_browser: bool = False,
) -> None:
    """启动子路径安全的本地预览服务，直到用户中断。"""

    if not (site_dir / "index.html").is_file():
        raise PreviewError(f"站点目录无 index.html：{site_dir}")

    class NoCacheHandler(SimpleHTTPRequestHandler):
        """开发预览禁用缓存，避免旧 GLB 干扰验收。"""

        def end_headers(self) -> None:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()

    handler = lambda *args, **kwargs: NoCacheHandler(  # noqa: E731
        *args, directory=str(site_dir), **kwargs
    )
    try:
        server = ThreadingHTTPServer((host, port), handler)
    except OSError as error:
        raise PreviewError(f"预览服务启动失败：{error}") from error
    url = f"http://{host}:{port}/"
    print(f"shp2model preview: {url}")
    if open_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def _template_directory() -> Path:
    """同时支持源码检出、editable 安装和普通 wheel 安装。"""

    repository_template = Path(__file__).resolve().parents[3] / "web"
    if repository_template.is_dir():
        return repository_template
    with contextlib.suppress(TypeError):
        packaged = Path(str(files("shp2model").joinpath("web_assets")))
        if packaged.is_dir():
            return packaged
    share_template = Path(sys.prefix) / "share" / "shp2model" / "web"
    if share_template.is_dir():
        return share_template
    raise PreviewError("找不到项目内置 Web 查看器模板")

