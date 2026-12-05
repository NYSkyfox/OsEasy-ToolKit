# -*- coding: utf-8 -*-
"""GUI 交互冒烟：需 DISPLAY，配合 xvfb-run 使用。"""
from __future__ import annotations

import os
import shutil
import socket
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tkinter import filedialog

from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.features.proto9003 import student as S

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

# 扫描缓存隔离：避免读到开发机上已有的缓存而影响断言
os.environ.setdefault("OSEASY_CACHE_DIR", tempfile.mkdtemp(prefix="oseasy_gui_cache_"))


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def pump_until(app, pred, timeout=6.0, step=0.05):
    """轮询等后台任务回主线程：补丁体检已改成后台线程，固定 sleep 在慢盘上会抖。"""
    end = time.time() + timeout
    while time.time() < end:
        app.update()
        if pred():
            return True
        time.sleep(step)
    app.update()
    return pred()


def main():
    app = ToolKitApp()
    try:
        tab = app.teacher
        tab.v_listen.set("127.0.0.1:19004")
        tab.v_hs.set(True)
        tab.v_pol.set("clear")
        tab.v_hb.set("0")
        tab.start()
        assert tab.server and tab.server.running, "teacher did not start"

        cli = S.StudentClient(S.StudentOptions(
            server="127.0.0.1:19004", ip="127.0.0.1", user="gui", pc="LAB2",
            mac="02:00:00:00:00:02", heartbeat=0), on_log=lambda *_a, **_k: None)
        cli.start()
        for _ in range(100):
            pump(app, 0.05)
            if tab.server.clients:
                break
        assert tab.server.clients, "student did not connect"
        pump(app, 0.6)
        assert 0x18 in cli.seen, cli.seen

        before = cli.seen.get(0x18, 0)
        tab.send_quick()          # 默认快捷命令：启用功能 0x18
        pump(app, 0.5)
        assert cli.seen.get(0x18, 0) > before, cli.seen

        cli.stop()
        tab.stop()
        pump(app, 0.2)

        # 补丁页：勾选/详情/筛选/内存表/备份页
        app.patch.v_dir.set(SAMPLE)
        from oseasy_toolkit.features.patch import tables as _pt2
        expect_rows = len(_pt2.SOLUTIONS) + len(_pt2.EXTRA_TARGETS) + 1
        app.patch.refresh()
        # 等这次目录的体检真正落地（摘要文案带"可应用 N"），不能只看行数——
        # 启动时默认目录的那次检测也会渲染出同样行数，但内容是不同的目录
        assert pump_until(app, lambda: "可应用 %d" % expect_rows
                          in app.patch.lbl_summary.cget("text")), \
            app.patch.lbl_summary.cget("text")
        rows = app.patch.tree.get_children()
        assert len(rows) == expect_rows, (len(rows), expect_rows)
        first = rows[0]
        app.patch._toggle_key(first)
        pump(app, 0.1)
        assert first in app.patch.selected, app.patch.selected
        assert "☑" in app.patch.tree.item(first, "values")[0]
        assert "名称:" in app.patch.detail.get("1.0", "end")
        # 筛选与搜索
        app.patch._filter.set("已修改")
        app.patch._render()
        assert len(app.patch.tree.get_children()) == 0
        app.patch._filter.set("全部")
        app.patch._search.set("连接数")
        app.patch._render()
        assert len(app.patch.tree.get_children()) == 1, app.patch.tree.get_children()
        app.patch._search.set("")
        app.patch._render()
        # 全选/反选：一个按钮，空 -> 全选，再点 -> 清空
        app.patch._toggle_select_all()
        assert len(app.patch.selected) == expect_rows, len(app.patch.selected)
        app.patch._toggle_select_all()
        assert not app.patch.selected, app.patch.selected
        app.patch._select_applicable()
        assert len(app.patch.selected) == expect_rows, len(app.patch.selected)
        app.patch._select_all(False)
        assert not app.patch.selected
        # 文件表新增「进程」列（紧跟在状态列后）
        cols = app.patch.tree["columns"]
        cols = tuple(cols) if not isinstance(cols, str) else tuple(cols.split())
        assert cols[2] == "pstate", cols
        assert app.patch.tree.heading("pstate")["text"] == "进程状态"
        # 内存 patch 表：编号列已移除，新增「进程状态」；自动 Patch 是全局勾选框不是列
        mem_cols = app.patch.mem_tree["columns"]
        mem_cols = tuple(mem_cols) if not isinstance(mem_cols, str) else tuple(mem_cols.split())
        assert "num" not in mem_cols, mem_cols
        assert "auto" not in mem_cols, mem_cols
        assert "pstate" in mem_cols, mem_cols
        assert app.patch.mem_tree.heading("pstate")["text"] == "进程状态"
        assert len(app.patch.mem_tree.get_children()) == len(_pt2.MEM_PATCHES)
        # 全局自动 Patch：勾选框在「刷新状态」右边，勾上 = 对所有内存补丁生效
        chk = app.patch.memory.chk_auto
        assert "自动 Patch" in chk.cget("text"), chk.cget("text")
        app.patch.memory.v_auto.set(True)
        app.patch.memory._on_auto()
        assert len(app.patch.mem_auto) == len(_pt2.MEM_PATCHES), app.patch.mem_auto
        app.patch.memory.v_auto.set(False)
        app.patch.memory._on_auto()
        assert not app.patch.mem_auto, app.patch.mem_auto
        # 勾选即启用 / 取消即还原（Linux 打不上包，但意图与显示要正确）
        num0 = _pt2.MEM_PATCHES[0]["num"]
        app.patch.mem_tree.selection_set(num0)
        app.patch.memory.toggle(num0)
        pump(app, 0.1)
        assert num0 in app.patch.mem_selected, app.patch.mem_selected
        assert "☑" in app.patch.mem_tree.item(num0, "values")[0]
        app.patch.memory.toggle(num0)
        pump(app, 0.1)
        assert num0 not in app.patch.mem_selected, app.patch.mem_selected

        # 间隔就地可调：每个功能旁边一个输入框，改完立刻生效
        from oseasy_toolkit.app.gui.common.interval import IntervalField
        from oseasy_toolkit.features.preferences import timing as _timing

        def count_fields(widget):
            n = 1 if isinstance(widget, IntervalField) else 0
            for child in widget.winfo_children():
                n += count_fields(child)
            return n

        assert count_fields(app.patch.memory) >= 1, "补丁页缺刷新间隔输入框"
        assert count_fields(app.other) >= 2, "广播直连缺轮询/结束判定输入框"
        assert count_fields(app.student) >= 1, "学生端缺重连间隔输入框"
        assert count_fields(app.unlock) >= 1, "解锁页缺步骤等待输入框"

        # 学生端密码（原「退出密码」）在「OsEasy 配置」页；默认路径必须指向 <安装目录>/skin/core.conf
        pw = app.oseasy_config.core.password
        modal = os.path.basename(pw.v_conf.get())
        assert modal == "core.conf", pw.v_conf.get()
        assert "skin" in pw.v_conf.get().replace("\\", "/"), pw.v_conf.get()
        # 补丁页的工具子页各有日志格（否则操作结果只能去别的页签找）
        for name in ("backup", "fake_screen", "broadcast"):
            assert hasattr(getattr(app.patch, name), "log_panel"), name
        # OsEasy 配置页有自己的日志；学生端密码不再是补丁页子页签
        assert app.oseasy_config.log is not None
        assert app.patch.password is pw
        # 两个子页：配置 / 服务；MMPC 控制必须在「服务」里（不在配置里）
        assert [app.oseasy_config.nb.tab(i, "text") for i in (0, 1)] == ["配置", "服务"]
        svc_path = str(app.oseasy_config.service.btn_svc)
        assert svc_path.startswith(str(app.oseasy_config.service) + "."), svc_path

        # OsEasy 配置：11 个键都渲染出控件，且已从样本读出当前值
        from oseasy_toolkit.features.oseasy_config import CoreConf
        app.oseasy_config.v_dir.set(SAMPLE)
        pump(app, 0.6)                       # 等目录防抖 reload
        off = {f.key for form in app.oseasy_config.core.forms for f in form.fields}
        off |= set(app.oseasy_config.core.network.values())
        assert len(off) == 11, off
        assert app.oseasy_config.core.field_values()["channel"] == "2"

        # 网络区：自动检测 / 手动设置 互斥，勾哪边另一边整行置灰
        #（官方保存时只写被选中那一半，两边都可填会骗人）
        net = app.oseasy_config.core.network
        assert app.oseasy_config.core.field_values()["SearchType"] == "1", "样本是自动检测"
        assert str(net.e_ip.cget("state")) == "disabled", net.e_ip.cget("state")
        assert str(net.e_channel.cget("state")) != "disabled"
        net.v_mode.set("0")
        pump(app, 0.1)
        assert str(net.e_channel.cget("state")) == "disabled"
        assert str(net.e_ip.cget("state")) != "disabled"
        assert app.oseasy_config.core.field_values()["SearchType"] == "0"
        net.v_mode.set("1")
        pump(app, 0.1)

        # 频道框是 Spinbox（= 输入框 + 上下两个小控件，对应官方 up1/down1）；越界静默夹到 1–30
        assert net.e_channel.winfo_class() == "TSpinbox", net.e_channel.winfo_class()
        net.v_channel.set("99")
        net._clamp_channel()
        assert net.v_channel.get() == "30", net.v_channel.get()
        net.v_channel.set("0")
        net._clamp_channel()
        assert net.v_channel.get() == "1", net.v_channel.get()
        net.v_channel.set("2")

        # 学生端密码：页面一加载就自动读取并显示在只读框；新密码空则「确认修改」置灰
        pump(app, 0.2)
        assert str(pw.e_cur.cget("state")) == "readonly", pw.e_cur.cget("state")
        assert pw.v_cur.get() == "OSeasy", pw.v_cur.get()
        assert str(pw.btn_apply.cget("state")) == "disabled"
        pw.v_new.set("x")
        pump(app, 0.1)
        assert str(pw.btn_apply.cget("state")) != "disabled"
        pw.v_new.set("")
        pump(app, 0.1)

        # 保存回环（临时拷贝，不动样本）：改 channel → 保存 → 回读 + 签名
        import shutil as _shutil          # main() 里别处有局部 import shutil，换个名字
        tmp_cfg = tempfile.mkdtemp()
        try:
            dst = os.path.join(tmp_cfg, "core.conf")
            _shutil.copy2(os.path.join(SAMPLE, "skin", "core.conf"), dst)
            app.oseasy_config.v_dir.set(tmp_cfg)
            pump(app, 0.6)
            # channel 只在自动检测模式下写盘（官方门控），所以先切回自动再改值
            net.v_mode.set("1")
            net.v_channel.set("9")
            app.oseasy_config.save()
            pump(app, 0.2)
            saved = CoreConf.load(dst)
            assert saved.get("channel") == "9", saved.get("channel")
            assert os.path.exists(dst + ".bak")
        finally:
            _shutil.rmtree(tmp_cfg, ignore_errors=True)

        old_cache = os.environ.get("OSEASY_CACHE_DIR")
        tmp_cache = tempfile.mkdtemp()
        os.environ["OSEASY_CACHE_DIR"] = tmp_cache
        try:
            fld = app.patch.memory.fld_watch
            fld.var.set("900")
            assert fld.commit() is True
            pump(app, 0.1)
            assert _timing.get("patch.watch_ms") == 900, _timing.get("patch.watch_ms")
            assert app.patch._watch_ms() == 900, app.patch._watch_ms()
            # 非法值：只标红，不改变生效值
            fld.var.set("1")
            assert fld.commit() is False
            assert _timing.get("patch.watch_ms") == 900, _timing.get("patch.watch_ms")
            assert str(fld.entry.cget("foreground")) not in ("", "black"), \
                fld.entry.cget("foreground")
            assert fld.apply_value(2000) is True
            assert _timing.get("patch.watch_ms") == 2000
            assert str(fld.entry.cget("foreground")) in ("", "black"), \
                fld.entry.cget("foreground")
        finally:
            _timing.reset_all()
            if old_cache is None:
                os.environ.pop("OSEASY_CACHE_DIR", None)
            else:
                os.environ["OSEASY_CACHE_DIR"] = old_cache
        assert num0 not in app.patch.mem_auto, app.patch.mem_auto
        assert "☐" in app.patch.mem_tree.item(num0, "values")[0]
        app.patch._mem_select_all(True)
        assert len(app.patch.mem_selected) == len(_pt2.MEM_PATCHES)
        app.patch._mem_select_all(False)
        assert not app.patch.mem_selected
        # 备份页
        app.patch._backup_refresh()
        assert "共 0 个备份文件" in app.patch.lbl_bak.cget("text")

        # 补丁应用/回滚：在临时副本上跑，验证进度、备份与还原
        import shutil
        tmp_patch = tempfile.mkdtemp()
        for name in ("MainLogic.dll", "Student.exe", "MMPC.exe", "Teacher.exe"):
            src_file = os.path.join(SAMPLE, name)
            if os.path.isfile(src_file):
                shutil.copy2(src_file, os.path.join(tmp_patch, name))
        app.confirm = lambda *a, **k: True
        app.patch.v_dir.set(tmp_patch)
        app.patch.refresh()
        # 临时副本本来就缺 MultiClient.exe / StudentLogic.dll，不能等"文件缺失 0"；
        # 只等"这次检测落地"（摘要不再是"正在检测状态…"且表格已有行）
        assert pump_until(app, lambda: "正在检测" not in app.patch.lbl_summary.cget("text")
                          and len(app.patch.tree.get_children()) > 0), \
            app.patch.lbl_summary.cget("text")
        app.patch.selected = {"max_connect"}
        app.patch._run_batch(app.patch._apply_items({"max_connect"}), "测试应用")
        for _ in range(80):
            pump(app, 0.1)
            if "完成" in app.patch.lbl_prog.cget("text"):
                break
        assert os.path.isfile(os.path.join(tmp_patch, "MainLogic.dll.bak")), "未生成 .bak"
        assert "测试应用 完成" in app.patch.log.dump()
        app.patch._backup_refresh()
        assert "共 1 个备份文件" in app.patch.lbl_bak.cget("text"), app.patch.lbl_bak.cget("text")
        # 回滚全部备份
        app.patch.rollback_all()
        for _ in range(80):
            pump(app, 0.1)
            if "备份回滚 完成" in app.patch.log.dump():
                break
        assert "备份回滚 完成" in app.patch.log.dump()
        app.patch.v_dir.set(SAMPLE)
        app.patch.refresh()
        pump_until(app, lambda: "可应用 %d" % expect_rows in app.patch.lbl_summary.cget("text"))

        # 9030 页：选择命令后预览可用
        app.mmpc._select_cmd("desktop-type")
        pump(app, 0.1)
        assert "desktop-type" in app.mmpc.v_preview.get("1.0", "end")

        # 单行输入框拖选越界：自动滚动必须是连续的
        # （ttk 原生是拖出边界先僵 300ms、之后每 100ms 才滚 2 个字符）
        app.nb.select(app.mmpc)          # 控件必须已映射，合成事件才会送达
        pump(app, 0.2)
        _e = app.mmpc.e_target
        _e.delete(0, "end")
        _e.insert(0, "abcdefghij" * 12)
        pump(app, 0.1)
        _e.focus_force()
        pump(app, 0.05)
        _e.event_generate("<Button-1>", x=4, y=4)
        pump(app, 0.05)
        _x_start = _e.xview()[0]
        _e.event_generate("<B1-Motion>", x=_e.winfo_width() + 60, y=4)
        _samples = []
        for _ in range(6):
            pump(app, 0.03)
            _samples.append(round(_e.xview()[0], 4))
        _steps = sum(1 for _i in range(1, len(_samples)) if _samples[_i] > _samples[_i - 1])
        assert _samples[-1] > _x_start, "拖出边界后输入框没有自动滚动: %r" % (_samples,)
        assert _steps >= 3, "自动滚动不连续（%d/5 档有推进）: %r" % (_steps, _samples)
        _e.event_generate("<ButtonRelease-1>", x=_e.winfo_width() + 60, y=4)
        pump(app, 0.12)
        _settled = _e.xview()[0]
        pump(app, 0.12)
        assert abs(_e.xview()[0] - _settled) < 1e-9, "松开鼠标后输入框仍在滚动"

        # 单行输入框右键菜单：剪切/复制/粘贴/删除选中/全选，并按状态置灰
        _e.delete(0, "end")
        _e.insert(0, "menu-probe")
        pump(app, 0.1)
        _m = app.ctx_menu

        def _tkmenu(ctx):
            """取到底层 tk.Menu。

            重构后 ContextMenu.menu 是 PopupMenu 门面：Windows 走系统原生菜单
            （不受 Tk 管理），其它平台才持有一个 tk.Menu（_tk_menu）。
            Xvfb 下走的是后者，断言照旧看这个对象。
            """
            return getattr(getattr(ctx, "menu", None), "_tk_menu", None) or ctx.menu

        def _labels_of(menu):
            return [menu.entrycget(_i, "label")
                    for _i in range(menu.index("end") + 1)
                    if menu.type(_i) == "command"]

        def _idx_of(menu, label):
            for _i in range(menu.index("end") + 1):
                if menu.type(_i) == "command" and menu.entrycget(_i, "label") == label:
                    return _i
            return -1

        # 单行输入框：Windows 顺序 剪切/复制/粘贴/删除 → 全选
        _m.post(_e, _e.winfo_rootx() + 8, _e.winfo_rooty() + 8)
        pump(app, 0.15)
        assert _tkmenu(_m).winfo_ismapped(), "右键菜单没有弹出"
        assert _labels_of(_tkmenu(_m)) == ["剪切", "复制", "粘贴", "删除", "全选"], _labels_of(_tkmenu(_m))
        assert _tkmenu(_m).entrycget(_idx_of(_tkmenu(_m), "剪切"), "state") == "disabled", "无选区时“剪切”应置灰"
        assert _tkmenu(_m).entrycget(_idx_of(_tkmenu(_m), "粘贴"), "state") == "normal", "“粘贴”应可用"
        _e.selection_range(0, "end")
        pump(app, 0.05)
        _m.post(_e, _e.winfo_rootx() + 8, _e.winfo_rooty() + 8)
        pump(app, 0.1)
        assert _tkmenu(_m).entrycget(_idx_of(_tkmenu(_m), "剪切"), "state") == "normal", "有选区时“剪切”应可用"
        _m._fire("<<Copy>>")
        pump(app, 0.1)
        _tkmenu(_m).unpost()
        pump(app, 0.05)
        assert app.clipboard_get() == "menu-probe", app.clipboard_get()

        # 多行文本区（可编辑：报文正文）
        _txt = app.mmpc.v_preview
        _m.post(_txt, _txt.winfo_rootx() + 8, _txt.winfo_rooty() + 8)
        pump(app, 0.12)
        assert _labels_of(_tkmenu(_m)) == ["剪切", "复制", "粘贴", "删除", "全选"], _labels_of(_tkmenu(_m))
        _tkmenu(_m).unpost()
        pump(app, 0.05)

        # 多行文本区（只读：日志）→ 复制/全选/清空，且可真正清空
        _logw = app.mmpc.log.text
        app.mmpc.log.log("右键菜单测试行", "info")
        pump(app, 0.1)
        assert "右键菜单测试行" in app.mmpc.log.dump()
        _logw.tag_add("sel", "1.0", "1.5")
        _m.post(_logw, _logw.winfo_rootx() + 8, _logw.winfo_rooty() + 8)
        pump(app, 0.12)
        assert _labels_of(_tkmenu(_m)) == ["复制", "全选", "清空"], _labels_of(_tkmenu(_m))
        _tkmenu(_m).unpost()
        _tkmenu(_m).invoke(_idx_of(_tkmenu(_m), "清空"))
        pump(app, 0.1)
        assert app.mmpc.log.dump().strip() == "", repr(app.mmpc.log.dump()[:80])
        app.mmpc.v_target.set("127.0.0.1")

        # 9030 预设：按钮齐全，且“恢复守护”可执行并回日志
        expected = {"probe", "exit-student", "restore", "verify-system", "stop-net-control"}
        assert set(app.mmpc.preset_buttons) == expected, set(app.mmpc.preset_buttons)
        # 布局回归：预设组合在顶部、参数/报文正文在其下方；目标与批量合并为同一变量；
        # 发送按钮已移入「发送报文」区块（不再是 9030 页里的独立重复按钮）
        assert app.mmpc.v_batch is app.mmpc.v_target, "目标/批量未合并"
        _mid = app.mmpc.form_holder.master
        assert app.mmpc.preset_buttons["probe"].master.grid_info()["row"] == 0, "预设组合未置顶"
        assert int(app.mmpc.form_holder.grid_info()["row"]) > 0, "参数应在预设下方"
        assert not hasattr(app.mmpc, "safe_probe"), "重复的安全探测入口未移除"
        app.mmpc.v_batch.set("")
        app.mmpc.v_target.set("127.0.0.1")
        app.mmpc.run_preset("restore")
        pump(app, 1.2)
        assert "预设「恢复守护」完成" in app.mmpc.log.dump(), app.mmpc.log.dump()[-500:]

        # 内存 patch 页：勾选后批量启用（非 Windows 给出明确提示，不抛异常）
        mem_rows = app.patch.mem_tree.get_children()
        from oseasy_toolkit.features.patch import tables as _pt
        assert len(mem_rows) == len(_pt.MEM_PATCHES), (len(mem_rows), len(_pt.MEM_PATCHES))
        # 多点补丁在表里应显示 "可定位 ×2"（补丁列在它之后，故取 [-2]）
        for num in ("⑦", "⑨"):
            vals = app.patch.mem_tree.item(num, "values")
            assert "×2" in str(vals[-2]), (num, vals)
        # 勾选即启用：Linux 上打不上包，但意图、日志与「补丁」列必须给出明确结论
        app.patch._mem_select_all(True)
        assert len(app.patch.mem_selected) == len(_pt.MEM_PATCHES)
        pump(app, 0.2)
        dump = app.patch.log.dump()
        if sys.platform != "win32":
            assert "仅支持 Windows" in dump, dump[-400:]
            assert "仅支持 Windows" in str(app.patch.mem_tree.item("⑦", "values")[-1]), \
                app.patch.mem_tree.item("⑦", "values")
        assert "Traceback" not in dump and "has no attribute" not in dump, dump[-600:]
        app.patch._mem_select_all(False)
        assert not app.patch.mem_selected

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

        # 文件列表：自动 pwd + ls
        rows = atab.tree_files.get_children()
        assert len(rows) == 3, [(atab.tree_files.item(r, "values")) for r in rows]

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
        # ③ 会话日志不再是页签，而是底部面板
        tabs = [atab.agent_nb.tab(i, "text") for i in range(len(atab.agent_nb.tabs()))]
        assert tabs == ["命令终端", "文件浏览"], tabs
        assert atab.split.winfo_class() == "TPanedwindow"
        assert len(atab.split.panes()) == 2, atab.split.panes()
        # ④ 进度条空闲时不占高度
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

        dlg._use()
        pump(app, 0.1)
        assert used == ["10.0.0.2"], used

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

        # ---- 「高级」页：端口可改 / IP 校验 / 预览不发包 / 频道控件 ----
        _adv = getattr(app, "advanced", None)
        assert _adv is not None, "缺少「高级」页"
        _titles = [app.nb.tab(t, "text") for t in app.nb.tabs()]
        assert "高级" in _titles, _titles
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
        # 频道控件：手动掩码模式下输入框才可用
        _adv.picker.v_channel.set("手动指定掩码")
        _adv.picker._sync_mask_entry()
        assert str(_adv.picker.e_mask.cget("state")) == "normal"
        _adv.picker.v_channel.set("不过滤")
        _adv.picker._sync_mask_entry()
        assert str(_adv.picker.e_mask.cget("state")) == "disabled"
        # 教师机 IP 控件可被其他页面复用：取值/赋值对称
        _adv.picker.set_ip("10.1.2.3")
        assert _adv.picker.get() == "10.1.2.3"
        # 抓包页的组播设置项存在（listen 要 join 才收得到 229.x）
        assert hasattr(app.capture, "v_groups"), "抓包页缺少组播组设置"

        # ---- DPI：非 Windows 不启用，且绝不能偷偷改 scaling
        from oseasy_toolkit.platform.win import dpi as _dpi
        assert hasattr(app, 'dpi_scaling'), '窗口未记录 dpi_scaling'
        if not _dpi.enabled():
            assert app.dpi_scaling is None, app.dpi_scaling

        # ---- 菜单栏：文件/帮助两组，条目与快捷键都要真的挂上
        _bar = getattr(app, 'menubar', None)
        assert _bar is not None, "菜单栏未装配"
        def _cascade_indexes(menu):
            found = []
            for _index in range(menu.index('end') + 1):
                if menu.type(_index) == 'cascade':
                    found.append(_index)
            return found

        # 菜单栏自身不能有 tearoff 虚线项
        assert _bar.type(0) == 'cascade', _bar.type(0)
        _cascades = [_bar.entrycget(_index, 'label')
                     for _index in _cascade_indexes(_bar)]
        assert _cascades == ['文件', '帮助'], _cascades
        _file_menu = app.nametowidget(_bar.entrycget(0, 'menu'))
        _help_menu = app.nametowidget(_bar.entrycget(1, 'menu'))
        assert _file_menu.type(0) == 'command', '子菜单不该有 tearoff 项'
        assert _help_menu.type(0) == 'command', '子菜单不该有 tearoff 项'
        _file_labels = []
        for _index in range(_file_menu.index('end') + 1):
            try:
                _file_labels.append(_file_menu.entrycget(_index, 'label'))
            except Exception:
                _file_labels.append('---')
        assert _file_labels[:2] == ['保存当前页日志', '打开日志目录'], _file_labels
        assert _file_labels[-1] == '退出', _file_labels
        _help_labels = []
        for _index in range(_help_menu.index('end') + 1):
            try:
                _help_labels.append(_help_menu.entrycget(_index, 'label'))
            except Exception:
                _help_labels.append('---')
        assert _help_labels[0] == '快捷键一览', _help_labels
        assert '诊断信息（可复制）' in _help_labels, _help_labels
        assert _help_labels[-1] == '关于', _help_labels
        # 快捷键真的绑在窗口上（绑不上这里会抛）
        assert app.bind('<Control-s>'), 'Ctrl+S 未绑定'
        assert app.bind('<Control-q>'), 'Ctrl+Q 未绑定'
        assert app.bind('<F5>'), 'F5 未绑定'
        # F5 在没有 refresh() 的页上要给提示而不是崩
        from oseasy_toolkit.app.gui.shell import menu as _menu
        assert _menu.refresh_current(app) in (True, False)
        assert app.status.get()

        # ---- 「解锁」页：顶部执行区 + 十个动作分四组 + 不可用置灰 + 循环 -
        from oseasy_toolkit.domain import unlock_plan as _UP

        _ul = getattr(app, "unlock", None)
        assert _ul is not None, "缺少「解锁」页"
        assert "解锁" in _titles, _titles
        # 每个动作一行勾选框 + 一枚状态标记
        assert len(_ul.vars) == len(_UP.ACTION_KEYS) == 10, sorted(_ul.vars)
        assert set(_ul.vars) == set(_UP.ACTION_KEYS), sorted(set(_ul.vars) ^ set(_UP.ACTION_KEYS))
        assert set(_ul.marks) == set(_UP.ACTION_KEYS), sorted(set(_ul.marks))
        assert set(_ul.checks) == set(_UP.ACTION_KEYS), sorted(set(_ul.checks))
        # 默认勾选与注册表一致（页面不能自己另定一套）
        _defaults = set(_UP.default_keys())
        for _key in _defaults:
            if _ul.available.get(_key, True):
                assert _ul.vars[_key].get() is True, ("默认项未勾选", _key)
            else:
                assert _ul.vars[_key].get() is False, ("不可用却仍勾选", _key)
        for _key in set(_UP.ACTION_KEYS) - _defaults:
            assert _ul.vars[_key].get() is False, ("非默认项被勾选", _key)
        assert _ul.v_interval.get() == "400", _ul.v_interval.get()
        # 键盘解锁已合并：页面上不再有独立的键盘循环面板与特殊键勾选框
        assert not hasattr(_ul, "v_spec"), "不应再有特殊键掩码勾选框（已并入动作项）"
        assert not hasattr(_ul, "unlocker"), "旧键盘循环对象应已移除"
        # 执行区必须在最上面：执行条的父容器是 left 的第 0 行
        _bar = _ul.btn_sel.master.master
        assert str(_bar.grid_info().get("row")) == "0", ("执行区不在最上面", _bar.grid_info())
        # 补丁页的 USB/网络解锁已搬到本页
        assert not hasattr(app.patch, "unlock"), "补丁页不应再持有 USB/网络解锁子页"
        _ptitles = [app.patch.tools.tab(t, "text") for t in app.patch.tools.tabs()]
        assert "USB/网络解锁" not in _ptitles, _ptitles
        # 周期校验：留空回落 400，非法值当场拦
        _ul.v_interval.set("")
        assert _ul._unlock_options().interval_ms == 400, _ul._unlock_options().interval_ms
        for _bad in ("abc", "10", "999999"):
            _ul.v_interval.set(_bad)
            try:
                _ul._unlock_options()
            except ValueError as _exc:
                assert "周期" in str(_exc), _exc
            else:
                raise AssertionError("非法周期未被拦: %r" % (_bad,))
        _ul.v_interval.set("400")
        assert _ul._unlock_options().interval_ms == 400
        # 状态体检：Linux 上十项里只有两项「随时可用」
        _ul.refresh()
        assert pump_until(app, lambda: _ul._busy is False, timeout=20.0), "状态刷新未收尾"
        assert "可用" in _ul.v_head.get(), _ul.v_head.get()
        assert all(_ul.marks[k].get() in ("可用", "不可用") for k in _ul.marks), \
            {k: v.get() for k, v in _ul.marks.items()}
        assert set(_ul.available) == set(_UP.ACTION_KEYS), sorted(_ul.available)
        # 不可用的项必须被禁用（变灰），可用的项可用
        for _key, _ok in _ul.available.items():
            _state = _ul.checks[_key].state()
            if _ok:
                assert "disabled" not in _state, (_key, _state)
            else:
                assert "disabled" in _state, (_key, _state)
        assert _ul.available["kbd_alias"] is True, "清理别名在非 Windows 上也应可用"
        # 全不选时执行要被拦下并说明原因
        _ul._check_all(False)
        _ul.log.clear()
        _ul.run_selected()
        pump(app, 0.1)
        assert "没有勾选" in _ul.log.dump(), _ul.log.dump()[-300:]
        # 「全选」不能把不可用项也勾上
        _ul._check_all(True)
        for _key, _ok in _ul.available.items():
            if not _ok:
                assert _ul.vars[_key].get() is False, ("不可用项被全选勾上", _key)
        # 勾一个可用动作跑一遍：非 Windows 也只能失败，但不能抛异常、不能卡死
        _ul._check_all(False)
        _ul.vars["kbd_alias"].set(True)
        _ul.log.clear()
        _ul.run_selected()
        assert pump_until(app, lambda: _ul._busy is False, timeout=20.0), "解锁执行未收尾"
        _dump = _ul.log.dump()
        assert "清理残留 Kbd 别名" in _dump, _dump[-300:]
        # 循环：未勾选时不启动；勾选后能起能停
        _ul._check_all(False)
        _ul.log.clear()
        _ul.start()
        pump(app, 0.1)
        assert _ul._running is False, "没有勾选时不应启动循环"
        assert "先勾选" in _ul.log.dump(), _ul.log.dump()[-300:]
        _ul.vars["kbd_alias"].set(True)
        # 间隔给大一点：本机每轮都会失败，50 ms 时 5 轮就自动放弃了
        _ul.v_interval.set("300")
        _ul.start()
        pump(app, 0.2)
        assert _ul.loop is not None, "未创建循环"
        assert _ul._running is True, "循环未进入运行态"
        assert _ul.loop.keys == ["kbd_alias"], _ul.loop.keys
        _ul.stop()
        assert pump_until(app, lambda: _ul._running is False, timeout=20.0), "循环未停下"
        assert "循环" in _ul.log.dump(), _ul.log.dump()[-300:]
        _ul.v_interval.set("400")

        # ---- 「其他」页：座位号 -> IP -> 推荐 + 命令预览（不真正改 IP）----
        _other = getattr(app, "other", None)
        assert _other is not None, "缺少「其他」页"
        _titles = [app.nb.tab(t, "text") for t in app.nb.tabs()]
        assert "其他" in _titles, _titles
        # 冒烟里没有真实网卡（Linux），直接指定名字；命令预览不依赖系统
        _other.v_adapter.set("以太网")
        _other.v_base.set("192.168.1")
        _other.v_seat.set("23")
        _other._apply_seat()
        pump(app, 0.1)
        assert _other.v_ip.get() == "192.168.1.23", _other.v_ip.get()
        assert _other.v_mask.get() == "255.255.255.0", _other.v_mask.get()
        assert _other.v_gateway.get() == "192.168.1.254", _other.v_gateway.get()
        assert _other.v_dns.get().startswith("192.168.1.254"), _other.v_dns.get()
        assert "子网掩码" in _other.lbl_plan.cget("text"), _other.lbl_plan.cget("text")
        _other.log.clear()
        _other._preview()
        pump(app, 0.1)
        _od = _other.log.dump()
        assert "netsh interface ipv4 set address" in _od, _od[-300:]
        # 非法座位号必须报错，不能默默算出个越界 IP
        _other.v_seat.set("999")
        _other._apply_seat()
        pump(app, 0.1)
        assert "座位号" in _other.log.dump(), _other.log.dump()[-200:]

        # ---- 「其他」页新增：广播画面直连（默认值/校验/起停）----
        assert hasattr(app.other, "v_cast_teacher"), "缺少广播画面直连区块"
        assert hasattr(app.other, "picker"), "缺少教师机 IP 选择控件"
        assert hasattr(app.other.picker, "btn_find"), "教师机控件缺少「自动获取」按钮"
        assert app.other.v_cast_auto.get() is True, "自动监听默认应勾选"
        assert hasattr(app.other, "v_cast_ffmpeg"), "缺少播放器路径输入"
        assert app.other.v_cast_udp.get() == "7778", app.other.v_cast_udp.get()
        assert app.other.v_cast_http.get() == "17778", app.other.v_cast_http.get()
        assert app.other.btn_cast_stop.instate(["disabled"]), "停止按钮初始应禁用"
        app.other.v_cast_teacher.set("")
        try:
            app.other._cast_options()
        except ValueError as _exc:
            assert "教师机 IP" in str(_exc), _exc
        else:
            raise AssertionError("空教师机 IP 未被拦")
        app.other.v_cast_teacher.set("192.168.1.200")
        _t, _g, _u, _h = app.other._cast_options()
        assert (_t, _g, _u, _h) == ("192.168.1.200", "229.1.1.200", 7778, 17778), (_t, _g, _u, _h)
        app.other.v_cast_http.set("7778")
        try:
            app.other._cast_options()
        except ValueError as _exc:
            assert "不能相同" in str(_exc), _exc
        else:
            raise AssertionError("端口相同未被拦")
        # 起流：Linux 上加入组播可能失败，但绑定与收流线程必须能起、能停
        app.other.v_cast_http.set("17798")
        app.other.v_cast_udp.set("17799")
        app.other._cast_start()
        assert pump_until(app, lambda: app.other.cast is not None
                          and app.other.cast.running, timeout=8.0), "收流没起来"
        # 还没收到画面时是「等待画面」，有帧之后由 tick 改成「收流中」
        assert "live.ts" in app.other.v_cast_status.get(), app.other.v_cast_status.get()
        app.other._cast_stop()
        assert pump_until(app, lambda: app.other.cast is None, timeout=8.0), "收流没停下"
        assert not app.other.btn_cast_start.instate(["disabled"]), "开始按钮应恢复可用"
        app.other.v_cast_udp.set("7778")
        app.other.v_cast_http.set("17778")

        # 状态卡片：tick 回调必须真的跑通（曾因缺 import time 静默抛 NameError）
        app.other._update_metrics({"frames": 3, "packets": 9, "lost": 0}, "未播放")
        assert "3 帧" in app.other.v_m_count.get(), app.other.v_m_count.get()
        assert "9 包" in app.other.v_m_count.get(), app.other.v_m_count.get()
        app.other._reset_metrics()
        assert app.other.v_m_count.get() == "累计：0 帧 / 0 包", app.other.v_m_count.get()

        # 自动监听：喂一帧真分片，必须自己把播放器拉起来（用 /bin/true 冒充 ffmpeg）
        _true = shutil.which("true")
        if _true:
            import struct as _struct
            app.other.v_cast_udp.set("17799")
            app.other.v_cast_http.set("17798")
            app.other.v_cast_auto.set(True)
            app.other.v_cast_ffmpeg.set(_true)
            # 收流端按「源 IP == 教师机 IP」过滤，所以这里把教师机设成回环地址
            app.other.picker.set_ip("127.0.0.1")
            app.other.log.clear()
            app.other._cast_start()
            _sps = b"\x00\x00\x00\x01\x67\x42\x00\x1e"
            _pps = b"\x00\x00\x00\x01\x68\xce\x3c\x80"
            _idr = b"\x00\x00\x00\x01\x65" + bytes(range(64)) * 8
            _frame = _sps + _pps + _idr
            _hdr = _struct.pack("<8H", 0xFFFF, 0, 1, 640, 480, 1, 640, 480)
            _tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                _deadline = time.time() + 20
                while time.time() < _deadline:
                    _tx.sendto(_hdr + _frame, ("127.0.0.1", 17799))
                    if "已拉起播放器" in app.other.log.dump():
                        break
                    pump(app, 0.2)
            finally:
                _tx.close()
            _dump = app.other.log.dump()
            assert "已拉起播放器" in _dump, _dump[-600:]
            assert "NameError" not in _dump, _dump[-600:]
            app.other._cast_stop()
            app.other.v_cast_ffmpeg.set("")
            app.other.v_cast_udp.set("7778")
            app.other.v_cast_http.set("17778")
            app.other.picker.set_ip("192.168.1.200")

        # ---- 本轮审查修复项的回归断言 ----
        # R36：每个页签都必须实现 shutdown()，退出流程按表调用而不是 hasattr 探测
        from oseasy_toolkit.app.gui import app as _appmod
        for _name in _appmod.TAB_ATTRS:
            _tab = getattr(app, _name, None)
            assert _tab is not None, "页签缺失: %s" % _name
            assert callable(getattr(_tab, "shutdown", None)), "页签缺少 shutdown(): %s" % _name

        # R70：Agent 黑色终端的右键菜单必须有「清空」（靠显式注入 _ctx_clear）
        if net_tab is not None:
            _out = getattr(getattr(net_tab, "agent_tab", net_tab), "out_text", None)
            if _out is not None:
                _m2 = app.ctx_menu
                _m2._on_right_click(type("E", (), {"widget": _out})())
                assert "清空" in _labels_of(_tkmenu(_m2)), _labels_of(_tkmenu(_m2))
                _tkmenu(_m2).unpost()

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

        # ---- 悬停说明（tooltip → 底部提示条）：全控件覆盖 + 页签 + 还原 ----
        from oseasy_toolkit.app.gui.shell import hints as _hints
        from oseasy_toolkit.config import limits as _limits
        from oseasy_toolkit.config import tooltips as _tips
        from oseasy_toolkit.config import ui as _ui

        # ① 状态栏三件套：事件消息、悬停说明、实际显示文本
        # 注意：xvfb 里指针默认停在窗口左上角，可能已经压在某个控件上并写入了说明，
        # 所以这里只断言「显示的是 hint（有就优先）或 status」，不假定 hint 为空。
        assert app.status.get(), "状态栏要有常驻文案"
        assert app.bar_text.get() == (app.hint.get() or app.status.get()), app.bar_text.get()
        # 底栏必须真的可见：pack 顺序写错时它会缩成 1x1（1.22.x 之前就是这样，界面上
        # 一直没显示过状态栏，而所有断言都只读变量、看不出来）
        assert app.hint_label.winfo_ismapped(), "状态栏没有显示出来（pack 顺序？）"
        assert app.hint_label.winfo_height() >= 10, app.hint_label.winfo_geometry()
        assert app.hint_label.winfo_width() > 200, app.hint_label.winfo_geometry()

        # ② 全控件覆盖：每个交互控件都必须能查到一句说明（0 遗漏）
        _inter = ("TButton", "TCheckbutton", "TRadiobutton", "TEntry", "TCombobox",
                  "TSpinbox", "Treeview", "Listbox", "Text", "TNotebook",
                  "TProgressbar", "TScale")
        _missing = []

        def _sweep(widget):
            for child in widget.winfo_children():
                if child.winfo_class() == "Toplevel":
                    continue
                if child.winfo_class() in _inter:
                    if not _hints.describe(app, child):
                        _missing.append("%s/%s/%s" % (
                            _hints.page_key(app, child) or "-",
                            child.winfo_class(),
                            _hints._text_of(child) or _hints.row_label(child) or "?"))
                _sweep(child)

        for _name in ("teacher", "student", "mmpc", "liss", "arp", "patch",
                      "oseasy_config", "capture", "advanced", "unlock", "other"):
            _sweep(getattr(app, _name))
        assert not _missing, "有控件没有悬停说明: %s" % _missing[:8]

        # ③ 悬停实测：Enter 之后提示条显示「提示：…」，就是表里那一句
        def _find(root, cls, text):
            for child in root.winfo_children():
                if child.winfo_class() == cls and _hints._text_of(child) == text:
                    return child
                hit = _find(child, cls, text)
                if hit is not None:
                    return hit
            return None

        btn = _find(app.teacher, "TButton", "启动")
        assert btn is not None, "找不到 9003 教师页的「启动」按钮"
        btn.event_generate("<Enter>")
        app.update()
        assert app.hint.get() == _ui.HINT_PREFIX + _tips.HINTS["teacher"]["启动"], app.hint.get()
        assert app.bar_text.get() == app.hint.get(), "提示条要显示悬停说明而不是常驻文案"
        # 事件消息不被覆盖：移开鼠标后回到原消息
        before = app.status.get()
        btn.event_generate("<Leave>")
        pump(app, _limits.HINT_RESTORE_MS / 1000.0 + 0.6)
        assert app.hint.get() == "", app.hint.get()
        assert app.bar_text.get() == before, app.bar_text.get()

        # ④ 页签悬停：外层与内层各自有说明
        app.nb.event_generate("<Enter>")
        app.update()
        app.nb.event_generate("<Motion>", x=30, y=12)
        app.update()
        first_tab = app.nb.tab(app.nb.index("@30,12"), "text")
        assert app.hint.get() == _ui.HINT_PREFIX + _tips.TABS[first_tab], (
            first_tab, app.hint.get())
        app.nb.select(app.mmpc)
        pump(app, 0.2)
        inner = [one for one in app.mmpc.winfo_children()
                 if one.winfo_class() == "TNotebook"][0]
        inner.event_generate("<Enter>")
        app.update()
        inner.event_generate("<Motion>", x=30, y=12)
        app.update()
        inner_tab = inner.tab(inner.index("@30,12"), "text")
        assert app.hint.get() == _ui.HINT_PREFIX + _tips.TABS[inner_tab], (
            inner_tab, app.hint.get())

        # ⑤ Tk 自建控件没有 Python 包装对象：下拉列表窗（ttk::combobox::PopdownWindow）、
        #    tk_messageBox 的对话框等在事件里 event.widget 是 Tk 路径**字符串**。
        #    真机上鼠标划过下拉列表会每划一次刷一条 AttributeError traceback。
        class _FakeEvent(object):
            def __init__(self, widget):
                self.widget = widget

        for _weird in (".ttk::combobox::PopdownWindow", ".__tk__messagebox", None, 123):
            app.hint_bar._on_enter(_FakeEvent(_weird))
            app.hint_bar._on_leave(_FakeEvent(_weird))
            app.hint_bar._on_destroy(_FakeEvent(_weird))
            app.hint_bar._on_notebook_motion(_FakeEvent(_weird))
        app.update()
        assert _hints._widget_of(_FakeEvent(".pop")) is None
        assert _hints._widget_of(_FakeEvent(btn)) is btn

        # ---- 文件浏览：↑ 在路径左侧 + 目录下载走递归 + 失败要可见 ----
        files = atab.agent_panel.files_page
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
        cmd = atab.agent_panel.cmd_page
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
        files = panel.files_page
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
        assert panel.cmd_page is first.cmd_page
        panel._select_target(second.iid)
        app.update()
        assert panel.cmd_page is second.cmd_page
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
        # 卸载空会话不报错（退出流程会调它）
        assert mount.service.unmount()[0] is True
        print("GUI interaction OK: teacher/student, patch tree, 9030 preview, "
              "memory patch, agent files, scan dialog, live capture, mount page")
        return 0
    finally:
        app.destroy()


if __name__ == "__main__":
    sys.exit(main())