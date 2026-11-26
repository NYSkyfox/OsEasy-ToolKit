# -*- coding: utf-8 -*-
"""平台能力层：只放**真正与操作系统相关**的实现。

    win/    Windows 原语：进程操作、网卡配置、键盘过滤驱动

判断标准：模块里是否出现 ctypes / windll / win32 / 平台专属路径。
只是用了标准库（socket / subprocess / http.server）但与系统无关的逻辑，
属于功能域，放在 features/ 下（例如屏幕广播的 screencast/）。

保持按需导入：platform.win 在非 Windows 上也能 import（只是调用时才失败），
但不希望默认就把 ctypes 结构体全定义一遍。
"""
__all__ = ["win"]
