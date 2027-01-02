# -*- coding: utf-8 -*-
"""9003 教师/学生、补丁树、9030 预览、内存 patch：四个页签的主干交互：起服务、连学生端、看补丁树、预览报文、勾选内存站点。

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

from gui._util import (ROOT, SAMPLE, _idx_of, _labels_of, _tkmenu,  # noqa: F401
                       check_oseasy_service_buttons, pump, pump_until)

def run(app):
    """见模块说明。"""
    from oseasy_toolkit.app.gui.theme import icons as _icons
    from oseasy_toolkit.core import ospaths as _ospaths
    _ospaths.remember_install_dir(SAMPLE, "测试样本")
    _photo = _icons.load_icon("screen_broadcast", app)
    assert _photo is not None and 1 < _photo.width() <= 32, \
        "应能从 OsEasy skin 读取图标"
    _ospaths.remember_install_dir("", "")
    assert _icons.load_icon("screen_broadcast", app) is None, \
        "缺少安装目录时应返回 None 以回退汉字字牌"
    _ospaths.remember_install_dir(SAMPLE, "测试样本")
    tab = app.teacher
    assert app.nb.tab(1, "text") == "环境", app.nb.tab(1, "text")
    assert app.nb.tab(2, "text") == "伪学生端" and app.nb.tab(3, "text") == "伪教师端"
    assert app.nb.tab(4, "text") == "9030 命令"
    assert [tab.nb.tab(i, "text") for i in range(6)] == [
        "常用功能", "广播教学", "课堂互动", "辅助教学", "课堂纪律",
        "学生考核"]
    tab.v_listen_port.set("19004"); tab.v_pol.set("解除行为管控"); tab.v_hb.set("0.5")
    assert tab.v_bch.get() == "" and str(tab.btn_start.cget("state")) == "disabled"
    tab.v_bch.set("1,2"); assert str(tab.btn_start.cget("state")) == "normal"
    tab.start()
    assert tab.server and tab.server.running, "teacher did not start"
    assert tab.server.opts.listen == "0.0.0.0:19004" and \
        tab.server.opts.broadcast_channel == ((1 << 1) | (1 << 2))
    assert tab.server.opts.handshake is True, "官方固定连接后自动握手"
    assert str(tab.e_tip.cget("state")) == "disabled" and str(tab.e_bch.cget("state")) == "disabled"
    assert not hasattr(tab, "_btn_hide"), "收起按钮应已移除"
    assert not hasattr(tab, "send_thumbnail"), "手动请求缩略图应已移除"
    assert tab._right_panel.winfo_manager() == "grid", "右侧面板应常驻"

    jpeg = b"\xff\xd8" + b"tiny-jpeg-fixture" + b"\xff\xd9"
    fd, jpeg_path = tempfile.mkstemp(suffix=".jpg")
    with os.fdopen(fd, "wb") as fh:
        fh.write(jpeg)
    cli = S.StudentClient(S.StudentOptions(
        server="127.0.0.1:19004", ip="127.0.0.1", user="gui", pc="LAB2",
        mac="02:00:00:00:00:02", heartbeat=0, jpeg_path=jpeg_path),
        on_log=lambda *_a, **_k: None)
    cli.start()
    for _ in range(100):
        pump(app, 0.05)
        if tab.server.clients:
            break
    assert tab.server.clients, "student did not connect"
    pump(app, 0.8)
    assert 0x18 in cli.seen, cli.seen
    assert 0x5C in cli.seen, cli.seen
    # 官方流程：0x5C → 学生回 0x06 → 教师页显示解析后的身份
    def _student_row(pc):
        for iid in tab.stu_tree.get_children():
            if str(tab.stu_tree.item(iid, "values")[0]) == pc:
                return iid
        return None

    assert pump_until(app, lambda: _student_row("LAB2") is not None), \
        tab.stu_tree.get_children()
    _row = _student_row("LAB2")
    _vals = tab.stu_tree.item(_row, "values")
    assert _vals[0] == "LAB2" and _vals[2] == "10" and _vals[3] == "在线", _vals
    assert "已连接 1 台学生" in tab.lbl_student_state.cget("text")
    assert "gui" in tab.lbl_student_detail.cget("text")
    assert "02:00:00:00:00:02" in tab.lbl_student_detail.cget("text")

    # 默认视图是缩略图卡片；教师端心跳自动请求缩略图并归档到卡片
    assert tab.v_view.get() == "thumb" and tab._view == "thumb"
    assert _row in tab._cards, tab._cards.keys()
    assert tab._cards[_row].title_label.cget("text") == "LAB2"
    assert "在线" in tab._cards[_row].state_label.cget("text")
    assert pump_until(app, lambda: tab._students.get(_row, {}).get("thumb") == jpeg)
    assert 0x59 in cli.seen, "教师端应自动发送缩略图请求 0x59"
    tab.v_view.set("list")
    tab._apply_view()
    assert tab._view == "list"
    tab.v_view.set("thumb")
    tab._apply_view()
    assert tab._view == "thumb"

    before = cli.seen.get(0x18, 0)
    assert tab.send_enable()
    pump(app, 0.5)
    assert cli.seen.get(0x18, 0) > before, cli.seen

    # 业务按钮：身份请求用 0x5C，键盘锁用 0x70，远程命令用 0x0D
    assert tab.send_identity_request()
    assert tab.send_keyboard(True)
    assert tab.send_command()
    assert tab.send_exam_end()
    pump(app, 0.5)
    assert cli.seen.get(0x70, 0) >= 1, cli.seen
    assert cli.seen.get(0x0D, 0) >= 1, cli.seen
    assert cli.seen.get(0x35, 0) >= 1, cli.seen
    # 行为管控按钮打开二级弹窗
    tab._open_behavior()
    pump(app, 0.1)
    assert tab._behavior_dialog is not None
    tab._behavior_dialog.destroy()
    pump(app, 0.1)

    # 多学生：同时连接第二台，列表增加一行；广播命令两台都收到，断开后移除
    cli2 = S.StudentClient(S.StudentOptions(
        server="127.0.0.1:19004", ip="127.0.0.1", user="gui2", pc="LAB3",
        mac="02:00:00:00:00:03", seat=11, heartbeat=0, jpeg_path=jpeg_path),
        on_log=lambda *_a, **_k: None)
    cli2.start()
    try:
        assert pump_until(app, lambda: _student_row("LAB3") is not None), \
            tab.stu_tree.get_children()
        assert len(tab.stu_tree.get_children()) == 2
        assert "已连接 2 台学生" in tab.lbl_student_state.cget("text")
        _vals2 = tab.stu_tree.item(_student_row("LAB3"), "values")
        assert _vals2[0] == "LAB3" and _vals2[2] == "11" and _vals2[3] == "在线", _vals2
        assert len(tab._cards) == 2
        before2 = cli2.seen.get(0x5C, 0)
        assert tab.send_identity_request()
        assert pump_until(app, lambda: cli2.seen.get(0x5C, 0) > before2)
    finally:
        cli2.stop()
    assert pump_until(app, lambda: _student_row("LAB3") is None)
    assert len(tab.stu_tree.get_children()) == 1
    assert "已连接 1 台学生" in tab.lbl_student_state.cget("text")
    assert len(tab._cards) == 1

    cli.stop()
    tab.stop()
    pump(app, 0.2)
    assert str(tab.e_tip.cget("state")) == "normal" and str(tab.e_bch.cget("state")) == "normal"
    assert not tab.stu_tree.get_children(), tab.stu_tree.get_children()
    assert not tab._cards, tab._cards
    assert "等待学生连接" in tab.lbl_student_state.cget("text")
    try:
        os.unlink(jpeg_path)
    except OSError:
        pass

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

    # 伪学生端：顶部显示当前频道建议教师机；教师机行是已获取教师机下拉
    from oseasy_toolkit.features.home import status as _hst
    _hst.cache_clear()
    _hst.cache_put("channel", {"path": "skin/core.conf", "indices": [2], "n": 2,
                               "mask": 4, "text": "频道 2（掩码 4）"})
    _hst.cache_put("teachers", {
        "count": 1, "ips": ["10.13.0.57"], "channels": [2], "masks": [4],
        "reason": "ok", "text": "1 台教师机：10.13.0.57", "at": 1.0, "error": "",
        "items": [{"ip": "10.13.0.58", "channels": [3], "masks": [8]},
                  {"ip": "10.13.0.57", "channels": [2], "masks": [4]}]})
    try:
        stu = app.student
        stu._teacher_user_selected = False
        stu.refresh_auto()
        assert stu.lbl_channel.cget("text") == "频道 2", stu.lbl_channel.cget("text")
        assert stu.lbl_suggest.cget("text") == "建议的教师机：10.13.0.57", \
            stu.lbl_suggest.cget("text")
        vals = stu.cbo_teacher.cget("values")
        vals = tuple(vals) if not isinstance(vals, str) else tuple(vals.split("\n"))
        assert "频道 2 · 教师机IP 10.13.0.57" in vals, vals
        assert "频道 3 · 教师机IP 10.13.0.58" in vals, vals
        assert stu.v_teacher.get() == "频道 2 · 教师机IP 10.13.0.57", \
            stu.v_teacher.get()
        assert str(stu.cbo_teacher.cget("state")) == "readonly"
        assert ":9003" not in stu.lbl_suggest.cget("text")
        assert all(":9003" not in _one for _one in vals), vals
        assert not stu.v_manual.get() and stu.row_manual.winfo_manager() == "", \
            "默认不该让用户手动填教师机"
        assert str(stu.chk_manual.master) == str(stu.adv), \
            "手动指定教师机应在高级设置内"
        assert not hasattr(stu, "v_hb") and not hasattr(stu, "v_server"), \
            "用户/心跳/服务器等旧输入应移除"
        assert stu.adv.winfo_manager() == "", "高级设置默认应收起"
        assert stu._build_options().server == "10.13.0.57:9003"
        # 下拉切换：建议仍显示当前频道对应的教师机，连接改用所选教师机
        stu.v_teacher.set("频道 3 · 教师机IP 10.13.0.58")
        stu._on_teacher_selected()
        assert stu.lbl_suggest.cget("text") == "建议的教师机：10.13.0.57"
        assert stu._build_options().server == "10.13.0.58:9003"
        # 端口移到高级设置，地址不再拼接端口
        assert hasattr(stu, "v_port") and stu.v_port.get() == "9003"
        stu.v_port.set("19003")
        assert stu._build_options().server == "10.13.0.58:19003"
        for _bad in ("abc", "0", "70000"):
            stu.v_port.set(_bad)
            try:
                stu._build_options()
            except ValueError as _exc:
                assert "端口" in str(_exc), _exc
            else:
                raise AssertionError("非法教师机端口未被拒绝：%r" % _bad)
        stu.v_port.set("9003")
        stu._teacher_user_selected = False
        stu.refresh_auto()
        assert stu.v_teacher.get() == "频道 2 · 教师机IP 10.13.0.57"
        # 手动指定教师机在高级设置内，启用后停用下拉；地址只填 IPv4
        stu.v_adv.set(True)
        stu._sync_adv()
        assert stu.adv.winfo_manager() == "grid"
        stu.v_manual.set(True)
        stu._sync_manual()
        assert stu.row_manual.winfo_manager() == "grid", "勾选后应显示手动输入"
        assert stu.v_manual_target.get() == "10.13.0.57", stu.v_manual_target.get()
        assert str(stu.cbo_teacher.cget("state")) == "disabled"
        stu.v_port.set("19003")
        stu.v_manual_target.set("10.13.0.99")
        assert stu._build_options().server == "10.13.0.99:19003"
        stu.v_manual_target.set("10.13.0.99:19003")
        try:
            stu._build_options()
        except ValueError as _exc:
            assert "端口" in str(_exc), _exc
        else:
            raise AssertionError("手动地址里不应再允许写端口")
        stu.v_manual_target.set("999.1.1.1")
        try:
            stu._build_options()
        except ValueError as _exc:
            assert "IPv4" in str(_exc), _exc
        else:
            raise AssertionError("非法手动教师机地址未被拒绝")
        stu.v_manual.set(False)
        stu._sync_manual()
        assert stu.row_manual.winfo_manager() == ""
        assert str(stu.cbo_teacher.cget("state")) == "readonly"
        stu.v_port.set("9003")
        stu.v_adv.set(False)
        stu._sync_adv()
        # 顶部刷新教师机列表后的页面钩子：只刷新显示，不重新扫描
        _item = {"ip": "10.13.0.58", "channels": [2], "masks": [4]}
        _hst.cache_put("teachers", {"count": 1, "ips": ["10.13.0.58"],
                                    "channels": [2], "masks": [4], "reason": "ok",
                                    "text": "1 台", "at": 1.0, "error": "",
                                    "items": [_item]})
        stu._teacher_user_selected = False
        stu.on_teachers_refreshed({"ips": ["10.13.0.58"], "channels": [2],
                                   "masks": [4], "items": [_item]})
        assert stu.lbl_suggest.cget("text") == "建议的教师机：10.13.0.58"
        assert stu.v_teacher.get() == "频道 2 · 教师机IP 10.13.0.58"

        # 固定缩略图是高级设置里的可选项：默认关闭，关闭时禁用路径输入；
        # 启用后必须选择有效 JPEG，否则拒绝连接。
        assert not stu.v_use_jpeg.get(), "固定缩略图默认不应启用"
        assert "disabled" in stu.e_jpeg.state(), stu.e_jpeg.state()
        assert "disabled" in stu.btn_jpeg.state(), stu.btn_jpeg.state()
        assert stu._build_options().jpeg_path is None
        stu.v_jpeg.set("/definitely/not/here.jpg")
        assert stu._build_options().jpeg_path is None, "未启用时不应使用固定 JPEG"
        stu.v_use_jpeg.set(True)
        stu._sync_jpeg()
        assert "disabled" not in stu.e_jpeg.state()
        stu.v_jpeg.set("")
        try:
            stu._build_options()
        except ValueError as _exc:
            assert "固定缩略图" in str(_exc), _exc
        else:
            raise AssertionError("启用固定缩略图但未选文件时应拒绝连接")
        stu.v_jpeg.set("/definitely/not/here.jpg")
        try:
            stu._build_options()
        except ValueError as _exc:
            assert "不存在" in str(_exc), _exc
        else:
            raise AssertionError("固定缩略图路径不存在时应拒绝连接")
        _fd, _jpeg = tempfile.mkstemp(suffix=".jpg")
        os.close(_fd)
        with open(_jpeg, "wb") as _fh:
            _fh.write(b"\xff\xd8\xff\xd9")
        try:
            stu.v_jpeg.set(_jpeg)
            assert stu._build_options().jpeg_path == _jpeg
        finally:
            os.unlink(_jpeg)
        stu.v_use_jpeg.set(False)
        stu._sync_jpeg()
        assert "disabled" in stu.e_jpeg.state()
        stu.v_jpeg.set("")
    finally:
        _hst.cache_clear()

    # 学生端密码（原「退出密码」）在「OsEasy 配置」页；默认路径必须指向 <安装目录>/skin/core.conf
    pw = app.oseasy_config.core.password
    modal = os.path.basename(pw.v_conf.get())
    assert modal == "core.conf", pw.v_conf.get()
    assert "skin" in pw.v_conf.get().replace("\\", "/"), pw.v_conf.get()
    # 补丁页的工具子页各有日志格（否则操作结果只能去别的页签找）
    for name in ("backup", "fake_screen", "broadcast", "ffmpeg_sdl"):
        assert hasattr(getattr(app.patch, name), "log_panel"), name
    # OsEasy 配置页有自己的日志；学生端密码不再是补丁页子页签
    assert app.oseasy_config.log is not None
    assert app.patch.password is pw
    from oseasy_toolkit.app.gui.theme import controls as _theme_controls
    from oseasy_toolkit.app.gui.theme import notebook as _theme_notebook
    from oseasy_toolkit.app.gui.theme import panels as _theme_panels
    assert isinstance(app.oseasy_config.nb, _theme_notebook.ThemeTabs)
    assert isinstance(app.oseasy_config.core.btn_save, _theme_controls.ThemeButton)
    assert isinstance(app.oseasy_config.log, _theme_panels.ThemedLog)
    assert app.oseasy_config.core.log is app.oseasy_config.log
    assert app.oseasy_config.service.log is app.oseasy_config.log
    assert int(app.oseasy_config.log_card.grid_info()["column"]) == 1
    # 两个子页：配置 / 服务；MMPC 控制必须在「服务」里（不在配置里）
    assert [app.oseasy_config.nb.tab(i, "text") for i in (0, 1)] == ["配置", "服务"]
    svc_path = str(app.oseasy_config.service.btn_restart)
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
    check_oseasy_service_buttons(app, pump)

    # 频道框是 ttk.Spinbox（= 输入框 + 上下两个小控件，对应官方 up1/down1）；越界静默夹到 1–30
    assert isinstance(net.e_channel, _theme_controls.ThemeSpinbox), type(net.e_channel)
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

    # multi-config 的注意项与修正后的触发说明要在参数区真正渲染出来
    app.mmpc._select_cmd("multi-config")
    pump(app, 0.1)
    _texts = []
    for _w in app.mmpc.form_holder.winfo_children():
        try:
            _texts.append(str(_w.cget("text")))
        except Exception:
            pass
    assert any("SYSTEM" in t and "身份不是登录用户" in t for t in _texts), _texts
    assert any("btn_config" in t and "FUN_004a2980" in t for t in _texts), _texts
    app.mmpc._select_cmd("desktop-type")
    pump(app, 0.05)

    # 9030 / 8045：切换左侧命令时中列宽度必须稳定（三列共用 uniform 组）
    app.nb.select(app.mmpc)
    pump(app, 0.1)
    _mid_widths = []
    for _cmd in app.mmpc.pane.catalog.COMMANDS:
        app.mmpc._select_cmd(_cmd["type"])
        pump(app, 0.02)
        _mid_widths.append(app.mmpc.form_holder.master.winfo_width())
    assert len(set(_mid_widths)) == 1, _mid_widths
    app.mmpc._select_cmd("desktop-type")
    pump(app, 0.05)

    app.nb.select(app.liss)
    pump(app, 0.1)
    _mid_widths_8045 = []
    for _cmd in app.liss.catalog.COMMANDS:
        app.liss._select_cmd(_cmd["type"])
        pump(app, 0.02)
        _mid_widths_8045.append(app.liss.form_holder.master.winfo_width())
    assert len(set(_mid_widths_8045)) == 1, _mid_widths_8045
    app.liss._select_cmd(app.liss.catalog.COMMANDS[0]["type"])
    app.nb.select(app.mmpc)
    pump(app, 0.05)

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
