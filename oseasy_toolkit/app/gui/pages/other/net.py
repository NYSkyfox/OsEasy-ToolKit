# -*- coding: utf-8 -*-
"""「其他」页：广播画面直连 + 本机 IP 配置。

页面分两块：上面「广播画面直连」占满主区域（可自动监听并拉起播放器），
下面「本机 IP」压成紧凑几行（座位号→IP→掩码/网关/DNS，改 IP 用）。右侧日志纵贯两行。

广播那块自己做「加组播 → 重组 H.264 分片」，之后有两种交法（见 SCHEME_*）：
「直连」把整帧裸 H.264 直接喂给解码器（默认，路径接近官方 ScreenRender.exe）；
「TS」再封成 MPEG-TS 走本地 HTTP（兼容外部播放器）。播放交给 ffmpeg
（优先学生端自带的那份）。键盘鼠标被锁、桌面被切发生在 MultiClient 侧，与本页无关。
"""
from __future__ import annotations

import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.picker import TeacherIpPicker
from oseasy_toolkit.app.gui.common.interval import IntervalField
from oseasy_toolkit.app.gui.common.widgets import LogPanel, save_text_dialog
from oseasy_toolkit.app.gui import cast_window as CASTWIN
from oseasy_toolkit.domain import netplan as NETPLAN
from oseasy_toolkit.features.screencast import live as LIVECAST
from oseasy_toolkit.features.screencast import player as PLAYER
from oseasy_toolkit.features.screencast import view as CASTVIEW
from oseasy_toolkit.features.screencast import watchdog as WATCHDOG
from oseasy_toolkit.features.patch import ffmpeg_sdl as FFPATCH
from oseasy_toolkit.app.gui.common import notice as NOTICE
from oseasy_toolkit.platform.win import netcfg as NETCFG

# 画面停多久算「广播结束」（秒）——兜底值，实际取「间隔设置」里的 cast.stall_s

from oseasy_toolkit.app.gui.pages.other.common import *  # noqa: F401,F403
from oseasy_toolkit.app.gui.pages.other.common import _brief, _cast_timing, _exe_hint  # noqa: F401


class NetMixin(object):
    """本机 IP 配置：网卡/座位号/静态与 DHCP，命令预览与应用。"""

    def _build_net(self, parent, row=1):
        net = ttk.LabelFrame(parent, text="本机 IP", padding=6)
        net.grid(row=row, column=0, sticky="nsew",
                 pady=(6, 0) if row else 0, padx=(0, 6))

        r0 = ttk.Frame(net)
        r0.grid(row=0, column=0, sticky="we")
        ttk.Label(r0, text="网卡").pack(side="left")
        self.v_adapter = tk.StringVar(value="")
        self.cb_adapter = ttk.Combobox(r0, textvariable=self.v_adapter,
                                      state="readonly", width=26, values=[])
        self.cb_adapter.pack(side="left", padx=6)
        self.cb_adapter.bind("<<ComboboxSelected>>", lambda _e: self._load_config())
        ttk.Button(r0, text="刷新", command=self._refresh_adapters).pack(side="left")
        self.lbl_current = ttk.Label(r0, text="（未读取）", foreground="#333333")
        self.lbl_current.pack(side="left", padx=(12, 0))

        r1 = ttk.Frame(net)
        r1.grid(row=1, column=0, sticky="we", pady=(6, 0))
        ttk.Label(r1, text="座位号").pack(side="left")
        self.v_seat = tk.StringVar(value="")
        ttk.Entry(r1, textvariable=self.v_seat, width=5).pack(side="left", padx=4)
        ttk.Label(r1, text="网段").pack(side="left")
        self.v_base = tk.StringVar(value="192.168.1")
        ttk.Entry(r1, textvariable=self.v_base, width=13).pack(side="left", padx=4)
        ttk.Button(r1, text="算 IP", command=self._apply_seat).pack(side="left")
        ttk.Label(r1, text="   IP").pack(side="left")
        self.v_ip = tk.StringVar(value="")
        ttk.Entry(r1, textvariable=self.v_ip, width=15).pack(side="left", padx=4)
        ttk.Label(r1, text="掩码").pack(side="left")
        self.v_mask = tk.StringVar(value="255.255.255.0")
        ttk.Entry(r1, textvariable=self.v_mask, width=15).pack(side="left", padx=4)

        r2 = ttk.Frame(net)
        r2.grid(row=2, column=0, sticky="we", pady=(6, 0))
        ttk.Label(r2, text="网关").pack(side="left")
        self.v_gateway = tk.StringVar(value="")
        ttk.Entry(r2, textvariable=self.v_gateway, width=15).pack(side="left", padx=4)
        ttk.Label(r2, text="DNS").pack(side="left")
        self.v_dns = tk.StringVar(value="")
        ttk.Entry(r2, textvariable=self.v_dns, width=21).pack(side="left", padx=4)
        ttk.Button(r2, text="按 IP 推荐其余", command=self._suggest).pack(side="left", padx=(8, 0))

        r3 = ttk.Frame(net)
        r3.grid(row=3, column=0, sticky="we", pady=(6, 0))
        ttk.Button(r3, text="预览命令", command=self._preview).pack(side="left")
        self.btn_apply = ttk.Button(r3, text="应用（手动）", command=self._apply_static)
        self.btn_apply.pack(side="left", padx=4)
        self.btn_dhcp = ttk.Button(r3, text="恢复自动获取", command=self._apply_dhcp)
        self.btn_dhcp.pack(side="left")

        self.lbl_plan = ttk.Label(net, text="（填好 IP 后点「按 IP 推荐其余」）",
                                  justify="left", foreground="#666666",
                                  wraplength=900)
        self.lbl_plan.grid(row=4, column=0, sticky="w", pady=(4, 0))
        return net
    def _refresh_adapters(self):
        self._log("读取网卡列表…", "info")
        self.app.bg.submit(NETCFG.list_adapters, on_done=self._adapters_done,
                           on_error=self._failed)
    def _adapters_done(self, rows):
        self._adapters = [r for r in rows if "Loopback" not in r["name"]]
        names = [r["name"] for r in self._adapters]
        self.cb_adapter.configure(values=names)
        if names and not self.v_adapter.get():
            self.v_adapter.set(names[0])
        for row in self._adapters:
            self._log("网卡 %-20s %s" % (row["name"],
                                         "已连接" if row["connected"] else "未连接"), "info")
        if not names:
            self._log("没有找到可用网卡", "warn")
        self._load_config()
    def _load_config(self):
        name = self.v_adapter.get().strip()
        if not name:
            return
        self.lbl_current.config(text="（读取中…）")
        self.app.bg.submit(lambda: NETCFG.show_config(name), on_done=self._config_done,
                           on_error=self._failed)
    def _config_done(self, conf):
        mode = {True: "DHCP", False: "手动", None: "未知"}[conf.get("dhcp")]
        # 一行摘要，详情进日志（原来五行会把这个分组撑得很高）
        brief = "%s · %s · 掩码 %s · 网关 %s" % (
            mode, conf.get("ip") or "无", conf.get("mask") or "无",
            conf.get("gateway") or "无")
        self.lbl_current.config(text=brief)
        self._log("当前配置：%s  DNS %s"
                  % (brief, ", ".join(conf.get("dns") or []) or "无"), "info")
    def _apply_seat(self):
        try:
            ip = NETPLAN.ip_for_seat(self.v_seat.get(), self.v_base.get())
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        self.v_ip.set(ip)
        self._log("座位号 %s -> IP %s" % (self.v_seat.get(), ip), "info")
        self._suggest()
    def _suggest(self):
        try:
            plan = NETPLAN.plan(self.v_ip.get(), mask=self.v_mask.get() or None,
                                gateway=self.v_gateway.get() or None,
                                dns=self.v_dns.get() or None)
        except ValueError as exc:
            self.lbl_plan.config(text=str(exc), foreground="#b00020")
            return
        self.v_mask.set(plan["mask"])
        self.v_gateway.set(plan["gateway"])
        self.v_dns.set(", ".join(plan["dns"]))
        self.lbl_plan.config(text=_brief(NETPLAN.describe(plan)),
                             foreground="#b00020" if plan["problems"] else "#1e7b34")
        for note in plan["notes"]:
            self._log("说明：%s" % note, "info")
        for warn in plan["warnings"]:
            self._log("注意：%s" % warn, "warn")
        for prob in plan["problems"]:
            self._log("错误：%s" % prob, "err")
    def _current_commands(self, dhcp=False):
        name = self.v_adapter.get().strip()
        if not name:
            raise ValueError("请先选择网卡")
        if dhcp:
            return NETCFG.dhcp_commands(name)
        return NETCFG.static_commands(name, self.v_ip.get().strip(),
                                      self.v_mask.get().strip(),
                                      gateway=self.v_gateway.get().strip() or None,
                                      dns=self.v_dns.get().strip() or None)
    def _preview(self):
        try:
            cmds = self._current_commands()
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        self._log("将要执行的命令：", "info")
        for line in NETCFG.format_commands(cmds):
            self._log("  " + line, "info")
    def _apply_static(self):
        try:
            plan = NETPLAN.plan(self.v_ip.get(), mask=self.v_mask.get(),
                                gateway=self.v_gateway.get() or None,
                                dns=self.v_dns.get() or None)
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        if plan["problems"]:
            for prob in plan["problems"]:
                self._log("错误：%s" % prob, "err")
            return
        for warn in plan["warnings"]:
            self._log("注意：%s" % warn, "warn")
        if not self.app.confirm("将把「%s」设为手动 IP：\n\n%s\n\n"
                               "应用后网络会短暂中断，确定继续？"
                               % (self.v_adapter.get(), NETPLAN.describe(plan))):
            return
        # 远端：把表单里的真实值翻成 netcfg 参数（写死示例 IP 会让远端改错地址）
        argv = ["netcfg", "--adapter", self.v_adapter.get().strip(),
                "--set", self.v_ip.get().strip(),
                "--mask", self.v_mask.get().strip()]
        if self.v_gateway.get().strip():
            argv += ["--gateway", self.v_gateway.get().strip()]
        if self.v_dns.get().strip():
            argv += ["--dns", self.v_dns.get().strip()]
        argv.append("--yes")
        if self.app.remote_ask("改静态 IP（%s）" % self.v_adapter.get(),
                               " ".join(argv), self._log):
            return
        self._run_commands(self._current_commands())
    def _apply_dhcp(self):
        if not self.app.confirm("将把「%s」恢复为自动获取 IP (DHCP)？\n\n"
                               "机房机器如果要求固定 IP，恢复自动后可能上不了网。确定继续？"
                               % self.v_adapter.get()):
            return
        argv = ["netcfg", "--adapter", self.v_adapter.get().strip(), "--dhcp", "--yes"]
        if self.app.remote_ask("恢复 DHCP（%s）" % self.v_adapter.get(),
                               " ".join(argv), self._log):
            return
        self._run_commands(self._current_commands(dhcp=True))
    def _run_commands(self, cmds):
        self._set_busy(True)
        self._log("开始执行 %d 条命令…" % len(cmds), "info")
        self.app.bg.submit(lambda: NETCFG.apply_commands(cmds),
                           on_done=self._applied, on_error=self._failed)
    def _applied(self, results):
        self._set_busy(False)
        for item in results:
            ok = item.get("code") == 0
            self._log("%s %s" % ("成功" if ok else "失败", item.get("cmd")),
                      "done" if ok else "err")
            out = (item.get("out") or "").strip()
            if out and not ok:
                self._log("  " + out.splitlines()[0][:200], "err")
        if all(item.get("code") == 0 for item in results):
            self._log("配置已应用，正在重新读取当前配置…", "done")
            self._load_config()
        else:
            self._log("有命令失败：请确认以管理员身份运行，且网卡名正确", "err")
    def _failed(self, exc):
        self._set_busy(False)
        self._log("失败：%s" % exc, "err")
    def _set_busy(self, busy):
        state = "disabled" if busy else "normal"
        for btn in (self.btn_apply, self.btn_dhcp):
            try:
                btn.configure(state=state)
            except tk.TclError:
                pass
