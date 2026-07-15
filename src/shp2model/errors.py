"""为 CLI 稳定退出码定义分层异常。"""


class Shp2ModelError(Exception):
    """所有可预期业务错误的基类。"""

    exit_code = 1


class ConfigurationError(Shp2ModelError):
    """命令参数或配置不合法。"""

    exit_code = 2


class InputError(Shp2ModelError):
    """输入文件、字段或 CRS 无法使用。"""

    exit_code = 3


class GeometryError(Shp2ModelError):
    """几何规范化、剖分或网格门禁失败。"""

    exit_code = 4


class ExportError(Shp2ModelError):
    """任一要求的模型格式导出失败。"""

    exit_code = 5


class PreviewError(Shp2ModelError):
    """本地预览服务无法启动。"""

    exit_code = 6

