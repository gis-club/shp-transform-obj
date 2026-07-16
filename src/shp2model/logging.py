"""提供一致、适合 CLI 与 CI 的日志初始化。"""

import logging


def configure_logging(level: str = "INFO") -> None:
    """配置根日志器，避免库代码自行添加重复 handler。"""

    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(levelname)s %(name)s: %(message)s",
    )

