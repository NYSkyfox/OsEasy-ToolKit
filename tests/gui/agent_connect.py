# -*- coding: utf-8 -*-
"""SYSTEM Agent 连接与页面布局：假 Agent 连入后走真实回调，再验证 1.26.0 的折叠/日志/进度布局与 PY 探测。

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
    # ---- Agent 页：假 Agent 连入后走与真实投放相同的回调 ----
    from fixtures.fake_agent import FakeAgent
    from oseasy_toolkit.features import agent as A
    # 只为了拿 filedialog：直接从 tkinter 取，不依赖任何页签模块的内部结构
    import tkinter as _tkmod
    TN = type("TN", (), {"filedialog": _tkmod.filedialog})

    aroot = tempfile.mkdtemp()
    with open(os.path.join(aroot, "hello.txt"), "wb") as fh:
        fh.write(b"h" * 5000)
    os.makedirs(os.path.join(aroot, "sub"))
    with open(os.path.join(aroot, "up.bin"), "wb") as fh:
        fh.write(b"u" * 300)

    listener = A.AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    fake = FakeAgent(aroot).connect("127.0.0.1", listener.port)
    assert listener.wait(5), "假 Agent 未连入"
    atab = app.mmpc
    atab._agent_ready(listener.agent)
    pump(app, 1.2)
    assert "已连接" in atab.lbl_state.cget("text"), atab.lbl_state.cget("text")
    panel = atab.agent_panel          # 私有方法在面板上（atab 只是转发外壳）
    # 页签状态必须在「打开任何终端/文件页之前」检查：下面一旦取 tree_files
    # 之类按需补出来的页签，页签数就不再是默认状态了。
    # ③ 会话日志不再是页签，而是底部面板
    tabs = [atab.agent_nb.tab(i, "text") for i in range(len(atab.agent_nb.tabs()))]
    assert tabs == ["信息概览"], tabs        # 1.28.3：默认页换成信息概览
    assert atab.split.winfo_class() == "TPanedwindow"
    assert len(atab.split.panes()) == 2, atab.split.panes()
    # ④ 概览页固定第一个、不可关闭；顶部不再有「+ 终端 / 关闭当前」那一行
    assert atab.agent_nb.tab(0, "closable") is False
    assert not hasattr(panel, "tab_tools"), "顶部新建/关闭按钮应已并入页签栏"
    assert panel._close_current() is False, "固定页不该被关掉"
    assert len(atab.agent_nb.tabs()) == 1
    # ⑤ 末尾 ＋ 的下拉菜单：新建终端 / 新建文件窗格；新页签自带 ✕
    assert panel.page_tabs.menu_labels() == ("新建终端", "新建文件窗格"), \
        panel.page_tabs.menu_labels()
    page = panel._new_page("cmd")
    assert atab.agent_nb.tab(1, "text") == "命令终端"
    assert atab.agent_nb.tab(1, "closable") is True
    assert page is panel.cmd_page
    assert panel._close_current() is True, "新开的终端应能关掉"
    assert [atab.agent_nb.tab(i, "text")
            for i in range(len(atab.agent_nb.tabs()))] == ["信息概览"]
    assert panel.lbl_pages.cget("text") == "终端 0 · 文件浏览 0", \
        panel.lbl_pages.cget("text")

    # 文件列表：1.28.3 起文件页按需打开，第一次取控件时才补一次「此电脑」磁盘列表
    # ⑦ 桌面预览：连上后自动抓一张（假 Agent 回的是 1x1 PNG），控件里必须真的有位图
    ov = panel.overview_page
    assert ov.box_shot.winfo_manager() == "grid", ov.box_shot.winfo_manager()
    assert pump_until(app, lambda: ov._shot_img is not None, timeout=8.0), \
        "桌面预览没有抓到缩略图"
    assert ov._shot_img.width() >= 1 and ov._shot_img.height() >= 1
    sv = ov.shot
    assert (sv.cget("text"), sv.chk_live.cget("text"), sv.btn_save.cget("text")) == (
        "桌面预览", "自动截图", "保存一张截图")
    _sw, _sh = sv.winfo_width(), sv.winfo_height()
    assert sv.grab() is True and pump_until(app, lambda: not sv._busy, timeout=5.0)
    app.update_idletasks()
    assert (sv.winfo_width(), sv.winfo_height()) == (_sw, _sh)

    # ⑧ 自动截图：默认开着、间隔可改并记住、保存写的是原图
    sv = ov.shot
    assert sv.v_live.get() is True, "自动截图应默认开启"
    assert abs(sv.interval_seconds() - 0.5) < 1e-9, sv.interval_seconds()
    assert sv._live_id is not None, "连上后应已排定自动截图"
    sv.v_interval.set("1.5")
    assert abs(sv._on_interval_change() - 1.5) < 1e-6
    from oseasy_toolkit.features.preferences import timing as _timing
    assert abs(_timing.get("agent.shot_s") - 1.5) < 1e-6, _timing.get("agent.shot_s")
    out_png = os.path.join(tempfile.mkdtemp(), "shot.png")
    _orig_save = filedialog.asksaveasfilename
    filedialog.asksaveasfilename = lambda **_kw: out_png
    try:
        assert sv.save() is True
        assert os.path.getsize(out_png) > 0
    finally:
        filedialog.asksaveasfilename = _orig_save
    sv.v_interval.set("0.5")          # 恢复默认，别把偏好留给后面的场景
    sv._on_interval_change()

    # ⑨ 提权自检：只读地回身份/构建号，并按 CVE-2026-69451 给结论
    panel.elev_check()
    _log = lambda: panel.log_page.panel.text.get("1.0", "end")  # noqa: E731
    assert pump_until(app, lambda: "CVE-2026-69451" in _log(), timeout=8.0), _log()[-300:]
    _text = _log()
    assert "管理员 是" in _text, _text[-300:]
    assert "受影响" in _text, _text[-300:]
    assert "schtasks" in _text, _text[-300:]   # 管理员但非 SYSTEM：给出无漏洞路线
    # ⑩ SYSTEM 执行：没有 PoC 时只写提示，不弹对话框、不阻塞
    assert panel.btn_elev_run.cget("text") == "SYSTEM 执行"
    panel.elev_run()
    assert pump_until(app, lambda: "没找到" in _log(), timeout=5.0), _log()[-200:]
    assert "fastprox_eop.exe" in _log(), _log()[-200:]
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.files import THIS_PC
    assert pump_until(app, lambda: atab._cur_path == THIS_PC and [atab._entries[r]["name"] for r in atab.tree_files.get_children()] == ["C:"], timeout=8.0), (atab._cur_path, atab._entries)
    atab.tree_files.selection_set(atab.tree_files.get_children()[0]); atab._open_selected()
    assert pump_until(app, lambda: len(atab.tree_files.get_children()) == 3 and atab._cur_path.rstrip("\\").upper() == "C:", timeout=8.0), (atab._cur_path, atab._entries); rows = atab.tree_files.get_children()

    # 双击目录进入，再返回上级
    dirs = [r for r in rows if atab._entries[r]["dir"]]
    assert dirs, "未列出目录"
    atab.tree_files.selection_set(dirs[0])
    atab._open_selected()
    pump(app, 0.8)
    assert atab._cur_path.endswith("sub"), atab._cur_path
    atab._up_dir()
    pump(app, 0.8)
    assert atab._cur_path.rstrip("\\").upper() == "C:", atab._cur_path

    # 下载：选中文件后双击（等价 _download），不需要手填大小
    files = [r for r in atab.tree_files.get_children()
             if not atab._entries[r]["dir"]]
    target_file = [r for r in files
                   if atab._entries[r]["name"] == "hello.txt"][0]
    atab.tree_files.selection_set(target_file)
    save_to = os.path.join(tempfile.mkdtemp(), "got.txt")
    TN.filedialog.asksaveasfilename = lambda **kw: save_to
    atab._open_selected()
    pump(app, 1.5)
    assert os.path.getsize(save_to) == 5000, os.path.getsize(save_to)
    assert "下载完成" in atab.lbl_xfer.cget("text"), atab.lbl_xfer.cget("text")

    # 上传到当前目录（源文件在 Agent 根目录之外，避免自我覆盖）
    src_up = os.path.join(tempfile.mkdtemp(), "payload.bin")
    with open(src_up, "wb") as fh:
        fh.write(b"p" * 300)
    # 上传改为多选（askopenfilenames），替身也要跟着换，否则会弹真对话框把无头测试卡死
    TN.filedialog.askopenfilename = lambda **kw: src_up
    TN.filedialog.askopenfilenames = lambda **kw: (src_up,)
    atab._upload()
    pump(app, 1.5)
    assert os.path.getsize(os.path.join(aroot, "payload.bin")) == 300, \
        os.listdir(aroot)

    # 新建目录 + 删除（含确认）
    app.confirm = lambda *a, **k: True
    atab._ask = lambda title, prompt, initial="": "newdir"
    atab._mkdir()
    pump(app, 1.0)
    assert os.path.isdir(os.path.join(aroot, "newdir")), "mkdir 未生效"
    atab._refresh()
    pump(app, 0.8)
    newrow = [r for r in atab.tree_files.get_children()
              if atab._entries[r]["name"] == "newdir"]
    assert newrow, "刷新后未见 newdir"
    atab.tree_files.selection_set(newrow[0])
    atab._delete()
    pump(app, 1.0)
    assert not os.path.exists(os.path.join(aroot, "newdir")), "delete 未生效"

    # 命令终端：预设填充 + 执行 + 历史
    atab.v_preset.set(atab.AGENT_PRESETS[0][0])
    atab._preset_pick()
    assert atab.v_cmd.get() == "whoami", atab.v_cmd.get()
    atab._exec()
    pump(app, 1.2)
    out = atab.out_text.get("1.0", "end")
    assert "lab\\student" in out, out[-300:]
    atab._hist_up()
    assert atab.v_cmd.get() == "whoami", atab.v_cmd.get()

    # 截图通道
    shot_to = os.path.join(tempfile.mkdtemp(), "s.png")
    TN.filedialog.asksaveasfilename = lambda **kw: shot_to
    atab._shot()
    pump(app, 1.2)
    assert os.path.getsize(shot_to) > 50

    # 目标端模式：默认 PowerShell，切到 Python 后解释器可选
    assert atab.v_mode.get() == "PowerShell", atab.v_mode.get()
    assert str(atab.cb_interp.cget("state")) == "disabled"
    atab.v_mode.set("Python")
    atab._mode_changed()
    assert atab._mode() == "python", atab._mode()
    assert str(atab.cb_interp.cget("state")) == "readonly"
    # 1.26.0：长说明进悬停提示，界面上由折叠区摘要交代当前模式
    assert "Python" in atab.lbl_summary.cget("text"), atab.lbl_summary.cget("text")

    # ---- 1.26.0 布局：命令栏一行 + 高级设置折叠 + 日志常驻 + 进度按需 ----
    # 私有方法在 AgentPanel 上（atab 只是转发属性的外壳）
    panel = atab.agent_panel
    # ① 折叠区默认收起，摘要行交代当前配置
    assert atab.v_adv.get() is False
    assert atab.adv.winfo_manager() == "", "高级设置默认应收起"
    summary = atab.lbl_summary.cget("text")
    assert "端口" in summary and "等待" in summary, summary
    atab.v_adv.set(True)
    panel._toggle_adv()
    # 配置区在 DeployForm 内部用 pack 布局（1.28.1 拆分后），只看「是否显示」
    assert atab.adv.winfo_manager() in ("grid", "pack"), "展开后应显示"
    atab.v_adv.set(False)
    panel._toggle_adv()
    assert atab.adv.winfo_manager() == "", "收起后应隐藏"
    # ② 取消按钮只在投放过程中出现
    assert atab.btn_cancel.winfo_manager() == "", "空闲时取消按钮不该占位"
    panel._show_cancel(True)
    assert atab.btn_cancel.winfo_manager() == "grid"
    panel._show_cancel(False)
    assert atab.btn_cancel.winfo_manager() == ""
    # ⑥ ✕ 是真绑定：点页签上的叉号就能关（不是只有方法能关）
    # 生成的鼠标事件只送给「已经显示出来」的控件：先把 Agent 页切到前台。
    # （Tk 对未映射窗口的事件直接丢弃，这一点踩过一次。）
    app.nb.select(atab)
    atab.nb.select(atab.agent_tab)
    app.update()
    before = [atab.agent_nb.tab(i, "text")
              for i in range(len(atab.agent_nb.tabs()))]
    doomed = panel._new_page("files")
    app.update()
    panel.page_tabs.entry_of(doomed)["close"].event_generate("<Button-1>")
    app.update()
    left = [atab.agent_nb.tab(i, "text") for i in range(len(atab.agent_nb.tabs()))]
    assert left == before, (before, left)      # 点 ✕ 之后回到点之前的那组页签
    # ⑦ 进度条空闲时不占高度
    assert atab.prog.winfo_manager() == "", "空闲进度条仍在布局里"
    assert atab.lbl_xfer.winfo_manager() == ""
    panel.xfer_start("测试传输")
    assert atab.prog.winfo_manager() == "grid"
    assert atab.lbl_xfer.winfo_manager() == "grid"
    panel.xfer_done("完成")
    assert panel._xfer_hide_id is not None, "完成后应安排收起"
    panel._cancel_xfer_hide()
    panel._xfer_hide()
    assert atab.prog.winfo_manager() == "", "进度条收不回去"

    # 解释器路径：Python 模式下可编辑；填了绝对路径就不再提示「去探测」
    assert str(atab.e_py_exe.cget("state")) == "normal"
    atab.v_py_exe.set(r"C:\Python39\python.exe")
    atab._mode_changed()
    assert atab._py_exe() == r"C:\Python39\python.exe", atab._py_exe()
    assert atab.lbl_exe_hint.cget("text") == "", atab.lbl_exe_hint.cget("text")
    # 空提示必须整行撤掉，否则路径与下面勾选框之间会多一条空白带
    # 用 grid_info 而不是 winfo_ismapped：这一页此刻可能没被选中，ismapped 恒为 0
    assert atab.lbl_exe_hint.winfo_manager() == "", "空提示行没有隐藏"
    atab.v_py_exe.set("")
    atab._mode_changed()
    assert "探测" in atab.lbl_exe_hint.cget("text"), atab.lbl_exe_hint.cget("text")
    assert atab.lbl_exe_hint.winfo_manager() == "pack", "有提示时这一行要显示出来"

    # 「探测」必须真的下发探测命令（桩掉 UDP 发送，不依赖真实目标机）
    # 「探测」不再往目标机写文件：本机起收集端口，目标机回传报告后直接弹结论窗
    from oseasy_toolkit.features.udp import mmpc9030 as _S9030
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent import tab as _atabmod
    from oseasy_toolkit.app.gui.dialog.probe import ProbeReportDialog
    _cap = {}

    def _fake_deploy(host, cmd3, **kw):
        _cap["host"] = host
        _cap["cmd3"] = cmd3
        return {"sent": True, "error": None}

    _REPORT = "\r\n".join([
        "WHOAMI=nt authority\\system",
        "IS64PROC=False",
        "PF=C:\\Program Files (x86)",
        "PF64=C:\\Program Files",
        "WHERE_PYTHON=",
        "PY_V=",
        "ENV_PATH=C:\\Windows\\system32",
        "REG_PATH=C:\\Windows\\system32",
        "DIR_PF64=Python39",
        "REG_INSTALL=",
    ])

    class _FakeProbe(object):
        """替身：立刻「收到」一份报告，避免测试真的等 25 秒。"""

        def __init__(self, *a, **k):
            self.report = _REPORT

        def start(self, ip):
            return {"http": 1, "report": 2}

        def cmd3(self, ip):
            return "pwsh-probe-cmd"

        def wait(self, timeout=None):
            return True

        def stop(self):
            pass

    _orig_deploy = _S9030.deploy_agent_cmd3
    _orig_probe = _atabmod.PyProbe
    _S9030.deploy_agent_cmd3 = _fake_deploy
    _atabmod.PyProbe = _FakeProbe
    try:
        atab.v_auth.set(True)
        atab.v_ahost.set("127.0.0.1")
        atab.probe_python()
        pump(app, 0.6)
    finally:
        _S9030.deploy_agent_cmd3 = _orig_deploy
        _atabmod.PyProbe = _orig_probe
    assert _cap.get("host") == "127.0.0.1", _cap
    assert _cap.get("cmd3") == "pwsh-probe-cmd", _cap
    _dlgs = [w for w in app.winfo_children() if isinstance(w, ProbeReportDialog)]
    assert _dlgs, "诊断结果窗口没有自动弹出"
    _dlg = _dlgs[0]
    assert "32 位" in _dlg.summary_text(), _dlg.summary_text()[:200]
    _dlg._copy()
    pump(app, 0.1)
    assert "PF64" in app.clipboard_get(), "复制报告没带上原文"
    _dlg._close()
    pump(app, 0.2)

    atab.v_mode.set("PowerShell")
    atab._mode_changed()
    assert atab._mode() == "powershell"
    assert str(atab.e_py_exe.cget("state")) == "disabled"
    assert str(atab.btn_probe.cget("state")) == "disabled"
    assert str(atab.chk_ps_fallback.cget("state")) == "disabled"
    # 回退开关默认关：Python 模式的意义就是绕开 powershell 报毒
    assert atab.v_ps_fallback.get() is False, atab.v_ps_fallback.get()

    # 断开
    atab.disconnect()
    pump(app, 0.4)
    assert "未连接" in atab.lbl_state.cget("text"), atab.lbl_state.cget("text")
    listener.stop()
    fake.stop()

    # 扫描对话框：合成结果 + 仅 Os-Easy + 回填
    from oseasy_toolkit.app.gui.dialog.scan import ScanDialog
    used = []
    dlg = ScanDialog(app, on_use=lambda hosts: used.extend(hosts),
                     title="selftest", defaults={"demo_rows": []})
    dlg.load_demo([
        {"ip": "10.0.0.2", "mac": "02:00:00:00:00:02", "rtt_ms": 1.2,
         "kind": "os-easy", "detail": "9030:non-vdi", "mmpc": "non-vdi",
         "liss": None, "ports": {}},
        {"ip": "10.0.0.1", "mac": None, "rtt_ms": 3.0,
         "kind": "online", "detail": "", "mmpc": None, "liss": None,
         "ports": {}},
    ])
    pump(app, 0.2)
    assert len(dlg.rows) == 2, dlg.rows
    dlg._select_os_easy()
    assert dlg.selected == {"10.0.0.2"}, dlg.selected

    # 延迟列：亚毫秒写 "<1"，不能显示成 0.0（中文 Windows 的输出解析）
    assert dlg.tree.item("10.0.0.2", "values")[3] == "1.2", \
        dlg.tree.item("10.0.0.2", "values")
    dlg._add_row({"ip": "10.0.0.3", "rtt_ms": 0.0, "kind": "online"})
    assert dlg.tree.item("10.0.0.3", "values")[3] == "<1", \
        dlg.tree.item("10.0.0.3", "values")

    # 「不显示教师机」：结果表里隐藏，扫描目标里也先跳过（1.44.2）
    from oseasy_toolkit.features.home import status as _hs
    _hs.cache_put("teachers", {"count": 1, "ips": ["10.0.0.2"], "channels": [2],
                               "masks": [4], "reason": "ok", "text": "1 台",
                               "at": 1.0, "error": ""})
    try:
        dlg.v_hide_teacher.set(True)
        dlg._apply_filter()
        assert "10.0.0.2" not in dlg.tree.get_children(), dlg.tree.get_children()
        assert "10.0.0.1" in dlg.tree.get_children(), "非教师机不该被隐藏"
        assert dlg._skip_teachers(["10.0.0.2", "10.0.0.3"]) == ["10.0.0.3"]
        dlg.v_hide_teacher.set(False)
        dlg._apply_filter()
        assert "10.0.0.2" in dlg.tree.get_children(), "取消勾选应恢复显示"
        # 没勾选时不改目标列表
        assert dlg._skip_teachers(["10.0.0.2"]) == ["10.0.0.2"]
    finally:
        _hs.cache_clear()

    # 模态 grab 护栏：父窗最小化必须放掉 grab，否则主窗点不动也关不掉
    assert dlg._grab_state == "held", dlg._grab_state
    dlg._release_grab_for_minimize()
    pump(app, 0.1)
    assert dlg._grab_state == "released", dlg._grab_state
    dlg._restore_grab()
    pump(app, 0.1)
    assert dlg._grab_state == "held", dlg._grab_state
    # 主窗口装了看门狗兜底（防止任何遗留 grab 把主窗锁死）
    # 重构后看门狗独立成 shell/watchdog.py 的 GrabWatchdog，定时器 id 在它身上
    assert getattr(app, "grab_watch", None) is not None, "grab 看门狗未装配"
    assert app.grab_watch.after_id is not None, "grab 看门狗未启动"
    assert app.protocol("WM_DELETE_WINDOW"), "主窗口未注册退出协议"

    # 主题化输入框：替代 simpledialog 的老式对话框
    from oseasy_toolkit.app.gui.common.widgets import TextPrompt
    _prompt = TextPrompt(app, "重命名", "新名称", initial="old.txt")
    pump(app, 0.1)
    assert _prompt.var.get() == "old.txt", _prompt.var.get()
    _prompt.var.set("new.txt")
    _prompt._ok()
    pump(app, 0.1)
    assert _prompt.result == "new.txt", _prompt.result
    assert not _prompt.winfo_exists(), "输入框关闭后仍存在"

    # 补丁页：进度条空闲时必须收起（原来那块空凹槽被当成不明控件）
    assert app.patch._prog_visible is False, app.patch._prog_visible
    assert not app.patch.prog.winfo_ismapped(), "空闲进度条仍然可见"
    app.patch._prog_start("应用（2 项）", 2)
    pump(app, 0.1)
    assert app.patch._prog_visible is True, app.patch._prog_visible
    app.patch._prog_finish("完成 2/2")
    pump(app, 0.1)
    assert app.patch.lbl_prog.cget("text") == "完成 2/2"
    app.patch._prog_hide()
    pump(app, 0.1)
    assert app.patch._prog_visible is False, app.patch._prog_visible
    assert not app.patch.prog.winfo_ismapped(), "进度条收不回去"

    # ---- 1.31.0 对话框交互：搜索过滤 / 仅 9030 在线 / 反选 / 排序箭头 / 按钮文案 ----
    assert dlg.use_label == "使用选中", dlg.use_label
    dlg.v_filter.set("10.0.0.2")
    pump(app, 0.05)
    assert dlg._visible_ips() == ["10.0.0.2"], dlg._visible_ips()
    dlg.v_filter.set("")
    dlg.v_only_mppc.set(True)
    dlg._apply_filter()
    pump(app, 0.05)
    assert dlg._visible_ips() == ["10.0.0.2"], dlg._visible_ips()   # 只有它 9030 有应答
    dlg.v_only_mppc.set(False)
    dlg._apply_filter()
    assert len(dlg._visible_ips()) == 3, dlg._visible_ips()
    # 反选只作用于可见项
    dlg.selected = set()
    dlg._select_all(True)
    assert len(dlg.selected) == 3, dlg.selected
    dlg._invert()
    assert dlg.selected == set(), dlg.selected
    # 表头排序箭头：点一次 ip 列后应出现 ▲/▼
    dlg._sort_by("ip")
    assert dlg.tree.heading("ip", "text").endswith(("▲", "▼")), \
        dlg.tree.heading("ip", "text")
    dlg._select_os_easy()
    assert dlg.selected == {"10.0.0.2"}, dlg.selected

    dlg._use()
    pump(app, 0.1)
    assert used == ["10.0.0.2"], used

    # ---- 批量连接：按钮打开扫描对话框，选中项交给投放 ----
    from oseasy_toolkit.app.gui.dialog import scan as _scanmod
    _orig_dlg = _scanmod.ScanDialog
    _cap = {}

    class _FakeDialog(object):
        def __init__(self, parent, on_use, title="", defaults=None, use_label=""):
            _cap.update(on_use=on_use, title=title, defaults=defaults or {},
                        use_label=use_label)

    _scanmod.ScanDialog = _FakeDialog
    _orig_batch = panel._deploy_batch
    _batched = []
    panel._deploy_batch = lambda hosts, plan: _batched.append(list(hosts))
    try:
        atab.v_auth.set(True)
        panel.batch_connect()
        pump(app, 0.1)
        assert _cap.get("use_label") == "连接选中", _cap
        assert "批量连接" in _cap.get("title", ""), _cap
        assert _cap.get("defaults", {}).get("mode") == "udp9030", _cap
        _cap["on_use"](["10.9.9.1", "10.9.9.2"])
        pump(app, 0.1)
        assert _batched == [["10.9.9.1", "10.9.9.2"]], _batched
    finally:
        _scanmod.ScanDialog = _orig_dlg
        panel._deploy_batch = _orig_batch

    # 9030 页「安全探测」必须立刻返回：旧实现主线程连发 3 次、每次等满 1.5 s，
    # 界面会整段假死约 4.5 s（用户报告的"突然卡死几秒"）。
    import socket as _socket
    from oseasy_toolkit.features.udp import mmpc9030 as _M9030
    _srv = _socket.socket(_socket.AF_INET, _socket.SOCK_DGRAM)
    _srv.bind(("127.0.0.1", 19044))
    _stop = threading.Event()

    def _serve():
        _srv.settimeout(0.2)
        while not _stop.is_set():
            try:
                _d, _peer = _srv.recvfrom(4096)
            except _socket.timeout:
                continue
            except OSError:
                # 收尾时 socket 可能已被关闭，正常退出，不算失败
                break
            try:
                _srv.sendto(b"vdi", _peer)
            except OSError:
                break

    threading.Thread(target=_serve, daemon=True).start()
    _old_port = _M9030.UDP_PORT
    _M9030.UDP_PORT = 19044
    try:
        net_tab = None
        for _v in vars(app).values():
            if _v.__class__.__name__ == "Mmpc9030Tab":
                net_tab = _v
        assert net_tab is not None, "找不到 9030 页"
        net_tab.v_target.set("127.0.0.1")
        net_tab.v_auth.set(True)
        net_tab.log.clear()
        pump(app, 0.1)
        # 「安全探测」只保留预设组合里的那一个：点下去必须立刻返回（不阻塞主线程），
        # 三条查询在后台依次发完并回日志。
        _t0 = time.time()
        net_tab.run_preset("probe")
        _elapsed = time.time() - _t0
        assert _elapsed < 0.5, "预设「安全探测」阻塞主线程 %.2f s" % _elapsed
        pump(app, 1.8)
        _dump = net_tab.log.dump()
        assert "desktop-type" in _dump and "terminal-mac" in _dump, _dump[-500:]
        assert "vdi" in _dump, _dump[-400:]
        assert "预设「安全探测组合」完成" in _dump, _dump[-500:]
    finally:
        _M9030.UDP_PORT = _old_port
        _stop.set()
        _srv.close()

    # ---- 投放失败要立刻收尾：9030 没监听时不许进入「等待反连」----
    # 用假的 deploy_agent_cmd3 造一个「由于目标计算机积极拒绝，无法连接」的结果，
    # 走真实的 TargetView.deploy → _deploy_sent：状态必须落到失败、服务必须回收、
    # 也不许留下倒计时线程。旧实现在这里会白等 max(10, wait) 秒。
    _fake = {"host": "192.0.2.77", "port": 9030, "sent": True, "replies": [],
             "cmd3": "fake", "kind": "refused",
             "error": "recv: [WinError 10061] 由于目标计算机积极拒绝，无法连接。"}
    _orig_dep = _S9030.deploy_agent_cmd3
    _S9030.deploy_agent_cmd3 = lambda host, cmd3, **kw: dict(_fake, host=host)
    _view = None
    try:
        _view = panel._new_target("192.0.2.77")
        _view.log_page.clear()
        _t0 = time.time()
        _view.deploy({"host": "192.0.2.77", "ip": "127.0.0.1", "http": 0,
                      "rev": 0, "wait": 120, "mode": "powershell",
                      "interp": "auto", "py_exe": "", "ps_fallback": False})
        _landed = pump_until(app, lambda: _view.state == "failed", 8)
        _dt = time.time() - _t0
        assert _landed, ("投放没有落到失败态：state=%s text=%s"
                         % (_view.state, _view.state_text))
        assert "9030" in _view.state_text, _view.state_text
        assert _dt < 6, "失败结论用了 %.1fs（是不是又在等反连？）" % _dt
        # 1.29.0：服务端是所有目标共用的共享通道，投放失败**不能**把它关掉
        # （关掉等于把所有在线目标的监听一起拔了），只要求没有进入倒计时。
        assert _view.session is panel.hub, "失败后应仍指向共享通道"
        assert panel.hub is not None and panel.hub.running, "共享通道被误关了"
        _dump2 = _view.log_page.panel.dump()
        assert "没有监听" in _dump2 and "MMPC" in _dump2, _dump2[-600:]
    finally:
        _S9030.deploy_agent_cmd3 = _orig_dep
        if _view is not None and _view in panel._targets:
            panel._remove_target(_view)
        pump(app, 0.1)

    # ---- 断线后脚本自己回来：弹窗问是否恢复；拒绝 = 主动断开（发 BYE 清理）----
    from fixtures.fake_agent import TINY_PNG

    class _Stub(object):
        """冒充一条从共享通道回连的 Agent（只提供界面会用到的那几个方法）。"""

        def __init__(self, host="PC-RECOVER"):
            self.host = host
            self.greeting = "HELLO LAB\student|1|" + host
            self.greeting_info = {"note": "LAB\student|1|" + host,
                                  "host": host, "version": 3, "user": "LAB\student"}
            self.peer = ("10.0.0.9", 50000)
            self.byed = 0
            self.closed = 0
            self.alive = True

        def bye(self, wait=1.5):
            self.byed += 1
            return True

        def close(self):
            self.closed += 1

        def ping(self, timeout=3.0):
            return True

        def info(self):
            return ["LAB\\student", "1", self.host, "Windows 10 Pro"]

        def pwd(self):
            return "C:\\"

        def shot(self):
            return TINY_PNG

    # 路由按**对端 IP**匹配（1.30.2），所以目标 host 用 IP，计算机名只当别名
    _rec = panel._new_target("10.0.0.9")
    _rec._set_state("lost", "● 已断开（等待脚本重连）", "#b00020")
    _saved_confirm = panel.confirm
    try:
        _st = _Stub()
        panel.confirm = lambda text: True          # 接受恢复
        panel._route_agent(_st)
        pump(app, 0.6)
        assert _rec.online and _rec.agent is _st, "接受恢复后没接上"
        assert "已连接" in _rec.state_text, _rec.state_text

        # 再断一次，这次拒绝：必须发 BYE（= 通知目标端清理退出）
        _rec._on_lost()
        pump(app, 0.2)
        _st2 = _Stub()
        panel.confirm = lambda text: False
        panel._route_agent(_st2)
        pump(app, 0.6)
        assert _st2.byed == 1, "拒绝恢复没有发 BYE（脚本会一直重连）"
        assert _rec.state == "cancelled", _rec.state

        # ---- 首次回连必须静默接上：那是正常握手，不是恢复请求 ----
        _first = panel._new_target("10.9.1.5")
        _first._expect_agent = True
        _first._set_state("waiting", "● 等待反连…", "#b26a00")
        _st3 = _Stub("PC-FIRST")
        _st3.peer = ("10.9.1.5", 51000)
        _calls = {"n": 0}

        def _no_confirm(text):
            _calls["n"] += 1
            return True

        panel.confirm = _no_confirm
        panel._route_agent(_st3)
        pump(app, 0.4)
        assert _calls["n"] == 0, "首次回连弹了窗（不该弹）"
        assert _first.online and _first.agent is _st3, "首次回连没有静默接上"
        if _first in panel._targets:
            panel._remove_target(_first)
        panel.confirm = lambda text: False
        pump(app, 0.1)
    finally:
        panel.confirm = _saved_confirm
        if _rec in panel._targets:
            panel._remove_target(_rec)
        pump(app, 0.1)

    # ---- 一键连接全部：扫 9030 在线设备 → 逐台投放 ----
    # 一键连接全部在 HubMixin 里（1.29.0 从 tab.py 拆出）：补丁要打在真正用它的模块上
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent import hubui as _atab2
    _saved_scan = _atab2.scan_lan
    _saved_dep2 = _S9030.deploy_agent_cmd3
    _deployed = []

    def _fake_scan(mode="udp9030", **kw):
        rows = [{"ip": "10.9.0.11", "evidence": ["mmpc"], "mmpc": "vdi"},
                {"ip": "10.9.0.12", "evidence": ["mmpc", "liss"], "mmpc": "vdi"},
                {"ip": "10.9.0.13", "evidence": ["icmp"]}]     # 只有 ICMP：不能投
        # 再加 10 台 9030 在线，验证「不被 8 台上限截断」（1.30.2 现场 bug）
        rows.extend({"ip": "10.9.0.%d" % n, "evidence": ["mmpc"], "mmpc": "vdi"}
                    for n in range(20, 30))
        return rows

    _atab2.scan_lan = _fake_scan
    _S9030.deploy_agent_cmd3 = lambda host, cmd3, **kw: (
        _deployed.append(host) or
        {"host": host, "port": 9030, "sent": True, "replies": [], "cmd3": cmd3,
         "kind": "refused", "error": "refused"})
    try:
        atab.v_auth.set(True)
        panel.deploy_all()
        _want = 12          # 2 台 + 10 台（只有 ICMP 的那台不投）
        pump_until(app, lambda: len(set(_deployed)) >= _want, 40)
        assert len(set(_deployed)) == _want, (_want, sorted(set(_deployed)))
        _hosts = sorted(one.host for one in panel._targets if one.host)
        for n in list(range(11, 13)) + list(range(20, 30)):
            want = "10.9.0.%d" % n
            assert want in _hosts, (want, _hosts)
        assert "10.9.0.13" not in _hosts, "只有 ICMP 的机器不该被投"
    finally:
        _atab2.scan_lan = _saved_scan
        _S9030.deploy_agent_cmd3 = _saved_dep2
        for one in list(panel._targets):
            if (one.host or "").startswith("10.9.0.") and one in panel._targets:
                panel._remove_target(one)
        pump(app, 0.2)
