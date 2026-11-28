# -*- coding: utf-8 -*-
"""CLI 包入口：对外只暴露 main（main.py / __main__ / pyproject 的 oseasy 脚本）与 build_parser。"""
from __future__ import annotations

import sys

from oseasy_toolkit.app.cli.parser import build_parser

__all__ = ["main", "build_parser"]


def main(argv=None):
    """解析参数并分派子命令：Ctrl-C 返回 130，其它异常统一打印并返回 1。"""
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args) or 0
    except KeyboardInterrupt:
        return 130
    except Exception as exc:                                      # noqa: BLE001
        print("error: %s" % exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
