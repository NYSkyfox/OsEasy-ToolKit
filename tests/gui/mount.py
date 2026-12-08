# -*- coding: utf-8 -*-
"""挂载页：三方案可选、盘符候选、按钮随方案启用/禁用、前置体检。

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
from oseasy_toolkit.platform.win import netuse

from gui._util import ROOT, SAMPLE, pump, pump_until  # noqa: F401

def run(app):
    """见模块说明。"""
    # ---- 挂载页：三方案可选、盘符候选、按钮随方案启用/禁用 ----
    mount = app.mount
    from oseasy_toolkit.domain import netdrive as _nd
    assert len(mount._method_buttons) == 3, mount._method_buttons.keys()
    for one in _nd.METHODS:
        assert one["key"] in mount._method_buttons, one["key"]
    assert mount.v_method.get() in _nd.METHOD_KEYS
    # 盘符下拉只列空闲字母，且一定有一个默认值
    values = list(mount.cb_drive.cget("values"))
    assert values, "盘符候选为空"
    assert mount.v_drive.get() in values, (mount.v_drive.get(), values[:3])
    # 方案 1：不需要 Agent，凭据可填，共享目录/只读禁用
    mount.v_method.set("admin_share")
    mount._method_changed()
    assert str(mount.e_user.cget("state")) == "normal"
    assert str(mount.e_share.cget("state")) == "disabled"
    assert str(mount.chk_ro.cget("state")) == "disabled"
    assert str(mount.btn_prepare.cget("state")) == "disabled"
    # 方案 3：凭据禁用、只读与 WebClient 相关控件启用
    mount.v_method.set("webdav")
    mount._method_changed()
    assert str(mount.e_user.cget("state")) == "disabled"
    assert str(mount.e_share.cget("state")) == "normal"   # DAV 根目录要能改
    assert str(mount.chk_ro.cget("state")) == "normal"
    assert str(mount.btn_prepare.cget("state")) == "normal"
    assert str(mount.btn_agent.cget("state")) == "normal"
    # 检测：没有 Agent 时方案 3 必须报 Agent 缺失（而不是到挂载才炸）
    mount.v_target.set("10.13.0.5")
    report = mount.probe()
    assert report["ok"] is False, report
    assert any("Agent" in one for one in report["problems"]), report
    # 方案 1 在只校验目标时应当通过（不需要 Agent）
    mount.v_method.set("admin_share")
    mount._method_changed()
    assert mount.probe()["ok"] is True
    # 诊断：只打当场测得到的事实；日志要能整段复制出去（原文不能靠回忆）
    assert hasattr(mount, "btn_diag") and hasattr(mount, "btn_copy")
    before = mount.panel.dump()
    mount.diagnose()
    pump(app, 0.4)
    after = mount.panel.dump()
    assert len(after) > len(before) and "诊断" in after, after[-200:]
    assert "[正常]" in after or "[异常]" in after, after[-300:]
    mount.copy_report()
    pump(app, 0.3)
    assert "已复制" in mount.panel.dump() or "复制失败" in mount.panel.dump()
    # 1327：目标机禁止空口令网络登录 —— Agent 在线时先问一次，再经 Agent 放开并重试
    asked, fixed = [], []
    mount._agent = lambda: object()            # 假装 Agent 在线
    mount.app.confirm = lambda text: asked.append(text) or True
    original_fix = netuse.fix_blank_password
    netuse.fix_blank_password = lambda agent, enable=True: (
        fixed.append(enable), (True, "已放开空口令网络登录（LimitBlankPasswordUse=0）"))[1]
    original_mount = mount.service.mount
    mount.service.mount = lambda *a, **k: (False, "模拟：仍然失败")
    try:
        mount._blank_fix_tried = False
        mount._mount_failed(RuntimeError("发生系统错误 1327。 用户帐户限制阻止了此用户"))
        pump(app, 0.4)
        assert asked and "1327" in asked[0], asked
        assert fixed == [True], fixed
        dump = mount.panel.dump()
        assert "放开空口令" in dump and "重新挂载" in dump, dump[-300:]
        # 只自动处理一次：再报 1327 不再弹窗
        asked.clear()
        mount._mount_failed(RuntimeError("发生系统错误 1327。"))
        pump(app, 0.2)
        assert asked == [], asked
    finally:
        netuse.fix_blank_password = original_fix
        mount.service.mount = original_mount

    # 卸载空会话不报错（退出流程会调它）
    assert mount.service.unmount()[0] is True
