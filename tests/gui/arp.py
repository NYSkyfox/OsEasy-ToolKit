# -*- coding: utf-8 -*-
"""ARP 二层页：五场景、字段显隐、计划判定、多选。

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
    # ---- ARP 页：五场景 / 字段显隐 / 计划判定 / 多选 ----
    arp = app.arp
    app.nb.select(arp)
    pump(app, 0.2)
    radios = [w for w in arp.scene.winfo_children()
              if w.winfo_class() == "TRadiobutton"]
    assert len(radios) == 5, len(radios)
    arp.scene.v_scene.set("gateway")
    arp.scene._changed()
    pump(app, 0.1)
    assert arp.target.row_gateway["label"].winfo_ismapped()
    assert not arp.target.row_teacher["label"].winfo_ismapped()
    arp.scene.v_scene.set("teacher")
    arp.scene._changed()
    pump(app, 0.1)
    assert arp.target.row_teacher["label"].winfo_ismapped()
    assert not arp.target.row_gateway["label"].winfo_ismapped()
    # 没有受害机 → 开始按钮禁用，且原因直接写在按钮下面
    arp.target.rows = []
    arp.target.lst.delete(0, "end")
    arp.target._sync_count()
    pump(app, 0.1)
    assert "受害机" in arp.run.lbl_plan.cget("text"), arp.run.lbl_plan.cget("text")
    assert str(arp.run.btn_start.cget("state")) == "disabled"
    # 给一台受害机 + 教师机 → 计划可执行
    arp.target._merge([{"ip": "10.0.0.9", "mac": "AA:BB:CC:DD:EE:09"}])
    arp.target.lst.selection_set(0)
    arp.target.v_teacher.set("10.0.0.200")
    arp.target.v_tmac.set("AA:BB:CC:DD:EE:03")
    arp.target._sync_count()
    pump(app, 0.1)
    assert arp._plan.get("ok"), arp._plan.get("problems")
    assert "教师机" in arp._plan["summary"]
    # 默认勾了「停止后自动恢复」：忘了点恢复也不留烂摊子
    assert arp.run.v_auto.get() is True
    # 试运行只构造帧，日志里能看出对谁说了什么
    arp.panel.clear()
    arp.dry()
    pump(app, 0.1)
    assert "在本机" in arp.panel.dump(), arp.panel.dump()[-200:]
    # 双向：缺网关 MAC 必须明确报错，而不是默默只发一个方向
    arp.scene.v_scene.set("both")
    arp.scene._changed()
    arp.target.v_gmac.set("")
    arp.target.v_gateway.set("10.0.0.1")
    pump(app, 0.1)
    assert not arp._plan.get("ok")
    assert any("网关 MAC" in one for one in arp._plan["problems"]), arp._plan["problems"]
    arp.target.v_gmac.set("AA:BB:CC:DD:EE:02")
    arp.target._sync_count()
    pump(app, 0.1)
    assert arp._plan.get("ok"), arp._plan.get("problems")
    assert len(arp._plan["dirs"]) == 2, arp._plan["dirs"]   # 1 台 × 双向
    # R35：日志/终端共用的裁剪函数可用，且超限后会裁到上限以内
    import tkinter as _tk
    from oseasy_toolkit.app.gui.common import widgets as _w
    _probe = _tk.Text(app)
    _probe.insert("1.0", "\n".join("line %d" % i for i in range(120)))
    _lines_before = int(_probe.index("end-1c").split(".")[0])
    _w.trim_text(_probe, max_lines=50, cut=10)
    _lines_after = int(_probe.index("end-1c").split(".")[0])
    assert _lines_after < _lines_before, (_lines_before, _lines_after)
    # 软上限：每次超限裁掉 cut 行，连续写入下最终稳定在上限附近而不是无限增长
    for _ in range(20):
        _w.trim_text(_probe, max_lines=50, cut=10)
    assert int(_probe.index("end-1c").split(".")[0]) <= 60, _probe.index("end-1c")
    _probe.destroy()
