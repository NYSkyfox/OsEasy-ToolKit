# -*- coding: utf-8 -*-
"""② 要做什么 + ③ 选目标。

这一块是整个页面「能不能用」的关键，所以按三条原则做：

1. **先把效果说清楚**：五种场景各一行，选中后下方立刻给出「需要什么 / 影响谁 / 怎么收尾」，
   不让用户靠猜；
2. **只显示相关的输入**：不需要的字段直接 grid_remove，出现「填了也没用」的框才是真的难用；
3. **能自动取的不让手抄**：网卡 MAC、网关、网关 MAC、教师机 IP 都自动填，取不到才让人填。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.domain import arp_plan as PLAN
from oseasy_toolkit.features.discovery import arp as ARP
from oseasy_toolkit.features.discovery import teacher_finder as TF


class ScenarioSection(ttk.LabelFrame):
    """场景单选：选完立刻知道「会怎样」。"""

    def __init__(self, parent, app, on_change):
        ttk.LabelFrame.__init__(self, parent, text="② 要做什么", padding=6)
        self.app = app
        self._on_change = on_change
        self.v_scene = tk.StringVar(value="gateway")
        self.columnconfigure(1, weight=1)
        self._radios = []
        for index, item in enumerate(PLAN.scenarios()):
            radio = ttk.Radiobutton(self, text=item.label, value=item.key,
                                    variable=self.v_scene, command=self._changed)
            radio.grid(row=index, column=0, sticky="w")
            ttk.Label(self, text=item.one_line, foreground="#666666",
                      wraplength=340).grid(row=index, column=1, sticky="w", padx=(8, 0))
            self._radios.append(radio)
        self.lbl_desc = ttk.Label(self, text="", justify="left", wraplength=640,
                                  foreground="#1f4e79")
        self.lbl_desc.grid(row=len(self._radios), column=0, columnspan=2,
                           sticky="w", pady=(6, 0))
        self._sync_desc()

    def key(self):
        return self.v_scene.get()

    def _changed(self):
        self._sync_desc()
        self._on_change()

    def _sync_desc(self):
        need, impact, tail = PLAN.describe(self.key())
        self.lbl_desc.config(text="\n".join(one for one in (need, impact, tail) if one))


class TargetSection(ttk.LabelFrame):
    """目标区块：网卡 → 受害机（可多选）→ 场景所需的地址。"""

    def __init__(self, parent, app, log, on_change):
        ttk.LabelFrame.__init__(self, parent, text="③ 选目标", padding=6)
        self.app = app
        self.log = log
        self._on_change = on_change
        self.rows = []
        self._vars = {}        # ip -> BooleanVar（复选框勾选状态）
        self._row_widgets = []
        self._ifaces = []      # 网卡缓存：Windows 上枚举要跑 netsh/getmac 子进程，不能每次按键都来一遍
        self.columnconfigure(1, weight=1)
        self.v_iface = tk.StringVar()
        self.v_teacher = tk.StringVar()
        self.v_gateway = tk.StringVar()
        self.v_custom = tk.StringVar()
        self.v_tmac = tk.StringVar()
        self.v_gmac = tk.StringVar()
        self.v_cmac = tk.StringVar()

        ttk.Label(self, text="网卡").grid(row=0, column=0, sticky="e", padx=(0, 6))
        self.cb_iface = ttk.Combobox(self, textvariable=self.v_iface, state="readonly",
                                     width=18)
        self.cb_iface.grid(row=0, column=1, sticky="w")
        self.cb_iface.bind("<<ComboboxSelected>>", lambda _event: self._iface_changed())
        self.lbl_iface = ttk.Label(self, text="", foreground="#666666")
        self.lbl_iface.grid(row=0, column=2, columnspan=3, sticky="w", padx=(8, 0))

        ttk.Label(self, text="受害机").grid(row=1, column=0, sticky="e", padx=(0, 6),
                                          pady=(6, 0))
        bar = ttk.Frame(self)
        bar.grid(row=1, column=1, columnspan=4, sticky="w", pady=(6, 0))
        ttk.Button(bar, text="扫描网段", command=self.scan).pack(side="left")
        ttk.Button(bar, text="刷新邻居表", command=self.refresh_neighbors).pack(
            side="left", padx=(8, 0))
        ttk.Button(bar, text="全选", command=self.select_all).pack(side="left", padx=(8, 0))
        ttk.Button(bar, text="全不选", command=self.select_none).pack(side="left", padx=(8, 0))
        self.lbl_count = ttk.Label(bar, text="", foreground="#888888")
        self.lbl_count.pack(side="left", padx=(10, 0))

        holder = ttk.Frame(self)
        holder.grid(row=2, column=0, columnspan=5, sticky="nsew", pady=(4, 0))
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)      # 列表行吃掉左栏的剩余高度
        # 目标用复选框逐台勾选/取消；列表本身为空时不自动加载（打开页面不扫网）
        try:
            _list_bg = ttk.Style(self).lookup("TFrame", "background") or "#ffffff"
        except tk.TclError:
            _list_bg = "#ffffff"
        self._canvas = tk.Canvas(holder, height=6, highlightthickness=0,
                                 borderwidth=0, background=_list_bg)
        self._canvas.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self._canvas.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self._canvas.configure(yscrollcommand=scroll.set)
        self._rows_frame = ttk.Frame(self._canvas)
        self._canvas.create_window((0, 0), window=self._rows_frame, anchor="nw")
        self._rows_frame.bind(
            "<Configure>",
            lambda _e: self._canvas.configure(scrollregion=self._canvas.bbox("all")))
        self._canvas.bind(
            "<Configure>",
            lambda e: self._canvas.itemconfigure(
                self._canvas.find_all()[0], width=e.width))
        self._canvas.bind("<MouseWheel>",
                          lambda e: self._canvas.yview_scroll(
                              int(-1 if e.delta > 0 else 1), "units"))
        self._rows_frame.bind("<MouseWheel>",
                              lambda e: self._canvas.yview_scroll(
                                  int(-1 if e.delta > 0 else 1), "units"))

        self.row_teacher = self._ip_row(3, "教师机 IP", self.v_teacher, self.v_tmac,
                                        "从 7777 发现", self.find_teacher)
        self.row_gateway = self._ip_row(4, "网关", self.v_gateway, self.v_gmac,
                                        "从网卡取", self.fill_gateway)
        self.row_custom = self._ip_row(5, "要冒充的 IP", self.v_custom, self.v_cmac,
                                       "查 MAC", self.fill_custom)

    def _ip_row(self, row, label, ip_var, mac_var, button_text, command):
        """一行「标签 + 输入框 + 动作按钮 + MAC 状态」，三处地址共用（避免三份代码）。"""
        lbl = ttk.Label(self, text=label)
        lbl.grid(row=row, column=0, sticky="e", padx=(0, 6), pady=(4, 0))
        frame = ttk.Frame(self)
        frame.grid(row=row, column=1, columnspan=4, sticky="w", pady=(4, 0))
        ttk.Entry(frame, textvariable=ip_var, width=18).pack(side="left")
        ttk.Button(frame, text=button_text, command=command).pack(side="left", padx=(8, 0))
        lbl_mac = ttk.Label(frame, text="", foreground="#888888")
        lbl_mac.pack(side="left", padx=(10, 0))
        ip_var.trace_add("write", lambda *_args: self._on_change())
        mac_var.trace_add("write", lambda *_args: self._on_change())
        return {"label": lbl, "frame": frame, "lbl_mac": lbl_mac,
                "mac_var": mac_var, "ip_var": ip_var}

    # ---- 网卡 ----------------------------------------------------------
    def reload_ifaces(self):
        """在后台重建网卡下拉；不自动加载受害机列表（需要手动点「刷新邻居表」/「扫描网段」）。"""
        def work():
            rows = ARP.ifaces()
            default = ARP.default_iface()
            return rows, default

        def done(payload):
            rows, default = payload
            self._ifaces = rows or []
            names = [row["name"] for row in self._ifaces]
            current = self.v_iface.get()
            try:
                self.cb_iface.config(values=names,
                                     state="readonly" if names else "disabled")
                if current in names:
                    self.v_iface.set(current)
                elif names:
                    self.v_iface.set(default or names[0])
            except tk.TclError:
                return
            self._iface_changed()

        def failed(exc):
            self.log("枚举网卡失败：%s" % exc, "err")
            try:
                self.cb_iface.config(values=[], state="disabled")
            except tk.TclError:
                pass

        self.app.bg.submit(work, on_done=done, on_error=failed)

    def iface(self):
        """当前网卡（读缓存）：枚举在 Windows 上很贵，只允许 reload_ifaces() 触发。"""
        name = self.v_iface.get()
        for row in self._ifaces:
            if row["name"] == name:
                return row
        return None

    def _iface_changed(self):
        row = self.iface() or {}
        if row:
            self.lbl_iface.config(text="MAC %s · IP %s/%s · 网关 %s" % (
                row.get("mac", ""), row.get("ip") or "未配置",
                row.get("prefix") or "-", row.get("gateway") or "无"))
        else:
            self.lbl_iface.config(text="没有可用网卡")
        self.autofill()
        self._on_change()

    def autofill(self):
        """把能自动取的都填上；已经手填过的不覆盖（用户的输入优先）。

        这里不直接读邻居表查 MAC（Windows 上是子进程）：缺少 MAC 的地址统一交给
        后台线程解析，打开页面/切网卡时不阻塞 UI。
        """
        row = self.iface() or {}
        if not self.v_gateway.get().strip() and row.get("gateway"):
            self.v_gateway.set(row["gateway"])
        self.autofill_macs(quiet=True)

    # ---- 受害机列表 ----------------------------------------------------
    def refresh_neighbors(self, announce=True):
        """后台读邻居表填列表（只有通过信的机器）。

        打开页面时不自动调用；由用户点「刷新邻居表」触发。读系统 ARP 表在
        Windows 上要起子进程，放主线程会卡住界面。
        """
        row = self.iface() or {}
        name = row.get("name", "")
        gateway_ip = row.get("gateway", "")
        try:
            self.lbl_count.config(text="读取邻居表…")
        except tk.TclError:
            pass

        def work():
            return ARP.neighbors()

        def done(rows):
            mine = [one for one in rows if one.get("iface") == name]
            if mine:
                rows = mine
            # 网关不进受害机列表：它是「被冒充的对象」，不是「要断网的人」。
            rows = [one for one in rows if one["ip"] != gateway_ip]
            self._merge([{"ip": one["ip"], "mac": one["mac"]} for one in rows])
            if announce:
                self.log("邻居表 %d 条（要更多就点「扫描网段」）" % len(rows), "info")

        def failed(exc):
            self.log("读邻居表失败：%s" % exc, "err")
            self._sync_count()

        self.app.bg.submit(work, on_done=done, on_error=failed)

    def scan(self):
        row = self.iface()
        if row is None:
            self.log("没有可用网卡，先检查环境", "err")
            return
        cidr = ARP.subnet_of(row["name"])
        if not cidr:
            self.log("网卡 %s 没有 IPv4 地址，无法确定网段" % row["name"], "err")
            return
        scope = ARP.scan_scope(cidr, row["ip"])
        if scope != cidr:
            self.log("网段 %s 太大（%d 个地址），收到 %s 扫 —— 同一广播域够用"
                     % (cidr, 2 ** (32 - int(cidr.split("/")[-1])), scope), "info")
        self.log("正在扫描 %s …（发 ARP 请求，1~2 秒）" % scope, "info")
        self.lbl_count.config(text="扫描中…")

        def progress(done, total):
            self.app.bg.post(lambda: self.lbl_count.config(
                text="扫描中 %d/%d" % (done, total)))

        self.app.bg.submit(
            lambda: ARP.scan_cidr(scope, row["name"], timeout=1.6, on_progress=progress),
            on_done=lambda rows: self._scan_done(rows, cidr),
            on_error=lambda exc: (self.log("扫描失败：%s" % exc, "err"),
                                  self._sync_count()))

    def _scan_done(self, rows, cidr):
        self.log("%s 扫到 %d 台在线主机" % (cidr, len(rows)),
                 "done" if rows else "warn")
        if not rows:
            self.log("一台都没扫到：可能是网段不对、交换机隔离，或对方开了防护", "warn")
        self._merge(rows)

    def _merge(self, rows):
        """并进列表：按 IP 去重，保留原有勾选；首次填充时默认全选。"""
        known = dict((row["ip"], row) for row in self.rows)
        for row in rows:
            if row.get("ip") and row.get("mac"):
                known[row["ip"]] = {"ip": row["ip"], "mac": row["mac"].upper()}
        first = not self.rows
        new_rows = sorted(known.values(), key=lambda item: tuple(
            int(part) for part in item["ip"].split(".") if part.isdigit()) or (0,))
        rows_old = dict((row["ip"], row) for row in self.rows)
        for row in new_rows:
            ip = row["ip"]
            var = self._vars.get(ip)
            if var is None:
                var = tk.BooleanVar(master=self, value=True if first else False)
                self._vars[ip] = var
        # 清掉已不存在的 IP 的变量
        for ip in list(self._vars):
            if ip not in known:
                self._vars.pop(ip, None)
        self.rows = new_rows
        self._rebuild_checks()
        self._sync_count()
        self._on_change()

    def _rebuild_checks(self):
        for widget in self._row_widgets:
            try:
                widget.destroy()
            except tk.TclError:
                pass
        self._row_widgets = []
        for row in self.rows:
            ip = row["ip"]
            var = self._vars[ip]
            chk = ttk.Checkbutton(self._rows_frame,
                                  text="%-16s %s" % (ip, row["mac"]),
                                  variable=var, command=self._sync_count)
            chk.pack(anchor="w", fill="x")
            self._row_widgets.append(chk)
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def clear(self):
        """清空目标列表与勾选状态。"""
        self.rows = []
        self._vars.clear()
        self._rebuild_checks()
        self._sync_count()

    def set_checked(self, ip, flag=True):
        """按 IP 勾选/取消（测试与外部调用用）。"""
        var = self._vars.get(ip)
        if var is not None:
            var.set(bool(flag))
            self._sync_count()

    def select_all(self):
        for var in self._vars.values():
            var.set(True)
        self._sync_count()
        self._on_change()

    def select_none(self):
        for var in self._vars.values():
            var.set(False)
        self._sync_count()
        self._on_change()

    def victims(self):
        picked = []
        for row in self.rows:
            var = self._vars.get(row["ip"])
            if var is not None and var.get():
                picked.append(dict(row))
        return picked

    def _sync_count(self):
        picked = len(self.victims())
        if not self.rows:
            self.lbl_count.config(
                text="列表为空：点「刷新邻居表」或「扫描网段」加载机器")
        else:
            self.lbl_count.config(text="共 %d 台，已选 %d 台" % (len(self.rows), picked))
        self._on_change()

    # ---- 场景相关行显隐 ------------------------------------------------
    def sync_rows(self):
        """只显示当前场景真正需要的输入 —— 多余的框会让人不知道该填哪个。"""
        need = PLAN.needs(self.v_scene_key())
        for key, row in (("teacher", self.row_teacher),
                         ("gateway", self.row_gateway),
                         ("custom", self.row_custom)):
            if key in need:
                row["label"].grid()
                row["frame"].grid()
            else:
                # 标签也要一起收起来：只剩一个孤立文字会让人以为「这里有东西没填」
                row["label"].grid_remove()
                row["frame"].grid_remove()
        self._sync_mac_labels()

    def v_scene_key(self):
        return getattr(self, "_scene_key", "")

    def set_scene_key(self, key):
        self._scene_key = key

    def _sync_mac_labels(self):
        for row in (self.row_teacher, self.row_gateway, self.row_custom):
            mac = row["mac_var"].get().strip()
            ip = row["ip_var"].get().strip()
            if not ip:
                row["lbl_mac"].config(text="", foreground="#888888")
            elif mac:
                row["lbl_mac"].config(text="MAC %s" % mac, foreground="#1e7b34")
            else:
                row["lbl_mac"].config(text="MAC 未知：正在自动解析（也可展开高级参数手填）",
                                       foreground="#b26a00")

    # ---- 动作 ----------------------------------------------------------
    def fill_gateway(self):
        row = self.iface() or {}
        if not row.get("gateway"):
            self.log("这块网卡没有默认网关（自动获取失败？）", "warn")
            return
        self.v_gateway.set(row["gateway"])
        self.v_gmac.set(ARP.mac_of(row["gateway"], row.get("name")))
        self._sync_mac_labels()
        self._on_change()
        self.autofill_macs(["gateway"])

    def autofill_macs(self, which=None, quiet=False):
        """主动解析缺失的 MAC（网关 / 教师机 / 自定 IP / 受害机）。

        为什么不要求用户先 ping：投毒任何方向都要对方 MAC，而邻居表只有「最近通过
        信」的条目。这里直接发一个 ARP 请求问出来；失败才退化成 ping 一次再查表。
        解析在后台线程做（一次最多 1.2 秒超时，串行几次会明显卡界面）。
        """
        row = self.iface() or {}
        dev = row.get("name")
        wanted = set(which or ("gateway", "teacher", "custom", "victims"))
        jobs = []
        if "gateway" in wanted and self.v_gateway.get().strip() \
                and not self.v_gmac.get().strip():
            jobs.append(("网关", self.v_gateway.get().strip(), self.v_gmac))
        if "teacher" in wanted and self.v_teacher.get().strip() \
                and not self.v_tmac.get().strip():
            jobs.append(("教师机", self.v_teacher.get().strip(), self.v_tmac))
        if "custom" in wanted and self.v_custom.get().strip() \
                and not self.v_cmac.get().strip():
            jobs.append(("自定 IP", self.v_custom.get().strip(), self.v_cmac))
        missing = [one for one in (self.rows or [])
                   if one.get("ip") and not one.get("mac")] if "victims" in wanted else []
        for one in missing:
            jobs.append(("受害机", one["ip"], None))
        if not jobs:
            return

        def work():
            out = []
            for label, ip, var in jobs:
                mac = ARP.resolve_mac(ip, dev)
                out.append((label, ip, mac, var))
            return out

        if not quiet:
            self.log("正在自动解析 %d 个 MAC（邻居表 → ARP 请求 → ping 兜底）…"
                     % len(jobs), "info")
        self.app.bg.submit(work, on_done=self._macs_resolved,
                           on_error=lambda exc: self.log("自动解析 MAC 失败：%s" % exc,
                                                         "warn"))

    def _macs_resolved(self, results):
        filled, failed = [], []
        victim_mac = {}
        for label, ip, mac, var in results or []:
            if not mac:
                failed.append("%s %s" % (label, ip))
                continue
            if var is not None:
                var.set(mac)
            else:
                victim_mac[ip] = mac
            filled.append("%s %s = %s" % (label, ip, mac))
        if victim_mac:
            # 走 _merge 而不是直接改 rows：列表控件要重画，且 _merge 会保留原勾选
            self._merge([{"ip": ip, "mac": mac}
                         for ip, mac in victim_mac.items()])
        if filled:
            self.log("已解析：" + "；".join(filled), "done")
        if failed:
            self.log("解析不到 MAC：%s（目标可能关机/不同网段，或被交换机 ARP 抑制；"
                     "确认真实 MAC 后可在高级参数手填）" % "、".join(failed), "warn")
        self._sync_mac_labels()
        self._on_change()

    def fill_custom(self):
        row = self.iface() or {}
        ip = self.v_custom.get().strip()
        if not ip:
            return
        self.v_cmac.set(ARP.mac_of(ip, row.get("name")))
        self._sync_mac_labels()
        self._on_change()

    def find_teacher(self):
        self.log("监听 7777 找教师机（最多 5 秒）…", "info")
        self.app.bg.submit(lambda: TF.find_teacher(timeout=5.0),
                           on_done=self._teacher_done,
                           on_error=lambda exc: self.log("发现失败：%s" % exc, "err"))

    def _teacher_done(self, res):
        ip = getattr(res, "ip", "") or ""
        reason = getattr(res, "reason", "?")
        if not ip:
            self.log("没听到 teacherip（reason=%s）：教师机没在广播，或不同网段" % reason,
                     "warn")
            return
        self.v_teacher.set(ip)
        row = self.iface() or {}
        mac = ARP.mac_of(ip, row.get("name"))
        self.v_tmac.set(mac)
        self.log("教师机 IP：%s%s" % (ip, "，MAC %s" % mac if mac else "（MAC 未知）"),
                 "done")
        self._sync_mac_labels()
        self._on_change()

    # ---- 交给 domain 的上下文 ------------------------------------------
    def context(self):
        row = self.iface() or {}
        return {"my_mac": row.get("mac", ""), "my_ip": row.get("ip", ""),
                # 本机全部地址（多网卡/多 IP 的机器上，只比 my_ip 会漏掉其余本机地址）
                "local_ips": [one.get("ip") for one in ARP.ifaces() if one.get("ip")],
                "prefix": row.get("prefix") or 24,
                "gateway_ip": self.v_gateway.get().strip(),
                "gateway_mac": self.v_gmac.get().strip(),
                "teacher_ip": self.v_teacher.get().strip(),
                "teacher_mac": self.v_tmac.get().strip(),
                "custom_ip": self.v_custom.get().strip(),
                "custom_mac": self.v_cmac.get().strip(),
                "victims": self.victims(),
                "forward_ok": ARP.forward_supported()[0],
                "neighbors": self.rows}


__all__ = ["ScenarioSection", "TargetSection"]
