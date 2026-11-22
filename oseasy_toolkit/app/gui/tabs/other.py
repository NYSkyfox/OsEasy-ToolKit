# -*- coding: utf-8 -*-
"""「其他」页：本机 IP 配置（手动/自动）以及其他零散工具。

为什么做这个：机房机器都是手动 IP（1 号机 192.168.1.1、2 号机 .2 …），
但 Windows 改成手动手动时要一次填 IP / 子网掩码 / 默认网关 / DNS 四项，
不知道填什么就会卡住。本页按机房惯例把后三项算好，只让人填一个 IP（或座位号）。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.widgets import LogPanel, labeled_entry
from oseasy_toolkit.domain import netplan as NETPLAN
from oseasy_toolkit.platform.win import netcfg as NETCFG


class OtherTab(ttk.Frame):
    """其他工具集合：目前只有「修改本机 IP」。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self._adapters = []
        self._loading = False

        # ---------------- 左：网卡与当前配置
        left = ttk.LabelFrame(self, text="网卡", padding=6)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))

        row = ttk.Frame(left)
        row.grid(row=0, column=0, columnspan=2, sticky="we")
        ttk.Label(row, text="网卡").pack(side="left")
        self.v_adapter = tk.StringVar(value="")
        self.cb_adapter = ttk.Combobox(row, textvariable=self.v_adapter,
                                      state="readonly", width=24,
                                      values=[])
        self.cb_adapter.pack(side="left", padx=6)
        self.cb_adapter.bind("<<ComboboxSelected>>", lambda _e: self._load_config())
        ttk.Button(row, text="刷新", command=self._refresh_adapters).pack(side="left")

        ttk.Label(left, text="当前配置", foreground="#666666").grid(
            row=1, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.lbl_current = ttk.Label(left, text="（未读取）", justify="left",
                                     foreground="#333333")
        self.lbl_current.grid(row=2, column=0, columnspan=2, sticky="w")

        ttk.Separator(left, orient="horizontal").grid(
            row=3, column=0, columnspan=2, sticky="we", pady=8)

        ttk.Label(left, text="按座位号算 IP", foreground="#666666").grid(
            row=4, column=0, columnspan=2, sticky="w")
        seat_row = ttk.Frame(left)
        seat_row.grid(row=5, column=0, columnspan=2, sticky="we")
        ttk.Label(seat_row, text="座位号").pack(side="left")
        self.v_seat = tk.StringVar(value="")
        ttk.Entry(seat_row, textvariable=self.v_seat, width=6).pack(side="left", padx=4)
        ttk.Label(seat_row, text="网段").pack(side="left")
        self.v_base = tk.StringVar(value="192.168.1")
        ttk.Entry(seat_row, textvariable=self.v_base, width=14).pack(side="left", padx=4)
        ttk.Button(seat_row, text="算 IP", command=self._apply_seat).pack(side="left")

        # ---------------- 中：改成手动 IP
        mid = ttk.LabelFrame(self, text="改成手动 IP", padding=6)
        mid.grid(row=0, column=1, sticky="nsew")

        self.v_ip = tk.StringVar(value="")
        labeled_entry(mid, "IP 地址", self.v_ip, width=26, row=0)
        self.v_mask = tk.StringVar(value="255.255.255.0")
        labeled_entry(mid, "子网掩码", self.v_mask, width=26, row=1)
        self.v_gateway = tk.StringVar(value="")
        labeled_entry(mid, "默认网关", self.v_gateway, width=26, row=2)
        self.v_dns = tk.StringVar(value="")
        labeled_entry(mid, "DNS", self.v_dns, width=26, row=3)

        btns = ttk.Frame(mid)
        btns.grid(row=4, column=0, columnspan=3, sticky="we", pady=(8, 2))
        ttk.Button(btns, text="按 IP 推荐其余", command=self._suggest).pack(side="left")
        ttk.Button(btns, text="预览命令", command=self._preview).pack(side="left", padx=4)
        self.btn_apply = ttk.Button(btns, text="应用（手动）", command=self._apply_static)
        self.btn_apply.pack(side="left")
        self.btn_dhcp = ttk.Button(btns, text="恢复自动获取", command=self._apply_dhcp)
        self.btn_dhcp.pack(side="left", padx=4)

        self.lbl_plan = ttk.Label(mid, text="（填好 IP 后点「按 IP 推荐其余」）",
                                  justify="left", foreground="#666666")
        self.lbl_plan.grid(row=5, column=0, columnspan=3, sticky="w", pady=(6, 0))

        ttk.Label(mid,
                  text="说明：改 IP 需要以管理员身份运行工具箱，应用时网络会短暂中断。\n"
                       "掩码 255.255.255.0 表示 192.168.1.x 同网段（最多 254 台）；\n"
                       "网关一般填机房出口（常见 .254 或 .1）；DNS 通常就是网关。\n"
                       "不确定时先看同屋一台能上网的机器（本页「当前配置」抄下来）。",
                  justify="left", foreground="#666666").grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(8, 0))

        # ---------------- 右：日志
        right = ttk.LabelFrame(self, text="日志", padding=4)
        right.grid(row=0, column=2, sticky="nsew")
        self.log = LogPanel(right, height=22)
        self.log.pack(fill="both", expand=True)
        ttk.Button(right, text="清空", command=self.log.clear).pack(anchor="e")

        self.columnconfigure(2, weight=1)
        self.rowconfigure(0, weight=1)
        self._check_env()

    # ------------------------------------------------------------ 环境
    def _check_env(self):
        if not NETCFG.IS_WINDOWS:
            self.log.log("当前不是 Windows：本页只能预览命令，不能真正设置 IP", "warn")
            return
        if not NETCFG.is_admin():
            self.log.log("当前不是管理员：可以预览，但「应用」会被系统拒绝"
                         "（请右键以管理员身份运行）", "warn")
        else:
            self.log.log("已以管理员身份运行，可以直接应用", "info")

    # ------------------------------------------------------------ 网卡
    def _refresh_adapters(self):
        self.log.log("读取网卡列表…", "info")
        self.app.bg.submit(NETCFG.list_adapters,
                           on_done=self._adapters_done,
                           on_error=self._failed)

    def _adapters_done(self, rows):
        self._adapters = [r for r in rows if "Loopback" not in r["name"]]
        names = [r["name"] for r in self._adapters]
        self.cb_adapter.configure(values=names)
        if names and not self.v_adapter.get():
            self.v_adapter.set(names[0])
        for row in self._adapters:
            self.log.log("网卡 %-20s %s" % (row["name"],
                                           "已连接" if row["connected"] else "未连接"),
                         "info")
        if not names:
            self.log.log("没有找到可用网卡", "warn")
        self._load_config()

    def _load_config(self):
        name = self.v_adapter.get().strip()
        if not name:
            return
        self.lbl_current.config(text="（读取中…）")
        self.app.bg.submit(lambda: NETCFG.show_config(name),
                           on_done=self._config_done, on_error=self._failed)

    def _config_done(self, conf):
        mode = {True: "自动获取 (DHCP)", False: "手动", None: "未知"}[conf.get("dhcp")]
        lines = [
            "模式    : %s" % mode,
            "IP      : %s" % (conf.get("ip") or "（无）"),
            "掩码    : %s" % (conf.get("mask") or "（无）"),
            "网关    : %s" % (conf.get("gateway") or "（无）"),
            "DNS     : %s" % (", ".join(conf.get("dns") or []) or "（无）"),
        ]
        self.lbl_current.config(text="\n".join(lines))
        self.log.log("已读取 %s 的当前配置" % conf.get("adapter", ""), "info")

    # ------------------------------------------------------------ 推荐
    def _apply_seat(self):
        try:
            ip = NETPLAN.ip_for_seat(self.v_seat.get(), self.v_base.get())
        except ValueError as exc:
            self.log.log(str(exc), "err")
            return
        self.v_ip.set(ip)
        self.log.log("座位号 %s -> IP %s" % (self.v_seat.get(), ip), "info")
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
        self.lbl_plan.config(text=NETPLAN.describe(plan),
                             foreground="#b00020" if plan["problems"] else "#1e7b34")
        for note in plan["notes"]:
            self.log.log("说明：%s" % note, "info")
        for warn in plan["warnings"]:
            self.log.log("注意：%s" % warn, "warn")
        for prob in plan["problems"]:
            self.log.log("错误：%s" % prob, "err")

    # ------------------------------------------------------------ 预览 / 应用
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
            self.log.log(str(exc), "err")
            return
        self.log.log("将要执行的命令：", "info")
        for line in NETCFG.format_commands(cmds):
            self.log.log("  " + line, "info")

    def _apply_static(self):
        try:
            plan = NETPLAN.plan(self.v_ip.get(), mask=self.v_mask.get(),
                                gateway=self.v_gateway.get() or None,
                                dns=self.v_dns.get() or None)
        except ValueError as exc:
            self.log.log(str(exc), "err")
            return
        if plan["problems"]:
            for prob in plan["problems"]:
                self.log.log("错误：%s" % prob, "err")
            return
        for warn in plan["warnings"]:
            self.log.log("注意：%s" % warn, "warn")
        if not self.app.confirm("将把「%s」设为手动 IP：\n\n%s\n\n"
                               "应用后网络会短暂中断，确定继续？"
                               % (self.v_adapter.get(), NETPLAN.describe(plan))):
            return
        self._run_commands(self._current_commands())

    def _apply_dhcp(self):
        if not self.app.confirm("将把「%s」恢复为自动获取 IP (DHCP)？\n\n"
                               "机房机器如果要求固定 IP，恢复自动后可能上不了网。确定继续？"
                               % self.v_adapter.get()):
            return
        self._run_commands(self._current_commands(dhcp=True))

    def _run_commands(self, cmds):
        self._set_busy(True)
        self.log.log("开始执行 %d 条命令…" % len(cmds), "info")
        self.app.bg.submit(lambda: NETCFG.apply_commands(cmds),
                           on_done=self._applied, on_error=self._failed)

    def _applied(self, results):
        self._set_busy(False)
        for item in results:
            ok = item.get("code") == 0
            self.log.log("%s %s" % ("成功" if ok else "失败", item.get("cmd")),
                         "done" if ok else "err")
            out = (item.get("out") or "").strip()
            if out and not ok:
                self.log.log("  " + out.splitlines()[0][:200], "err")
        if all(item.get("code") == 0 for item in results):
            self.log.log("配置已应用，正在重新读取当前配置…", "done")
            self._load_config()
        else:
            self.log.log("有命令失败：请确认以管理员身份运行，且网卡名正确", "err")

    def _failed(self, exc):
        self._set_busy(False)
        self.log.log("失败：%s" % exc, "err")

    def _set_busy(self, busy):
        state = "disabled" if busy else "normal"
        for btn in (self.btn_apply, self.btn_dhcp):
            try:
                btn.configure(state=state)
            except tk.TclError:
                pass

    # ------------------------------------------------------------ 生命周期
    def shutdown(self):
        """退出钩子：本页不持有长驻线程/服务，只需恢复按钮状态。"""
        self._set_busy(False)
