# -*- coding: utf-8 -*-
"""Agent 文件浏览 / 终端 / 图标 / 多页签 / 多目标：上一层按钮位置、目录递归下载、失败可见、历史上限、路径一致性、图标退化、多页签与批量操作、多目标并存。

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

# 多目标段要自己起监听与假 Agent（这两样原本在 Agent 连接场景里 import）
from fixtures.fake_agent import FakeAgent  # noqa: E402
from oseasy_toolkit.features import agent as A  # noqa: E402

def run(app):
    """见模块说明。"""
    atab = app.mmpc
    panel = atab.agent_panel
    # ---- 文件浏览：↑ 在路径左侧 + 目录下载走递归 + 失败要可见 ----
    # 1.28.3：默认只开「信息概览」，终端与文件窗格按需补（ensure_page 就是那个入口）
    files = atab.agent_panel.ensure_page("files")
    assert files.btn_up.winfo_manager() == "grid"
    up_col = int(files.btn_up.grid_info()["column"])
    path_col = int(files.e_path.grid_info()["column"])
    assert up_col < path_col, ("向上一层按钮应在路径左侧（资源管理器样式）", up_col, path_col)
    assert files.btn_up.cget("text").strip().endswith("上一层")

    # 目录下载：旧版对目录调单文件下载，size=0 → 立刻「成功」，用户拿到 0 字节空文件
    seen = {}

    class _FakeDirAgent(object):
        alive = True

        def download_dir(self, remote, local, progress=None, cancel=None):
            seen.update(remote=remote, local=local)
            return 2, 1234

    _real_agent = files.host.agent
    files.host.agent = _FakeDirAgent()
    # 列表还没加载过时 _cur_path 是空的，_synced_path() 会拒绝操作（这是产品行为，
    # 为的是「别按列表里的旧路径去删新目录下的同名文件」）。这里显式给一个已同步目录。
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.files import norm_remote
    files.v_remote_path.set("C:/Windows")
    files._cur_path = norm_remote(files.v_remote_path.get())
    _askdir = filedialog.askdirectory
    filedialog.askdirectory = lambda **_k: tempfile.mkdtemp(prefix="oseasy_dl_")
    try:
        files._entries = {"d1": {"name": "sub", "size": 0, "ticks": 0, "dir": True}}
        files.tree.delete(*files.tree.get_children())
        files.tree.insert("", "end", iid="d1", text=" sub", values=("目录", ""))
        files.tree.selection_set("d1")
        files.download()
        pump_until(app, lambda: bool(seen), timeout=5.0)
        assert seen.get("remote", "").endswith("sub"), seen
        assert os.path.isdir(os.path.dirname(seen["local"])), seen
    finally:
        filedialog.askdirectory = _askdir
        files.host.agent = _real_agent

    # 操作失败必须有可见提示（红字 + 日志），不能只静默
    files.show_error("测试：拒绝访问")
    assert "拒绝访问" in files.lbl.cget("text")
    assert str(files.lbl.cget("foreground")) == "#b00020"
    files._op_failed("删除", r"C:\tmp\x", "拒绝访问。")
    assert "删除失败" in files.lbl.cget("text")
    assert "没有权限" in files.lbl.cget("text"), files.lbl.cget("text")

    # ---- 命令终端：失败要可见 + 历史有上限（1.23.4）----
    cmd = atab.agent_panel.ensure_page("cmd")
    cmd.clear()
    cmd.v_cmd.set("whoami")
    cmd.host.agent = _FakeDirAgent()   # 下面换成会抛错的替身

    class _BoomAgent(object):
        alive = True

        def exec_cmd(self, text):
            raise IOError("模拟：远端执行失败")

    files.host.agent = _BoomAgent()
    cmd._exec()
    pump_until(app, lambda: "[错误]" in cmd.out_text.get("1.0", "end"), timeout=5.0)
    out = cmd.out_text.get("1.0", "end")
    assert "[错误]" in out and "远端执行失败" in out, out[-200:]

    # 历史裁剪：超过 CMD_HISTORY_MAX 后只留最近的，且 ↑ 仍能取到内容
    from oseasy_toolkit.config import limits as _lim
    cmd._hist = []
    for i in range(_lim.CMD_HISTORY_MAX + 17):
        cmd._remember("cmd%d" % i)
    assert len(cmd._hist) == _lim.CMD_HISTORY_MAX, len(cmd._hist)
    assert cmd._hist[-1] == "cmd%d" % (_lim.CMD_HISTORY_MAX + 16)
    assert cmd._hist_pos == len(cmd._hist)
    cmd._hist_up()
    assert cmd.v_cmd.get() == cmd._hist[-1], cmd.v_cmd.get()

    # ---- 文件浏览：路径框改了但没刷新时，操作必须被拦下（否则会动错目录）----
    files.host.agent = _real_agent
    files._cur_path = "C:/old"
    files.v_remote_path.set("D:/new")
    files.tree.delete(*files.tree.get_children())
    files._entries = {"x1": {"name": "a.txt", "size": 1, "ticks": 0, "dir": False}}
    files.tree.insert("", "end", iid="x1", text=" a.txt", values=("1 B", ""))
    files.tree.selection_set("x1")
    assert files._synced_path() is None, "路径与列表不一致时必须拒绝操作"
    assert "刷新" in files.lbl.cget("text"), files.lbl.cget("text")

    # ---- 文件图标（Q1 方案 A）：树列 + 名称在 #0 + 图标可退化 ----
    t = files.tree
    show = str(t.cget("show"))
    assert "tree" in show and "headings" in show, show
    assert t.heading("#0", "text") == "名称"
    assert tuple(t.cget("columns")) == ("size", "mtime"), t.cget("columns")
    icons = files.icons
    assert hasattr(icons, "get") and hasattr(icons, "count")
    # 非 Windows：必须「没有图标但一切正常」，不能抛异常、不能挡住列目录
    if sys.platform != "win32":
        assert icons.enabled is False
        assert icons.get({"name": "a.txt"}) is None
        assert icons.get({"name": "d", "dir": True}) is None
    else:
        img = icons.get({"name": "a.txt"})
        assert img is not None and int(img.width()) >= 16, img
        # 同一扩展名必须复用同一个对象：PhotoImage 被回收后图标会整片消失
        assert icons.get({"name": "b.txt"}) is img
    # 图标挂上去之后，条目文字仍在 #0（不能把名字丢给已删除的 name 列）
    files.tree.insert("", "end", iid="ic1", text=" readme.txt",
                      image=icons.get({"name": "readme.txt"}) or "",
                      values=("1 B", ""))
    assert files.tree.item("ic1", "text").strip() == "readme.txt"
    assert files.tree.item("ic1", "values")[0] == "1 B"

    # ---- 多标签页 / 多选 / 拖入（1.27.0）----
    panel = atab.agent_panel
    files = panel.ensure_page("files")
    # ① 多开：新建一个终端页签，页签数与计数都要跟着涨
    n_pages, n_tabs = len(panel._pages), len(panel.agent_nb.tabs())
    panel._new_page("cmd")
    app.update()
    assert len(panel._pages) == n_pages + 1, panel._pages
    assert len(panel.agent_nb.tabs()) == n_tabs + 1
    cur = panel.agent_nb.tab(panel.agent_nb.index("current"), "text")
    assert cur.startswith("终端"), cur
    assert "终端 2" in panel.lbl_pages.cget("text"), panel.lbl_pages.cget("text")
    # 再新开一个文件浏览页，当前页应是它，且能单独刷新
    panel._new_page("files", select=True)
    app.update()
    assert panel._current_page("files") is not None
    assert "文件浏览 2" in panel.lbl_pages.cget("text")
    # 关掉当前页回到原状
    panel._close_current()
    app.update()
    panel._close_current()
    app.update()
    assert len(panel._pages) == n_pages, panel._pages
    # ② 多选：塞两行固定的条目再选中（不依赖前面步骤把列表刷成了什么样），
    #    _selected_entries 要全给出来，灰字提示支持批量操作
    files._cur_path = "C:" + chr(92)
    files.v_remote_path.set(files._cur_path)
    files.tree.delete(*files.tree.get_children())
    files._entries = {
        "m1": {"name": "x1.txt", "size": 1, "ticks": 0, "dir": False},
        "m2": {"name": "x2.txt", "size": 2, "ticks": 0, "dir": False},
    }
    for iid, one in files._entries.items():
        files.tree.insert("", "end", iid=iid, text=" " + one["name"],
                          values=("1 B", ""))
    files.tree.selection_set(("m1", "m2"))
    app.update()
    assert len(files._selected_entries()) == 2, files._selected_entries()
    assert "已选 2 项" in files.lbl.cget("text"), files.lbl.cget("text")
    # ③ 批量删除：确认只弹一次，RM 调两次
    rm_calls = []

    class _RecAgent(object):
        alive = True

        def op(self, name, *paths):
            rm_calls.append((name,) + paths)
            return "OK"

        def ls(self, path):
            return []

        def stat(self, path):
            return {"path": path, "size": 0, "ticks": 0, "dir": False}

    real_agent, real_confirm = files.host.agent, files.host.confirm
    files.host.agent = _RecAgent()
    files.host.confirm = lambda text: True
    try:
        files.delete()
        assert pump_until(app, lambda: len(rm_calls) >= 2, timeout=6.0), rm_calls
        assert [one[0] for one in rm_calls] == ["RM", "RM"], rm_calls
    finally:
        files.host.agent, files.host.confirm = real_agent, real_confirm
    # ④ 拖入：接口必须在；非 Windows 时 drop_ready=False，但逻辑照样跑（= 批量上传）
    assert hasattr(files, "drop_ready")
    drop_dir = tempfile.mkdtemp(prefix="oseasy_drop_")
    dropped = os.path.join(drop_dir, "dropped.txt")
    with open(dropped, "wb") as fh:
        fh.write(b"d" * 10)
    put_calls = []

    class _PutAgent(object):
        alive = True

        def put_file(self, local, remote, progress=None, cancel=None):
            put_calls.append(remote)
            return os.path.getsize(local)

        def ls(self, path):
            return []

    real_put = files.host.agent
    files.host.agent = _PutAgent()
    files.v_remote_path.set(files._cur_path)
    try:
        files._on_files_dropped([dropped])
        assert pump_until(app, lambda: bool(put_calls), timeout=6.0), put_calls
        assert put_calls[0].endswith("dropped.txt"), put_calls
    finally:
        files.host.agent = real_put
        shutil.rmtree(drop_dir, ignore_errors=True)

    # ---- 多目标并存（1.28.0）：两个目标同时在线，互不顶替 ----
    # 前面的步骤已经断开并停掉了第一条连接，这里先让当前目标重新上线，
    # 才有「两台同时在线」可比。
    l1 = A.AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    root1 = tempfile.mkdtemp()
    with open(os.path.join(root1, "one.txt"), "wb") as fh:
        fh.write(b"o" * 1024)
    fake1 = FakeAgent(root1, greeting="HELLO LAB\\student|1|LAB-PC001").connect(
        "127.0.0.1", l1.port)
    assert l1.wait(5), "第一个假 Agent 未连入"
    first = panel._view
    first.host = "10.13.0.57"
    panel._sync_row(first)
    panel._agent_ready(l1.agent)
    pump(app, 1.0)
    assert first.online, "第一个目标没有上线"

    l2 = A.AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    root2 = tempfile.mkdtemp()
    with open(os.path.join(root2, "two.txt"), "wb") as fh:
        fh.write(b"t" * 1024)
    fake2 = FakeAgent(root2, greeting="HELLO LAB\\student|2|LAB-PC002").connect(
        "127.0.0.1", l2.port)
    assert l2.wait(5), "第二个假 Agent 未连入"
    # 新建目标并把第二条连接塞进去（与真实投放走同一条回调链）
    panel._new_target("10.13.0.99")
    app.update()
    assert len(panel._targets) == 2, panel._targets
    second = panel._view
    assert second is not first
    panel._agent_ready(l2.agent)
    pump(app, 1.2)
    assert second.online, "第二个目标没有上线"
    # 关键：新目标上线不能把旧目标的连接顶掉
    assert first.online, "新目标上线把旧目标顶掉了"
    rows = panel.tree_targets.get_children()
    assert len(rows) == 2, rows
    assert "已连接" in panel.tree_targets.item(rows[0], "values")[0], \
        panel.tree_targets.item(rows[0], "values")
    assert "已连接" in panel.tree_targets.item(rows[1], "values")[0], \
        panel.tree_targets.item(rows[1], "values")
    # 页签集合与终端内容各归各的：切回去不该看到另一台的输出
    assert second.agent is not first.agent
    panel._select_target(first.iid)
    app.update()
    assert panel._view is first
    assert "已连接" in atab.lbl_state.cget("text"), atab.lbl_state.cget("text")
    first_cmd = first.ensure_page("cmd")
    assert panel.cmd_page is first_cmd
    panel._select_target(second.iid)
    app.update()
    # 切到哪台就看哪台的终端：面板上的 cmd_page 跟着当前目标走（每目标一套页签）
    second_cmd = second.ensure_page("cmd")
    assert panel.cmd_page is second_cmd and second_cmd is not first_cmd
    # 断开当前目标：只影响它，另一个仍然在线
    atab.disconnect()
    pump(app, 1.0)
    assert "未连接" in atab.lbl_state.cget("text"), atab.lbl_state.cget("text")
    assert first.online, "断开一个目标时把另一个也断了"
    # 关闭当前目标：条目与页签一起消失，列表里只剩一个
    panel.close_current()
    pump(app, 0.6)
    assert len(panel._targets) == 1, panel._targets
    assert len(panel.tree_targets.get_children()) == 1
    assert panel._view is first
    # 收尾：把剩下的目标也断开，后面的挂载用例要靠「没有 Agent」判定缺前置
    atab.disconnect()
    pump(app, 0.8)
    assert panel.agent is None, panel.agent
    l1.stop()
    l2.stop()
    fake1.stop()
    fake2.stop()

    # ---- 「此电脑」虚拟根（协议版本 4 的 DRIVES）----
    # 初始视图是「此电脑」，列出目标机可用磁盘；双击/回车进入盘根；盘根按 ↑ 回此电脑；
    # 此电脑下文件操作必须拒绝并给出清晰提示（不弹对话框、不动盘根）。
    import base64 as _b64
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.files import THIS_PC
    from oseasy_toolkit.features.agent.templates import PROTO_VERSION
    l3 = A.AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    root3 = tempfile.mkdtemp(prefix="oseasy_pc_")
    os.makedirs(os.path.join(root3, "sub"))
    with open(os.path.join(root3, "a.txt"), "wb") as fh:
        fh.write(b"a" * 8)
    hello = "HELLO3 " + _b64.b64encode(
        ("%d|lab\\student|1|LAB-PC003" % PROTO_VERSION).encode("utf-8")
    ).decode("ascii")
    fake3 = FakeAgent(root3, greeting=hello,
                      drives=["C:\\", "D:\\"]).connect("127.0.0.1", l3.port)
    assert l3.wait(5), "第三个假 Agent 未连入"
    first3 = panel._view
    panel._agent_ready(l3.agent)
    pump(app, 0.6)
    assert first3.online, "第三个目标没有上线"
    f3 = first3.files_page or first3.ensure_page("files")
    f3.v_remote_path.set(THIS_PC)
    first3._loaded_files.discard(f3)
    first3.page_tabs.select(f3)
    f3.refresh(initial=True)
    assert pump_until(app, lambda: f3._cur_path == THIS_PC
                      and len(f3._entries) == 2, timeout=8.0), (
                          f3._cur_path, f3._entries)
    rows = f3.tree.get_children()
    assert [f3._entries[r]["name"] for r in rows] == ["C:", "D:"], f3._entries
    assert f3.tree.item(rows[0], "values")[0] == "磁盘"
    # 双击/回车进入 C 盘根
    f3.tree.selection_set(rows[0])
    f3._open_selected()
    assert pump_until(app, lambda: f3._cur_path == "C:" + chr(92)
                      and len(f3._entries) == 2, timeout=8.0), (
                          f3._cur_path, f3._entries)
    assert sorted(e["name"] for e in f3._entries.values()) == ["a.txt", "sub"]
    # 盘根按 ↑ 回到「此电脑」
    f3.up_dir()
    assert pump_until(app, lambda: f3._cur_path == THIS_PC
                      and len(f3._entries) == 2, timeout=8.0), (
                          f3._cur_path, f3._entries)
    # 此电脑下拒绝文件操作：不弹对话框、不调 Agent 操作，给清晰提示
    calls = []
    real_ask, real_confirm = first3.ask, first3.confirm
    real_save = filedialog.asksaveasfilename
    real_open = filedialog.askopenfilenames
    real_dir = filedialog.askdirectory
    first3.ask = lambda *a, **k: calls.append("ask") or ""
    first3.confirm = lambda *a, **k: calls.append("confirm") or False
    filedialog.asksaveasfilename = lambda *a, **k: calls.append("save") or ""
    filedialog.askopenfilenames = lambda *a, **k: calls.append("open") or ()
    filedialog.askdirectory = lambda *a, **k: calls.append("dir") or ""
    try:
        rows = f3.tree.get_children()
        f3.tree.selection_set(rows[0])
        for fn in (f3.download, f3.upload, f3.mkdir, f3.rename,
                   f3.copy_to, f3.delete):
            fn()
            assert not calls, (fn.__name__, calls)
            assert "此电脑" in f3.lbl.cget("text"), (fn.__name__,
                                                   f3.lbl.cget("text"))
    finally:
        first3.ask, first3.confirm = real_ask, real_confirm
        filedialog.asksaveasfilename = real_save
        filedialog.askopenfilenames = real_open
        filedialog.askdirectory = real_dir
    atab.disconnect()
    pump(app, 0.6)
    assert panel.agent is None, panel.agent
    l3.stop()
    fake3.stop()
    shutil.rmtree(root3, ignore_errors=True)
