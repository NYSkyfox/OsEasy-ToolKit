# -*- coding: utf-8 -*-
"""首页：状态总览（本机 / OsEasy / 运行状态 / 教师机 / 工具箱）。

四个设计要点，都是为了「首页不能拖慢启动」：

  * **骨架先画**：构造函数里只有 LabelFrame 与「读取中…」，**不读盘、不起进程**；
  * **after_idle 再读**：窗口先出来，然后后台线程逐项回填 —— 本机信息（毫秒级）
    先出现，不会为了等 7777 广播把整页拖住；
  * **教师机扫描在启动后自动跑一次**（1.43.0）：它同样在后台线程里进行，窗口该画的
    先画完；结果进缓存供其它功能直接复用，需要重扫请点顶部「刷新教师机列表」；
  * **刷新走 TTL 缓存**：文件类 5 秒、版本号 60 秒，切页签回来不会重新读一遍。
"""
from __future__ import annotations

import os
import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.common.widgets import LogPanel
from oseasy_toolkit.features.discovery import arp as ARP
from oseasy_toolkit.features.home import status
from oseasy_toolkit.platform.win import netuse

#: 卡片 -> [(字段名, 显示名)]；顺序即界面顺序
CARD_FIELDS = {
    "device": (("host", "计算机名"), ("user", "当前用户"),
               ("system", "系统"), ("arch", "架构"),
               ("cpu", "处理器"), ("mem", "内存"),
               ("ip", "本机地址"), ("mac", "网卡 MAC"),
               ("priv", "权限")),
    "oseasy": (("dir", "安装目录"),
               ("version", "OsEasy 版本"), ("mode", "本机角色"),
               ("voi", "VOI 还原模式"),
               ("channel", "当前频道"), ("core", "core.conf"),
               ("missing", "缺失文件"), ("disk", "安装盘")),
    "runtime": (("service", "MMPC 服务"), ("running", "在跑的进程"),
                ("stopped", "没在跑的进程"), ("broadcast", "屏幕广播"),
                ("note", "说明")),
    "teacher": (("channel", "本机频道"), ("count", "教师机数量"),
                ("ips", "教师机地址"), ("channels", "听到的频道"),
                ("scan", "上次扫描")),
    "toolkit": (("version", "工具箱版本"), ("python", "Python"),
                ("bits", "位数"), ("startup", "本次启动耗时"),
                ("tabs", "页签数量")),
}

#: 卡片标题
CARD_TITLES = {
    "device": "本机",
    "oseasy": "OsEasy 安装与版本",
    "runtime": "OsEasy 运行状态",
    "teacher": "教师机（7777 广播）",
    "toolkit": "工具箱",
}


class HomeTab(ttk.Frame):
    """首页：一屏看完本机、OsEasy、运行状态、教师机、工具箱。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self._values = {}
        self._labels = {}
        self._loading = False
        self._pending = None          # 扫描期间点的刷新：完成后补跑一次
        self._install_override = ""
        self._build()
        # 先把窗口让出来，再去读各项状态（不阻塞启动）；教师机随首次刷新一起扫
        self.app.after_idle(lambda: self.refresh(teacher_scan=True))

    # ---- 装配 ----
    def _build(self):
        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(4, weight=1)

        head = ttk.Frame(self)
        head.grid(row=0, column=0, columnspan=2, sticky="we")
        ttk.Label(head, text="本机与 OsEasy 状态总览").pack(side="left")
        self.lbl_time = ttk.Label(head, text="尚未读取", foreground="#666666")
        self.lbl_time.pack(side="left", padx=(12, 0))

        bar = ttk.Frame(self)
        bar.grid(row=1, column=0, columnspan=2, sticky="we", pady=(6, 0))
        self.btn_refresh = ttk.Button(bar, text="刷新", command=self.refresh)
        self.btn_refresh.pack(side="left")
        self.btn_open = ttk.Button(bar, text="打开 OsEasy 安装目录",
                                   command=self.open_dir)
        self.btn_open.pack(side="left", padx=(6, 0))
        self.btn_copy = ttk.Button(bar, text="复制报告", command=self.copy_report)
        self.btn_copy.pack(side="left", padx=(6, 0))
        self.lbl_state = ttk.Label(bar, text="", foreground="#666666")
        self.lbl_state.pack(side="left", padx=(12, 0))

        # 卡片：左上/右上/…共 5 张，第 3 行放提示
        self._card(2, 0, "device")
        self._card(2, 1, "oseasy")
        self._card(3, 0, "runtime")
        self._card(3, 1, "teacher")
        self._card(4, 0, "toolkit")
        self._hint(4, 1)

        # 日志默认收起：这一页是只读总览，正常用的时候日志一直是空的，
        # 却固定占掉底部 150 像素；任何一条消息进来会自动展开（1.37.0）
        self.logbox = ttk.LabelFrame(self, text="日志", padding=4)
        self.logbox.grid(row=5, column=0, columnspan=2, sticky="nsew", pady=(6, 0))
        self.logbox.columnconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(5, weight=0)
        self.v_log_open = tk.BooleanVar(value=False)
        self.btn_log = ttk.Checkbutton(self.logbox, text="展开日志",
                                      variable=self.v_log_open,
                                      command=self._toggle_log)
        self.btn_log.grid(row=0, column=0, sticky="w")
        self.panel = LogPanel(self.logbox, height=7)
        self.panel.grid(row=1, column=0, sticky="nsew")
        self.panel.grid_remove()

    def _card(self, row, column, key):
        frame = ttk.LabelFrame(self, text=CARD_TITLES[key], padding=6)
        frame.grid(row=row, column=column, sticky="nsew",
                   padx=(0, 6) if column == 0 else (6, 0), pady=(6, 0))
        frame.columnconfigure(1, weight=1)
        for index, (field, label) in enumerate(CARD_FIELDS[key]):
            ttk.Label(frame, text=label, foreground="#666666").grid(
                row=index, column=0, sticky="w", pady=1)
            value = ttk.Label(frame, text="读取中…", justify="left",
                              wraplength=560)
            value.grid(row=index, column=1, sticky="w", padx=(10, 0), pady=1)
            self._labels[(key, field)] = value

    def _hint(self, row, column):
        frame = ttk.LabelFrame(self, text="提示", padding=6)
        frame.grid(row=row, column=column, sticky="nsew",
                   padx=(6, 0), pady=(6, 0))
        frame.columnconfigure(0, weight=1)
        lines = (
            "角色与频道：TeaSide.ini 的 Flag（1=教师端 / 0=学生端）与 skin/core.conf 的 /channel/N/。",
            "角色只在 MMPC 服务启动时读一次 —— 改了 TeaSide.ini 不重启服务不生效。",
            "教师机：7777 的 teacherip 广播，频道不匹配的会被过滤。",
            "教师机列表启动时自动扫描一次；需要重扫请点顶部「刷新教师机列表」。",
            "VOI 还原模式来自 VOI 内核驱动的 OS 记录；要看明细或修改，去「VOI 还原」页。",
            "服务/进程两项只在 Windows 上有效，其它平台会写明原因。",
        )
        for index, text in enumerate(lines):
            ttk.Label(frame, text="· " + text, wraplength=640, justify="left",
                      anchor="w").grid(row=index, column=0, sticky="we",
                                       pady=(0, 3))

    # ---- 取值 ----
    def log(self, text, tag="info"):
        def show():
            self._auto_open_log()          # 有消息才展开：收起时也不吞消息
            self.panel.log(text, tag)
        self.app.bg.post(show)

    def _toggle_log(self):
        """日志展开/收起：收起时把第 5 行的伸缩权重让给上面的卡片。"""
        opened = bool(self.v_log_open.get())
        if opened:
            self.panel.grid()
            self.logbox.rowconfigure(1, weight=1)
            self.rowconfigure(5, weight=1)
            self.btn_log.configure(text="收起日志")
        else:
            self.panel.grid_remove()
            self.logbox.rowconfigure(1, weight=0)
            self.rowconfigure(5, weight=0)
            self.btn_log.configure(text="展开日志")

    def _auto_open_log(self):
        if not self.v_log_open.get():
            self.v_log_open.set(True)
            self._toggle_log()

    def _set(self, card, field, text):
        label = self._labels.get((card, field))
        if label is not None:
            label.config(text=text)

    def _install_dir(self):
        if self._install_override:
            return self._install_override
        value = self._values.get("install") or {}
        return value.get("dir") or ""

    def set_install_dir(self, path):
        """外部指定要诊断的安装目录。

        两个用途：截图脚本要用样本目录（否则 Linux 上没有 C:\Program Files）；
        将来也可以跟随「补丁页」当前选中的目录。传空串 = 回到自动探测。
        """
        self._install_override = (path or "").strip()
        return self._install_override

    # ---- 加载 ----
    def refresh(self, teacher_scan=False, force=False):
        """读一遍状态：后台线程采集、主线程逐项填（不阻塞界面）。"""
        if self._loading:
            # 启动扫描（最长 3 秒）期间的点击不能静默丢掉：记下来，跑完补一次
            self._pending = (teacher_scan, force)
            return
        if force:
            status.cache_clear()
        self._loading = True
        self.lbl_state.config(text="读取中…" if not teacher_scan else "扫描教师机…",
                              foreground="#b26a00")
        if teacher_scan:
            self._set("teacher", "scan", "扫描中（最多 3 秒）…")
        install_dir = self._install_dir()

        def report(key, value, ms):
            self.app.bg.post(lambda key=key, value=value: self._fill(key, value))

        def work():
            return status.collect(report, install_dir=install_dir,
                                  teacher_scan=teacher_scan,
                                  teacher_timeout=3.0, ifaces=ARP.ifaces)

        self.app.bg.submit(work, on_done=self._done,
                           on_error=lambda exc: self.app.bg.post(
                               lambda: self._failed(exc)))

    def _done(self, _result=None):
        self._loading = False
        # 教师机一格不在这里兜底：结果由 _show_teachers 写入，而回填是排队执行的，
        # 在这里写会把它覆盖成「未取到」（1.43.0 实测到过这个顺序问题）。
        stamp = time.strftime("%H:%M:%S")
        self.lbl_time.config(text="上次刷新 %s" % stamp)
        self.lbl_state.config(text="完成", foreground="#1e7b34")
        pending, self._pending = self._pending, None
        if pending is not None:
            self.refresh(teacher_scan=pending[0], force=pending[1])

    def _failed(self, exc):
        self._loading = False
        self.lbl_state.config(text="读取失败", foreground="#b00020")
        self.panel.log("读取状态失败：%s" % exc, "err")

    # ---- 回填 ----
    def _fill(self, key, value):
        self._values[key] = value
        show = getattr(self, "_show_" + key, None)
        if show is not None:
            show(value)
        if key in ("teachers", "device", "channel"):
            # 顶部栏显示的是同一份缓存的摘要，扫完立刻同步，不必等它的 3 秒轮询
            bar = getattr(self.app, "globalbar", None)
            if bar is not None:
                bar.sync_info()
        if key == "teachers":
            # 高级页/其他页的教师机输入框跟着缓存更新（已建页面才通知）
            for page in self.app.built_tabs():
                if page is self:
                    continue
                hook = getattr(page, "on_teachers_refreshed", None)
                if callable(hook):
                    try:
                        hook(value)
                    except Exception:        # noqa: BLE001 - 页面钩子失败不影响首页
                        pass

    def _show_install(self, value):
        path = value.get("dir") or ""
        source = value.get("source") or ""
        if value.get("exists"):
            # 找到就只写路径；来源（服务/进程）附在括号里，方便判断是不是默认安装
            text = path + ("（%s）" % source if source else "")
        else:
            text = "未知"
        self._set("oseasy", "dir", text)
        self._set("oseasy", "core", value.get("core_conf") or "未找到")
        missing = value.get("missing") or []
        self._set("oseasy", "missing", "，".join(missing) if missing else "无")

    def _show_version(self, value):
        self._set("oseasy", "version",
                  value.get("text") if value.get("found") else "读不到 version 文件")

    def _show_mode(self, value):
        self._set("oseasy", "mode", "%s（Flag=%s）" % (value.get("role"),
                                                      value.get("flag")))

    def _show_voi(self, value):
        """VOI 还原模式（两段：短标签 + 详情），读不到就照实写原因。"""
        text = value.get("text") or "-"
        mode = value.get("mode") or ""
        if value.get("ok") and mode:
            text = "%s · %s" % (text, mode)
        self._set("oseasy", "voi", text)

    def _show_channel(self, value):
        self._set("oseasy", "channel", value.get("text") or "-")
        self._set("teacher", "channel", value.get("text") or "-")

    def _show_disk(self, value):
        self._set("oseasy", "disk", "剩余 %s / 共 %s" % (value.get("free"),
                                                         value.get("total")))

    def _show_device(self, value):
        self._set("device", "host", value.get("host") or "-")
        self._set("device", "user", value.get("user") or "-")
        self._set("device", "system", value.get("system") or "-")
        self._set("device", "arch", value.get("arch") or "-")
        self._set("device", "cpu", "%s（%s 核）" % (value.get("cpu") or "-",
                                                    value.get("cores") or "?"))
        self._set("device", "mem", value.get("mem") or "-")
        self._set("device", "ip", value.get("ip") or "-")
        self._set("device", "mac", value.get("mac") or "-")
        self._set("device", "priv", value.get("priv") or "-")

    def _show_broadcast(self, value):
        self._set("runtime", "broadcast", value.get("text") or "-")

    def _show_services(self, value):
        items = value.get("items") or []
        text = "；".join("%s %s" % (one.get("name"), one.get("state"))
                         for one in items)
        self._set("runtime", "service",
                  text or value.get("text") or "（未取得）")

    def _show_processes(self, value):
        running = value.get("running") or []
        missing = value.get("missing") or []
        self._set("runtime", "running", "，".join(running) if running else "无")
        self._set("runtime", "stopped",
                  "，".join(missing) if missing else "全部在跑")
        self._set("runtime", "note", value.get("text") or "")

    def _show_teachers(self, value):
        self._set("teacher", "count", "%d 台" % (value.get("count") or 0))
        self._set("teacher", "ips", "，".join(value.get("ips") or []) or "-")
        channels = value.get("channels") or []
        masks = value.get("masks") or []
        # 7777 报文里的 channel 是掩码（1<<N）：这里显示频道号，原值放进括号
        text = "，".join(str(one) for one in channels) if channels else "-"
        if channels and masks:
            text += "（掩码 %s）" % "，".join(str(one) for one in masks)
        self._set("teacher", "channels", text)
        self._set("teacher", "scan",
                  "%s（%s）" % (value.get("text") or "-",
                                time.strftime("%H:%M:%S")))

    def _show_toolkit(self, value):
        self._set("toolkit", "version", value.get("version") or "-")
        self._set("toolkit", "python", value.get("python") or "-")
        self._set("toolkit", "bits", "%s 位" % (value.get("bits") or "?"))
        try:
            self._set("toolkit", "tabs", str(len(self.app.nb.tabs())))
        except Exception:            # noqa: BLE001 - 窗口正在销毁
            self._set("toolkit", "tabs", "-")
        self._set("toolkit", "startup", self._startup_text())

    def _startup_text(self):
        try:
            from oseasy_toolkit.app.startup import get as _startup
            return "%.1f ms（到窗口可操作）" % _startup().elapsed_ms()
        except Exception:            # noqa: BLE001
            return "-"

    # ---- 动作 ----
    def open_dir(self):
        path = self._install_dir()
        if not path:
            self.panel.log("还不知道安装目录：先点「刷新」", "warn")
            return
        if not os.path.isdir(path):
            self.panel.log("目录不存在：%s" % path, "err")
            return
        try:
            if hasattr(os, "startfile"):
                os.startfile(path)               # noqa: S606 - 用户主动点开
            else:
                netuse.open_in_explorer(path)
            self.panel.log("已打开 %s" % path, "done")
        except Exception as exc:         # noqa: BLE001
            self.panel.log("打开失败：%s" % exc, "err")

    def copy_report(self):
        """把这一屏的事实整段复制出去（贴给别人看时不用手抄）。"""
        lines = []
        for key, fields in CARD_FIELDS.items():
            for field, label in fields:
                widget = self._labels.get((key, field))
                if widget is not None:
                    lines.append("%s / %s: %s" % (CARD_TITLES[key], label,
                                                  widget.cget("text")))
        text = "\n".join(lines)
        if not text.strip():
            self.panel.log("还没有内容可复制：先点「刷新」", "warn")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.update_idletasks()
        except Exception as exc:         # noqa: BLE001
            self.panel.log("复制失败：%s" % exc, "err")
            return
        self.panel.log("已复制 %d 行状态" % (text.count(chr(10)) + 1), "done")

    # ---- 退出 ----
    def shutdown(self):
        """首页没有服务/线程：只把正在跑的采集标记为放弃（后台线程自己会结束）。"""
        self._loading = False


__all__ = ["HomeTab", "CARD_FIELDS", "CARD_TITLES"]
