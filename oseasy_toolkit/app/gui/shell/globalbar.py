# -*- coding: utf-8 -*-
"""顶部全局执行方栏（1.30.0）：本机 / 远端单设备单选。

为什么放在页签**上面**：执行方是全局姿态，不是某一页的设置。任何页面执行动作前，
都应该能一眼看到「我现在操作的是哪台机器」——这是整套远端执行的安全底线。

设备列表来自「远程控制」页已连接的 Agent（单选，多选留到后期）。列表长度不可控
（一次连 100+ 台也正常），所以用下拉而不是平铺；页面没建过就不刷新，避免为了
一个空列表把远程控制页拉起来。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui import style as _theme

#: 刷新周期（毫秒）：连接/断开由面板维护，这里只做低成本轮询
TICK_MS = 3000


class GlobalBar(ttk.Frame):
    """执行方栏：单选（本机/远端）+ 远端设备下拉 + 状态说明。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=(6, 3))
        self.app = app
        self._map = {}
        self._labels = []
        self.v_mode = tk.StringVar(value="local")
        self.v_dev = tk.StringVar(value="")
        self.v_theme = tk.StringVar(
            value=_theme.mode_label(getattr(app, "theme_mode", "custom")))
        self._info_text = ""
        self._teachers_busy = False
        self._build()
        self.refresh()
        self.sync_info()
        self.after(TICK_MS, self._tick)

    def _build(self):
        # 竖线分隔「执行方」区；提权入口统一收在左上角菜单「文件 → 尝试提权」。
        ttk.Separator(self, orient="vertical").pack(side="left", fill="y",
                                                     padx=(0, 6))
        ttk.Label(self, text="执行方").pack(side="left")
        ttk.Radiobutton(self, text="本机", value="local", variable=self.v_mode,
                        command=self._changed).pack(side="left", padx=(6, 0))
        self.rb_remote = ttk.Radiobutton(self, text="远端", value="remote",
                                         variable=self.v_mode,
                                         command=self._changed)
        self.rb_remote.pack(side="left", padx=(2, 0))
        self.cb = ttk.Combobox(self, textvariable=self.v_dev, state="disabled",
                               width=26, values=())
        self.cb.pack(side="left", padx=(8, 4))
        self.cb.bind("<<ComboboxSelected>>", lambda _e: self._changed())
        # 第二条竖线把「刷新教师机列表」与执行方选择区分开
        ttk.Separator(self, orient="vertical").pack(side="left", fill="y",
                                                     padx=(8, 6))
        # 教师机列表来自 7777 广播缓存：清掉缓存后重新监听，结果写回同一份缓存
        self.btn_teachers = ttk.Button(self, text="刷新教师机列表",
                                       command=self.refresh_teachers)
        self.btn_teachers.pack(side="left")
        self.lbl = ttk.Label(self, text="", foreground="#666666")
        self.lbl.pack(side="left", padx=(10, 0))
        # 主题切换（1.49.2）：自绘 ttk 主题 ↔ 系统原生主题；实时生效并记住选择
        self.cb_theme = ttk.Combobox(
            self, textvariable=self.v_theme, state="readonly", width=5,
            values=[label for _mode, label in _theme.MODE_LABELS])
        self.cb_theme.pack(side="right", padx=(4, 6))
        self.cb_theme.hint_key = "界面主题"
        self.cb_theme.bind("<<ComboboxSelected>>", self._theme_changed)
        ttk.Label(self, text="主题").pack(side="right")
        ttk.Separator(self, orient="vertical").pack(side="right", fill="y",
                                                      padx=(8, 6))
        # 右侧常驻摘要：当前设备（本机地址、当前教师机、频道）。只读缓存，不扫端口。
        self.lbl_info = ttk.Label(self, text="", foreground="#1f4e79")
        self.lbl_info.pack(side="right", padx=(0, 6))

    # ------------------------------------------------------------------ 设备
    def devices(self):
        """已连接的远端目标（不建页：没打开过远程控制页就是空列表）。"""
        tab = self.app.built_page("remote")
        panel = getattr(tab, "agent_panel", None) if tab is not None else None
        out = []
        for view in getattr(panel, "_targets", None) or []:
            if getattr(view, "online", False):
                out.append(view)
        return out

    def refresh(self):
        views = self.devices()
        labels, mapping = [], {}
        for view in views:
            name = (view.host or "?") + "（" + (view.ports_text() or "-") + "）"
            labels.append(name)
            mapping[name] = view
        self._map = mapping
        same = labels == self._labels
        self._labels = labels
        try:
            if not same:
                # 列表没变就别每 3 秒重配一次下拉：重建 values 会打断用户正在展开
                # 的选择框，100 台时还要每次拼一遍字符串（1.34.0）。
                self.cb.configure(values=labels)
            if labels and self.v_dev.get() not in mapping:
                self.v_dev.set(labels[0])
            elif not labels:
                self.v_dev.set("")
        except tk.TclError:
            return
        self._sync_dev()
        self._changed(quiet=True)
        return labels

    # -------------------------------------------------------- 教师机列表
    def refresh_teachers(self):
        """清掉教师机列表缓存，重新通过 7777 广播获取并更新所有已建页面。"""
        if self._teachers_busy:
            return
        from oseasy_toolkit.features.home import status as HOME
        self._teachers_busy = True
        try:
            self.btn_teachers.configure(state="disabled", text="刷新中…")
        except tk.TclError:
            return
        self._say("正在刷新教师机列表（最多 3 秒）…", "#b26a00")

        def done(result):
            self._teachers_busy = False
            try:
                self.btn_teachers.configure(state="normal", text="刷新教师机列表")
            except tk.TclError:
                pass
            self._say("教师机列表已刷新", "#1e7b34")
            self._apply_teachers(result)

        def failed(exc):
            self._teachers_busy = False
            try:
                self.btn_teachers.configure(state="normal", text="刷新教师机列表")
            except tk.TclError:
                pass
            self._say("刷新教师机列表失败：%s" % exc, "#b00020")

        self.app.bg.submit(lambda: HOME.refresh_teachers(timeout=3.0),
                           on_done=done, on_error=failed)

    def _apply_teachers(self, result):
        """把新扫描结果同步给首页卡片与已建页面（高级页/其他页的教师机输入框）。"""
        home = self.app.built_page("home")
        if home is not None:
            home._fill("teachers", result)
            return
        self.sync_info()
        for page in self.app.built_tabs():
            hook = getattr(page, "on_teachers_refreshed", None)
            if callable(hook):
                try:
                    hook(result)
                except Exception:        # noqa: BLE001 - 页面钩子失败不影响刷新
                    pass

    # -------------------------------------------------------------- 顶部摘要
    def sync_info(self):
        """刷新右侧摘要：本机地址、当前教师机、频道。

        数据全部来自首页采集写入的缓存（启动时自动扫一次教师机），这里既不读盘
        也不绑 7777：顶部栏每 3 秒刷一次，扫一次端口就够全局用（1.43.0）。
        """
        from oseasy_toolkit.features.home import status as HOME
        try:
            local = HOME.current_local_ip()
            teacher = HOME.current_teacher()
        except Exception:                # noqa: BLE001 - 摘要失败不该影响操作
            return
        channel = teacher.get("channel")
        text = "本机 %s · 教师机 %s · 频道 %s" % (
            local or "-", teacher.get("ip") or "未发现",
            channel if channel is not None else "未读到")
        if text == self._info_text:
            return
        self._info_text = text
        try:
            self.lbl_info.config(text=text)
        except tk.TclError:
            pass

    # -------------------------------------------------------------- 控件状态
    def _dev_state(self):
        """下拉框的可用性：执行方为「远端」且确有在线目标时才可操作。"""
        if self.v_mode.get() != "remote":
            return "disabled"
        return "readonly" if self._labels else "disabled"

    def _sync_dev(self):
        """执行方决定远端下拉的可用性：选「本机」时置灰。

        下拉只对远端有意义：本机模式下留着可点的下拉，会让人以为
        「选一下设备就能远端执行」，而实际执行方仍是本机（1.42.2）。
        主机列表由远程控制页在目标增删/上下线时主动调用 refresh() 实时同步。
        """
        try:
            self.cb.configure(state=self._dev_state())
        except tk.TclError:
            pass

    def _tick(self):
        try:
            if not self.winfo_exists():
                return
            guard = getattr(self.app, "drag_guard", None)
            if guard is not None and getattr(guard, "active", False):
                self.after(max(TICK_MS, 1500), self._tick)
                return
            self.refresh()
            self.sync_info()
        except tk.TclError:
            return                      # 窗口已销毁：安静停掉，不再每 3 秒报错
        self.after(TICK_MS, self._tick)

    # ------------------------------------------------------------------ 切换
    def _theme_changed(self, _event=None):
        mode = _theme.mode_from_label(self.v_theme.get())
        self.app.set_theme(mode)

    def sync_theme(self):
        """主题切换后把下拉框同步到当前模式（避免外部切换后不同步）。"""
        try:
            self.v_theme.set(_theme.mode_label(
                getattr(self.app, "theme_mode", "custom")))
        except tk.TclError:
            pass

    def _changed(self, quiet=False):
        ex = self.app.executor
        remote = self.v_mode.get() == "remote"
        self._sync_dev()
        view = self._map.get(self.v_dev.get())
        if remote and view is not None:
            ex.set_remote(view.agent, view.host)
            self._say("之后的动作在 %s 上执行" % (view.host or "远端"), "#b26a00")
            return ex.describe()
        ex.clear()
        if remote:
            # 选了「远端」却没有可用目标（掉线 / 还没连）：绝不能停在「远端」这个假象上。
            # 否则 executor 已经回落本机、界面还写着远端，下一次页面动作会静默打在本机
            # 上——补丁/解锁/投毒这类操作就是打到操作者自己的机器（1.33.0）。
            self.v_mode.set("local")
            self._sync_dev()
            self._say("目标已不在线：已切回「本机」执行", "#b00020")
        else:
            self._say("", "#666666")
        return ex.describe()

    def _say(self, text, colour):
        try:
            self.lbl.config(text=text, foreground=colour)
        except tk.TclError:
            pass


__all__ = ["GlobalBar", "TICK_MS"]
