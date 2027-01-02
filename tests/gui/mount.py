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
    # 目标盘选择：C: 到 Z:（24 个），默认 C:
    tvalues = list(mount.cb_target_drive.cget("values"))
    assert tvalues[0] == "C:" and tvalues[-1] == "Z:" and len(tvalues) == 24, tvalues
    assert mount.v_target_drive.get() == "C:", mount.v_target_drive.get()
    assert mount.v_share_path.get() == "C:" + chr(92), mount.v_share_path.get()
    # 切换目标盘：默认远端根跟着换；用户手输的子目录保留
    mount.v_target_drive.set("D:")
    pump(app, 0.05)
    assert mount.v_share_path.get() == "D:" + chr(92), mount.v_share_path.get()
    mount.v_share_path.set("data")
    mount.v_target_drive.set("E:")
    pump(app, 0.05)
    assert mount.v_share_path.get() == "data", mount.v_share_path.get()
    mount.v_share_path.set("E:" + chr(92) + "sub")
    mount.v_target_drive.set("C:")
    pump(app, 0.05)
    assert mount.v_share_path.get() == "C:" + chr(92) + "sub", mount.v_share_path.get()
    mount.v_share_path.set("C:" + chr(92))
    mount.v_target_drive.set("C:")
    pump(app, 0.05)
    # 方案 1：不需要 Agent，凭据可填，共享目录/只读禁用
    mount.v_method.set("admin_share")
    mount._method_changed()
    assert str(mount.e_user.cget("state")) == "normal"
    assert str(mount.e_share.cget("state")) == "disabled"
    assert "不可改" in str(mount.lbl_share.cget("text")), mount.lbl_share.cget("text")
    assert str(mount.chk_ro.cget("state")) == "disabled"
    assert str(mount.btn_prepare.cget("state")) == "disabled"
    # 方案 2：共享目录可改（目标盘根或子目录），凭据可填
    mount.v_method.set("smb_share")
    mount._method_changed()
    assert str(mount.e_user.cget("state")) == "normal"
    assert str(mount.e_share.cget("state")) == "normal"
    assert "子目录" in str(mount.lbl_share.cget("text")), mount.lbl_share.cget("text")
    # 方案 3：凭据禁用、只读与 WebClient 相关控件启用
    mount.v_method.set("webdav")
    mount._method_changed()
    assert str(mount.e_user.cget("state")) == "disabled"
    assert str(mount.e_share.cget("state")) == "normal"   # DAV 根目录要能改
    assert "DAV 根目录" in str(mount.lbl_share.cget("text")), mount.lbl_share.cget("text")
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

    # 本机挂载：target_drive 随控件传给 service.mount
    captured = []
    original_service_mount = mount.service.mount
    original_submit = mount.app.bg.submit

    def _fake_submit(work, on_done=None, on_error=None):
        try:
            res = work()
        except Exception as exc:            # noqa: BLE001
            if on_error:
                on_error(exc)
            return
        if on_done:
            on_done(res)

    mount.app.bg.submit = _fake_submit
    mount.service.mount = lambda *a, **k: (
        captured.append((a, k)), (False, "模拟：挂载失败"))[1]
    try:
        mount.v_method.set("admin_share")
        mount._method_changed()
        mount.v_target.set("10.13.0.5")
        mount.v_target_drive.set("D:")
        pump(app, 0.05)
        mount.mount()
        assert captured and captured[-1][1].get("target_drive") == "D:", captured
        assert captured[-1][1].get("share_path") == "D:" + chr(92), captured[-1]
    finally:
        mount.app.bg.submit = original_submit
        mount.service.mount = original_service_mount

    # 远端 argv：--target-drive 取自目标盘控件
    asked = []
    saved_ask = mount.app.remote_ask
    mount.app.remote_ask = lambda title, argv, on_log=None: asked.append(argv)
    try:
        mount.v_method.set("admin_share")
        mount._method_changed()
        mount.v_target.set("10.13.0.5")
        mount.v_target_drive.set("D:")
        pump(app, 0.05)
        mount._mount_remote("admin_share", "10.13.0.5")
        assert asked and asked[0].startswith("mount "), asked
        parts = asked[0].split()
        assert "--target-drive" in parts, parts
        assert parts[parts.index("--target-drive") + 1] == "D:", parts
    finally:
        mount.app.remote_ask = saved_ask
        mount.v_target_drive.set("C:")
        mount.v_share_path.set("C:" + chr(92))
        pump(app, 0.05)

    # 卸载空会话不报错（退出流程会调它）
    assert mount.service.unmount()[0] is True
