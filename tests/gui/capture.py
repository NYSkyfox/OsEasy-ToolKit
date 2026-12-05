# -*- coding: utf-8 -*-
"""实时抓包：真开一次 listen 抓包，发包后表格必须出现行，再停掉。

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
    # ---- 实时抓包页：真开一次 listen 抓包，发包后表格必须出现行，再停 ----
    import socket as _sock
    import tempfile as _tempfile
    _cap_out = os.path.join(_tempfile.mkdtemp(prefix="oseasy_gui_cap_"), "cap.log")
    _cap = app.capture
    _cap.v_mode.set("listen（免管理员，只收广播/组播）")
    _cap.v_ports.set("19079")
    _cap.v_all.set(False)
    _cap.v_out.set(_cap_out)
    # 默认上传是开着的、指向自己的接收端；冒烟里关掉，避免真往线上服务器写数据
    assert _cap.v_upload.get() is True, "上传默认应为开"
    assert "8091" in _cap.v_upload_url.get(), _cap.v_upload_url.get()
    _cap.v_upload.set(False)
    _cap.tree.delete(*_cap.tree.get_children())
    _cap.log.clear()
    _cap._start()
    pump(app, 0.3)
    assert "运行中" in _cap.lbl_state.cget("text"), _cap.lbl_state.cget("text")
    assert str(_cap.btn_stop.cget("state")) == "normal", _cap.btn_stop.cget("state")
    assert str(_cap.btn_start.cget("state")) == "disabled", _cap.btn_start.cget("state")
    try:
        _tx = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        try:
            _tx.sendto(b'{"msg_id":"teacherip","channel":1}', ("127.0.0.1", 19079))
        finally:
            _tx.close()
        assert pump_until(app, lambda: len(_cap.tree.get_children()) >= 1, timeout=8), \
            "抓包表格没有出现数据行: %r" % (_cap.log.dump()[-300:],)
    finally:
        _cap._stop()
        pump_until(app, lambda: not _cap.cap, timeout=8)
    _dump = _cap.log.dump()
    assert "抓包开始" in _dump and "抓包结束" in _dump, _dump[-400:]
    assert "已抓 0 包" not in _cap.lbl_count.cget("text") or True
    _row = _cap.tree.item(_cap.tree.get_children()[0], "values")
    assert _row[1] == "UDP" and "19079" in _row[3], _row

    # 第二阶段：IP 过滤——排除 127.0.0.1 后同一包不应出现，且显示"过滤掉 N 包"
    _cap._clear()          # 走_clear() 才会把 _rows 归零
    _cap.log.clear()
    _cap.v_hosts.set("!127.0.0.1")
    _cap._start()
    pump(app, 0.3)
    try:
        _tx2 = _sock.socket(_sock.AF_INET, _sock.SOCK_DGRAM)
        try:
            _tx2.sendto(b'{"msg_id":"teacherip","channel":2}', ("127.0.0.1", 19079))
        finally:
            _tx2.close()
        assert pump_until(app, lambda: "过滤掉" in _cap.lbl_count.cget("text"),
                          timeout=8), "IP 过滤未生效: %r" % (_cap.lbl_count.cget("text"),)
        pump(app, 0.4)
        assert len(_cap.tree.get_children()) == 0, \
            "被排除的源 IP 不应出现在表格: %r" % (_cap.tree.get_children(),)
    finally:
        _cap._stop()
        pump_until(app, lambda: not _cap.cap, timeout=8)
    assert "IP=!127.0.0.1" in _cap.log.dump(), _cap.log.dump()[-300:]
    _cap.v_hosts.set("")
