# -*- coding: utf-8 -*-
"""xenthon（Fluent）GUI 后端。由 xenthon 分支逐步迁移；默认入口仍是 Tk GUI。"""
from __future__ import annotations


def main(argv=None):
    """延迟导入：没有安装 xenthon 的环境也能 import 本包。"""
    from oseasy_toolkit.app.gui_xent.app import main as _main
    return _main(argv)


__all__ = ["main"]
