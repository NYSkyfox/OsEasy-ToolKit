# -*- coding: utf-8 -*-
"""高级（崩溃载荷）：端口可改、IP 校验、预览不发包、频道控件联动。

从 tests/gui_smoke.py 拆出（1.28.2）：原来 19 个场景挤在一个 1690 行的 main() 里，
且共享一整套局部变量。按「连续的一段」拆开之后，单文件只装一个页面的断言；
顺序由 tests/gui_smoke.py 的 SCENES 决定，与拆分前完全一致。
"""
from __future__ import annotations

from __future__ import annotations
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from tkinter import filedialog
from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.features.proto9003 import student as S

from gui._util import ROOT, SAMPLE, pump, pump_until  # noqa: F401

def run(app):
    """见模块说明。"""
    # ---- 「高级」页：端口可改 / IP 校验 / 预览不发包 / 频道控件 ----
    _adv = getattr(app, "advanced", None)
    assert _adv is not None, "缺少「高级」页"
    _titles = [app.nb.tab(t, "text") for t in app.nb.tabs()]
    assert "高级" in _titles, _titles
    # 高级页不再放独立「自动获取」按钮与频道行：启动已扫描缓存，顶部统一刷新
    assert getattr(_adv.picker, "btn_find", None) is None, "高级页不该再有获取教师机按钮"
    assert getattr(_adv.picker, "cb_channel", None) is None, "无获取按钮时频道行也不该出现"
    # 顶部刷新完成后由页面钩子把新 IP 自动填进输入框
    _adv.on_teachers_refreshed({"count": 1, "ips": ["10.20.30.40"], "channels": [2],
                               "masks": [4], "reason": "ok", "text": "1 台",
                               "at": 2.0, "error": ""})
    assert _adv.picker.get() == "10.20.30.40", _adv.picker.get()
    # 端口不再写死：默认 9003，可改（参考程序 htons(0x232b) 硬编码）
    assert _adv.v_port.get() == "9003", _adv.v_port.get()
    _adv.v_port.set("19003")
    _adv.picker.set_ip("192.168.1.99")
    _opts = _adv._crash_options()
    assert _opts.port == 19003, _opts.port
    assert _opts.host == "192.168.1.99", _opts.host
    assert _opts.recv_timeout == 2.0 and _opts.connect_timeout == 3.0
    # 非法 IP / 越界端口必须当场拦下（参考程序 inet_addr 不校验）
    _adv.picker.set_ip("999.1.1.1")
    try:
        _adv._crash_options()
    except ValueError as _exc:
        assert "IP" in str(_exc), _exc
    else:
        raise AssertionError("非法 IP 未被拦")
    _adv.picker.set_ip("192.168.1.99")
    _adv.v_port.set("70000")
    try:
        _adv._crash_options()
    except ValueError as _exc:
        assert "端口" in str(_exc), _exc
    else:
        raise AssertionError("越界端口未被拦")
    _adv.v_port.set("19003")
    # 预览只造载荷，不连接、不创建引擎
    _adv.log.clear()
    _adv.preview()
    pump(app, 0.1)
    _ad = _adv.log.dump()
    assert "预览（未发送）" in _ad, _ad[-400:]
    assert "//24/0/0/" in _ad, _ad[-400:]
    assert "188" in _ad, _ad[-400:]
    assert _adv.engine is None, "预览不应创建引擎"
    assert _adv._running is False, "预览不应进入运行态"
    # 默认发第二包；参数都能落到 CrashOptions
    assert _adv.v_second.get() is True
    _adv.v_rounds.set("3")
    assert _adv._crash_options().max_rounds == 3
    _adv.v_rounds.set("0")
    # 教师机 IP 控件可被其他页面复用：取值/赋值对称
    _adv.picker.set_ip("10.1.2.3")
    assert _adv.picker.get() == "10.1.2.3"
    # 折叠说明：内容合并为单个标签，展开/收起一次重绘（避免多控件依次映射的闪动）
    assert _adv.why.body.winfo_class() == "TLabel"
    assert _adv.why.body.winfo_manager() == "", "说明默认应收起"
    _adv.why.open()
    pump(app, 0.05)
    assert _adv.why.body.winfo_manager() == "grid", "展开后内容应显示"
    assert "\n" in _adv.why.body.cget("text"), "多条说明应合并到一个标签"
    _adv.why.close()
    pump(app, 0.05)
    assert _adv.why.body.winfo_manager() == "", "收起后内容应隐藏"
    # 抓包页的组播设置项存在（listen 要 join 才收得到 229.x）
    assert hasattr(app.capture, "v_groups"), "抓包页缺少组播组设置"
