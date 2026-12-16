# -*- coding: utf-8 -*-
"""本工具自己的落盘位置：日志、输出、抓包、缓存目录名与环境变量名。

注意与 config.oseasy 的区别：那边是**厂商**的目录（教学系统装在哪），这边是
**本工具**的目录（我们把日志和产物写到哪）。
"""

import os
import tempfile

#: 日志目录名（可执行文件旁边，开发态即仓库根）
LOG_DIRNAME = "logs"

#: 探测/抓包产物的默认目录名
OUTPUT_DIRNAME = "outputs"

#: 抓包文件默认目录名
CAPTURE_DIRNAME = "captures"

#: 打包产物目录名
DIST_DIRNAME = "dist"

#: 覆盖缓存目录的环境变量（开发/测试用来隔离，避免读到上一次的缓存）
CACHE_ENV = "OSEASY_CACHE_DIR"

#: 覆盖产物目录的环境变量（开发/测试用来隔离，避免把备份/导出写进仓库根）
OUTPUT_ENV = "OSEASY_OUTPUT_DIR"

#: 禁用 DPI 感知的环境变量（远程桌面/老显卡排障用）
NO_DPI_ENV = "OSEASY_NO_DPI"

#: 截图模式：置 1 时不起悬停提示。README 截图在 xvfb 下指针固定停在 (0,0)，
#: 底栏会显示那一个控件（还随窗口重建顺序变化）的说明，21 张图各显示各的，
#: 读者容易以为是状态栏坏了；截图里统一显示「就绪 · 主题 · Python」更清楚。
SCREENSHOT_ENV = "OSEASY_SCREENSHOT"

#: 缓存子目录名（扫描结果、补丁体检结果等）
CACHE_DIRNAME = "cache"


def base_dir():
    """程序所在目录：打包后是 exe 旁边，开发态是仓库根。"""
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.dirname(here)


def log_dir(base=None):
    """日志目录 <base>/logs。"""
    return os.path.join(base or base_dir(), LOG_DIRNAME)


def output_dir(base=None):
    """产物目录 <base>/outputs；未指定 base 时可用 OSEASY_OUTPUT_DIR 覆盖。"""
    if base is None:
        env = os.environ.get(OUTPUT_ENV)
        if env:
            return env
    return os.path.join(base or base_dir(), OUTPUT_DIRNAME)


def cache_dir():
    """缓存目录：优先环境变量，其次系统临时目录下的私有子目录。"""
    env = os.environ.get(CACHE_ENV)
    if env:
        return env
    return os.path.join(tempfile.gettempdir(), "oseasy_toolkit_cache")


__all__ = ["LOG_DIRNAME", "OUTPUT_DIRNAME", "CAPTURE_DIRNAME", "DIST_DIRNAME",
           "CACHE_ENV", "OUTPUT_ENV", "NO_DPI_ENV", "SCREENSHOT_ENV", "CACHE_DIRNAME", "base_dir",
           "log_dir", "output_dir", "cache_dir"]