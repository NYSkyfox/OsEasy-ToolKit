# -*- coding: utf-8 -*-
"""截图落盘：只截主窗口，不带屏幕四周的黑边。

为什么需要它：截图脚本原先直接 ImageGrab.grab()，抓到的是整个 Xvfb 屏幕
（1500x950），而窗口只有 1360x860，右边与下边露出的就是 Xvfb 的黑色根窗口。
README 里那些图右侧的黑条不是界面的一部分，纯粹是没裁。

做法：按窗口的外框坐标裁剪。窗口还没映射（宽高为 1）时退回整屏，宁可留黑边
也不要存一张 1x1 的图。
"""
from __future__ import annotations

import os

#: 小于这个像素尺寸就认为窗口还没映射
_MIN_SIDE = 200


def grab(root, path):
    """把主窗口（root）截到 path，返回 path。"""
    from PIL import ImageGrab
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    try:
        root.update_idletasks()
        root.update()
        x, y = root.winfo_rootx(), root.winfo_rooty()
        w, h = root.winfo_width(), root.winfo_height()
    except Exception:            # noqa: BLE001 - 控件已销毁等异常情况
        x = y = 0
        w = h = 0
    if w < _MIN_SIDE or h < _MIN_SIDE:
        ImageGrab.grab().save(path)
        return path
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(path)
    return path


__all__ = ["grab"]
