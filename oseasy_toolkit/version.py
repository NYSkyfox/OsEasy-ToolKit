# -*- coding: utf-8 -*-
"""版本号入口（保留历史导入路径用）。

真正的定义在 oseasy_toolkit/config/app_info.py：那边一并放着版本日期、产品名、
免责声明等「程序基本信息」。这里只做 re-export，老代码里的
`from oseasy_toolkit.version import __version__` 继续可用。
"""

from oseasy_toolkit.config.app_info import APP_NAME as BUILD
from oseasy_toolkit.config.app_info import VERSION as __version__  # noqa: F401

__all__ = ["__version__", "BUILD"]
