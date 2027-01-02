# -*- coding: utf-8 -*-
"""xenthon 的延迟导入：没有安装 xenthon 的测试环境只导入状态模块也能工作。"""
from __future__ import annotations

try:
    import xenthon as xt
except Exception:          # noqa: BLE001 - 非 Windows / 未安装 xenthon
    xt = None


def get():
    """取 xenthon 模块；没安装时给出可操作的错误。"""
    if xt is None:
        raise RuntimeError(
            "xenthon 未安装：请在 Windows 10/11 上安装 Maple-Snowy/xenthon 后运行 "
            "python main.py xgui")
    return xt


def post(msg):
    """从工作线程向 xenthon 事件循环投递消息；运行前返回 False。"""
    if xt is None:
        return False
    try:
        return bool(xt.post(msg))
    except Exception:          # noqa: BLE001 - 窗口已关闭或运行时尚未就绪
        return False


__all__ = ["xt", "get", "post"]
