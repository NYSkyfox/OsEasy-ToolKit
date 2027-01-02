# -*- coding: utf-8 -*-
"""界面主题：自绘 ttk 主题（oseasy）、顶栏切换、底栏同步、偏好保存与纯 tk 跟随。"""
from __future__ import annotations

import tkinter as tk

from gui._util import pump


def run(app):
    """自绘/原生主题切换要实时生效、可来回切，且不影响已建页面。"""
    from oseasy_toolkit.app.gui import style as T
    from oseasy_toolkit.app.gui.theme import palette as PAL
    from oseasy_toolkit.features.preferences import settings as prefs

    bar = app.globalbar
    assert hasattr(bar, "cb_theme") and hasattr(bar, "v_theme"), \
        "顶栏缺少主题切换下拉框"
    _modes = [label for _mode, label in T.available_modes(app.style)]
    assert list(bar.cb_theme.cget("values")) == _modes, bar.cb_theme.cget("values")
    assert _modes[:1] == ["OE"], _modes
    assert all(one == one.upper() for one in _modes), _modes
    if "clam" in app.style.theme_names():
        assert "CLAM" in _modes, _modes
    assert bar.cb_theme.hint_key == "界面主题"
    # 默认 OE 自绘主题：ttk 控件由 oseasy 接管
    assert app.theme_mode == "oe", app.theme_mode
    assert app.style.theme_use() == T.CUSTOM_THEME == "oseasy"
    assert bar.v_theme.get() == "OE", bar.v_theme.get()
    assert "OE" in app.env_text.get(), app.env_text.get()
    # 主操作按钮用品牌蓝白字（不再橘红白字）；标题栏次要按钮同栏底描边
    from oseasy_toolkit.app.gui.theme.controls import ThemeButton
    _pbtn = ThemeButton(app, "主操作", variant="primary",
                        command=lambda: None)
    _hbtn = ThemeButton(app, "次操作", variant="header",
                        command=lambda: None)
    assert _pbtn._base_bg == PAL.ACTION_BG and PAL.ACTION_BG != PAL.ACCENT
    assert _hbtn._base_bg == PAL.HEADER_BG
    assert _pbtn._style["disabled_bg"] == PAL.ACTION_DISABLED_BG
    assert _pbtn._style["disabled_fg"] == PAL.ACTION_DISABLED_FG
    _pbtn.destroy()
    _hbtn.destroy()
    # ThemeButton：初始禁用也必须有事件绑定，之后 configure(state="normal") 才能点击
    _clicks = []
    _dbtn = ThemeButton(app, "禁用后启用", command=lambda: _clicks.append(1),
                        state="disabled")
    _dbtn.pack()
    pump(app, 0.05)
    _dbtn.event_generate("<ButtonPress-1>")
    _dbtn.event_generate("<ButtonRelease-1>")
    pump(app, 0.05)
    assert _clicks == [], _clicks
    _dbtn.configure(state="normal")
    pump(app, 0.05)
    _dbtn.event_generate("<ButtonPress-1>")
    _dbtn.event_generate("<ButtonRelease-1>")
    pump(app, 0.05)
    assert _clicks == [1], _clicks
    _dbtn.destroy()
    custom_btn_bg = str(app.style.lookup("TButton", "background")).lower()
    assert custom_btn_bg == PAL.CARD.lower(), custom_btn_bg
    assert str(app.style.lookup("TFrame", "background")).lower() == \
        PAL.CARD.lower()
    assert str(app.style.lookup("TLabelframe", "background")).lower() == \
        PAL.CARD.lower()
    assert str(app.style.lookup("TLabelframe.Label", "foreground")).lower() == \
        PAL.HEADER_DARK.lower()
    # 选中页签下方是橙色横条元素（不是方块背景）
    tab_layout = str(app.style.layout("TNotebook.Tab"))
    assert "Oseasy.TabAccent" in tab_layout, tab_layout
    # 自绘模式下 LabelFrame 标题挂带橙色竖杠的 labelwidget；切原生后自动退回普通标题
    lfs = [w for w in app.home.winfo_children()
           if w.winfo_class() == "TLabelframe"]
    assert lfs and str(lfs[0].cget("labelwidget")) != "", \
        "自绘模式下标题应带左侧竖杠"

    # 纯 tk 控件（Text）跟随主题：新建控件应拿到自绘配色，切原生后还原
    probe = tk.Text(app, height=1, width=8)
    probe.pack()
    pump(app, 0.1)
    assert str(probe.cget("foreground")).lower() == PAL.TEXT.lower(), \
        probe.cget("foreground")

    # 通过顶栏下拉切到 CLAM 原生主题
    _native_label = "CLAM" if "CLAM" in _modes else _modes[-1]
    _native_mode = T.mode_from_label(_native_label)
    bar.v_theme.set(_native_label)
    bar._theme_changed()
    pump(app, 0.2)
    assert app.theme_mode == _native_mode and T.current_mode(app) == _native_mode
    assert app.style.theme_use() == _native_mode
    assert app.style.theme_use() == T.native_theme(app)
    assert app.style.theme_use() != T.CUSTOM_THEME
    assert _native_label in app.theme_name and _native_label in app.env_text.get()
    native_btn_bg = str(app.style.lookup("TButton", "background")).lower()
    assert native_btn_bg != custom_btn_bg, (native_btn_bg, custom_btn_bg)
    assert bar.v_theme.get() == _native_label
    assert all(str(w.cget("labelwidget") or "") == "" for w in lfs), \
        "原生模式下标题应退回普通 ttk 标题"
    assert str(probe.cget("foreground")).lower() != PAL.TEXT.lower(), \
        "纯 tk Text 应随主题恢复原生配色"

    # 再切回自绘：底栏/顶栏/ttk 样式/纯 tk 控件一起恢复，偏好落盘
    assert app.set_theme("oe") is True
    pump(app, 0.2)
    assert app.theme_mode == "oe" and app.style.theme_use() == T.CUSTOM_THEME
    assert bar.v_theme.get() == "OE" and "OE" in app.env_text.get()
    assert str(app.style.lookup("TButton", "background")).lower() == custom_btn_bg
    assert str(probe.cget("foreground")).lower() == PAL.TEXT.lower()
    assert all(str(w.cget("labelwidget") or "") != "" for w in lfs), \
        "切回自绘后标题竖杠应恢复"
    assert prefs.get("theme_mode") == "oe", prefs.get("theme_mode")
    probe.destroy()
    pump(app, 0.05)

    # ---- 统一日志区：独立 LogArea，页面日志均带保存/清空按钮 ----
    from oseasy_toolkit.app.gui.common.log_area import LogArea
    areas = [app.home.logbox, app.unlock.log, app.other.log,
             app.advanced.log, app.capture.log, app.arp.log_frame,
             app.voi.log_area, app.mount.logbox,
             app.patch.log_area, app.patch.memory.log_area,
             app.patch.backup.log_area, app.patch.broadcast.log_area,
             app.patch.fake_screen.log_area, app.patch.ffmpeg_sdl.log_area]
    for area in areas:
        assert isinstance(area, LogArea), type(area)
        assert area.btn_save.cget("text") == "保存", area.btn_save.cget("text")
        assert area.btn_clear.cget("text") == "清空", area.btn_clear.cget("text")
    # 伪学生端与伪教师端一致：使用独立自绘日志卡片，同样带保存/清空
    from oseasy_toolkit.app.gui.theme.panels import ThemedLog
    assert isinstance(app.student.log, ThemedLog)
    assert isinstance(app.oseasy_config.log, ThemedLog)
    assert app.student.log_save.cget("text") == "保存"
    assert app.student.log_clear.cget("text") == "清空"
    # 日志区自带的保存/清空确实作用在同一块面板上
    box = app.advanced.log
    box.clear()
    assert box.dump().strip() == ""
    box.log("统一日志区测试", "info")
    assert "统一日志区测试" in box.dump()
    import os as _os, tempfile as _tempfile
    from oseasy_toolkit.app.gui.common import widgets as _cw
    _tmp = _os.path.join(_tempfile.mkdtemp(), "logarea.log")
    _orig_save = _cw.filedialog.asksaveasfilename
    _cw.filedialog.asksaveasfilename = lambda **_kw: _tmp
    try:
        assert box.save() == _tmp
    finally:
        _cw.filedialog.asksaveasfilename = _orig_save
    assert "统一日志区测试" in open(_tmp, encoding="utf-8").read()
    box.clear()

    # ---- 页签下划线动画：全局 ttk.Notebook 与教师端自绘 ThemeTabs ----
    from oseasy_toolkit.app.gui.theme.tab_anim import TtkNotebookUnderline
    from oseasy_toolkit.app.gui.theme.stack_notebook import StackUnderline
    anim = app.nb._tab_underline
    assert isinstance(anim, (TtkNotebookUnderline, StackUnderline))
    # 自绘主 Notebook：视觉页签顺序必须与索引一致（按需建页替换占位页后不能跑到末尾）
    _xs = [int(entry["box"].winfo_x()) for entry in app.nb._entries]
    assert _xs == sorted(_xs), _xs
    app.nb.select(2)
    pump(app, 0.3)
    anim.set_hover(None)
    pump(app, 0.3)
    cur = anim._current
    assert cur is not None and cur in anim._rects
    rect = anim._rects[cur]
    idle_w = max(4.0, rect[2] * anim.idle_scale)
    assert abs(anim._active.width - idle_w) <= 1.5, (anim._active.width, idle_w)
    anim.set_hover(cur)
    pump(app, 0.3)
    assert abs(anim._active.width - rect[2]) <= 1.5, (anim._active.width, rect[2])
    other = 0 if cur != 0 else 1
    anim.set_hover(other)
    pump(app, 0.3)
    assert anim._hoverbar.visible
    assert abs(anim._hoverbar.width - anim._rects[other][2]) <= 1.5
    assert anim._hoverbar.color == PAL.TAB_HOVER_BAR
    anim.set_hover(None)
    pump(app, 0.35)
    assert not anim._hoverbar.visible
    new_idx = 1 if cur != 1 else 2
    app.nb.select(new_idx)
    pump(app, 0.35)
    assert anim._current == anim._current_index()
    geom = anim._abs_geom(anim._current, False)
    assert geom is not None
    assert abs(anim._active.x - geom[0]) <= 1.5, (anim._active.x, geom[0])
    assert abs(anim._active.width - geom[2]) <= 1.5
    # 快速连续切页：旧动画必须被取消，最终停在最后目标
    for _idx in (4, 2, 6, 3):
        app.nb.select(_idx)
    pump(app, 0.45)
    geom = anim._abs_geom(anim._current, False)
    assert anim._active._job is None
    assert abs(anim._active.x - geom[0]) <= 1.5
    assert abs(anim._active.width - geom[2]) <= 1.5

    app.nb.select(app.teacher)
    pump(app, 0.35)
    # 主 Notebook 改为常驻页面栈：切走的首页仍保持地图，可见性由栈顶与活动标记决定
    assert app.home.winfo_ismapped() and app.teacher.winfo_ismapped()
    from oseasy_toolkit.app.gui.common.visibility import is_shown
    assert is_shown(app.teacher) and not is_shown(app.home)
    tb = app.teacher.nb
    pages = tb.pages()
    assert tb._active_bar.visible
    # 下划线 Canvas 必须真正盖在页签盒上层（Canvas.lift 是 tag_raise，曾导致不可见）
    _sx = tb._strip.winfo_rootx() + int(tb._active_bar.x + tb._active_bar.width / 2)
    _sy = tb._strip.winfo_rooty() + 1
    assert tb._strip.winfo_containing(_sx, _sy) is tb._strip, \
        ("教师端页签下划线被遮挡", tb._strip.winfo_containing(_sx, _sy))
    tb._set_hover_page(None)
    pump(app, 0.3)
    box0 = tb.entry_of(pages[0])["box"]
    idle = max(4.0, box0.winfo_width() * tb._style["accent_scale"])
    assert abs(tb._active_bar.width - idle) <= 1.5
    tb.select(pages[1])
    pump(app, 0.35)
    geom = tb._entry_geom(tb.entry_of(pages[1]), False)
    assert geom is not None
    assert abs(tb._active_bar.x - geom[0]) <= 1.5
    assert abs(tb._active_bar.width - geom[2]) <= 1.5
    box1 = tb.entry_of(pages[1])["box"]
    tb._set_hover_page(pages[1])
    pump(app, 0.3)
    assert abs(tb._active_bar.width - box1.winfo_width()) <= 1.5
    tb._set_hover_page(pages[0])
    pump(app, 0.3)
    assert tb._hover_bar.visible
    assert abs(tb._hover_bar.width - box0.winfo_width()) <= 1.5
    tb._set_hover_page(None)
    pump(app, 0.35)
    assert not tb._hover_bar.visible

    # 原生主题下全局与教师端自绘页签横条全部隐藏；切回自绘恢复
    app.set_theme("clam")
    pump(app, 0.35)
    assert not anim.canvas.winfo_ismapped()
    assert not anim._active.visible
    assert not tb._strip.winfo_ismapped()
    assert not tb._active_bar.visible
    app.set_theme("oe")
    pump(app, 0.35)
    assert anim.canvas.winfo_ismapped() and anim._active.visible
    assert tb._strip.winfo_ismapped() and tb._active_bar.visible

    # ---- 教师端功能区图标：去彩色方块；白图标按按钮配色，自带颜色保持原色 ----
    from oseasy_toolkit.app.gui.theme.tiles import IconTile
    app.nb.select(app.teacher)
    pump(app, 0.1)

    def _walk(widget):
        yield widget
        for child in widget.winfo_children():
            for one in _walk(child):
                yield one

    tiles = [w for w in _walk(app.teacher.func_area)
             if isinstance(w, IconTile) and w.photo is not None]
    assert tiles, "教师端功能区应加载皮肤图标"
    by_text = {}
    for tile in tiles:
        by_text.setdefault(str(tile.button.cget("text")), tile)
        assert str(tile.badge.cget("bg")) == str(tile.cget("bg")), \
            "教师端图标不应再有彩色方块: %s" % tile.button.cget("text")

    def _colors(tile):
        photo = tile.photo
        return {photo.get(xx, yy) for yy in range(photo.height())
                for xx in range(photo.width())}

    assert (43, 108, 176) in _colors(by_text["发送握手"]), "白图标应按按钮配色着色"
    assert (30, 83, 148) in _colors(by_text["行为管控"]), \
        "自带高光图标应沿用自身颜色"
    assert (35, 24, 21) in _colors(by_text["在线考试"]), \
        "自带完整颜色的图标应保留原图"

    # ---- 窗口拖动守卫：位置变化暂停动画，resize 不触发，停手后恢复 ----
    guard = app.drag_guard
    assert guard is not None and not guard.active
    geo = app.geometry()
    x0, y0 = app.winfo_x(), app.winfo_y()
    w0, h0 = app.winfo_width(), app.winfo_height()
    events = []

    class Observer:
        def on_drag_start(self):
            anim.set_hover(anim._current)
            events.append(("start", guard.active, anim._active._job))

        def on_drag_end(self):
            events.append(("end", guard.active, None))

    observer = Observer()
    guard.subscribe(observer)
    try:
        app.geometry("+%d+%d" % (x0 + 30, y0 + 15))
        pump(app, 0.5)
        assert events and events[0] == ("start", True, None), events
        assert events[-1] == ("end", False, None), events
        assert not guard.active, "停手超过防抖时间后应恢复"
        anim.set_hover(None)
        pump(app, 0.2)
        # 恢复后悬停动画可正常完成（不残留被暂停的任务）
        _cur = anim._current
        if _cur is not None and _cur in anim._rects:
            anim.set_hover(_cur)
            pump(app, 0.3)
            assert anim._active._job is None
            assert abs(anim._active.width - anim._rects[_cur][2]) <= 2.0
            anim.set_hover(None)
            pump(app, 0.25)
        events.clear()
        app.geometry("%dx%d" % (w0 + 20, h0 + 10))
        pump(app, 0.3)
        assert (app.winfo_width(), app.winfo_height()) != (w0, h0), "窗口未调整尺寸"
        assert not events and not guard.active, events
    finally:
        guard.unsubscribe(observer)
        app.geometry(geo)
        pump(app, 0.35)


__all__ = ["run"]
