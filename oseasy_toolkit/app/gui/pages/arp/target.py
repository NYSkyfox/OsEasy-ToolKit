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
        self.lst = tk.Listbox(holder, height=6, selectmode="extended",
                              exportselection=False, activestyle="dotbox")
        self.lst.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.lst.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.lst.config(yscrollcommand=scroll.set)
        self.lst.bind("<<ListboxSelect>>", lambda _event: self._sync_count())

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
        """重建网卡下拉：默认选默认路由那块（多网卡机器上这是唯一合理的默认）。"""
        self._ifaces = ARP.ifaces()
        rows = self._ifaces
        names = [row["name"] for row in rows]
        current = self.v_iface.get()
        self.cb_iface.config(values=names, state="readonly" if names else "disabled")
        if current in names:
            self.v_iface.set(current)
        elif names:
            self.v_iface.set(ARP.default_iface() or names[0])
        self.rows = []
        self.lst.delete(0, "end")
        self._iface_changed()
        self.refresh_neighbors(announce=False)   # 进页面就有机器可选，不必先点扫描
        self._sync_count()

    def iface(self):
        """当前网卡（读缓存）：枚举在 Windows 上很贵，只允许 reload_ifaces() 触发。"""
        name = self.v_iface.get()
        for row in self._ifaces:
            if row["name"] == name:
                return row
        return None

    def _iface_changed(self):
        row = self.iface()
        if row:
            self.lbl_iface.config(text="MAC %s · IP %s/%s · 网关 %s" % (
                row["mac"], row["ip"] or "未配置", row["prefix"] or "-",
                row["gateway"] or "无"))
        else:
            self.lbl_iface.config(text="没有可用网卡")
        self.autofill()
        self._on_change()

    def autofill(self):
        """把能自动取的都填上；已经手填过的不覆盖（用户的输入优先）。"""
        row = self.iface() or {}
        if not self.v_gateway.get().strip() and row.get("gateway"):
            self.v_gateway.set(row["gateway"])
        for ip_var, mac_var in ((self.v_gateway, self.v_gmac),
                                (self.v_teacher, self.v_tmac),
                                (self.v_custom, self.v_cmac)):
            ip = ip_var.get().strip()
            if ip and not mac_var.get().strip():
                mac = ARP.mac_of(ip, row.get("name"))
                if mac:
                    mac_var.set(mac)

    # ---- 受害机列表 ----------------------------------------------------
    def refresh_neighbors(self, announce=True):
        """读邻居表填列表：已经有缓存的机器立刻能用（比扫描快，但只有通过信的）。

        优先只留当前网卡的条目 —— 否则 docker0/虚拟网卡上的邻居会把列表塞满，
        用户还得自己去分辨哪台才是同网段的。若一块都对不上（Windows 的 iface 记的是
        接口 IP），就退回显示全部，总比空列表好。
        """
        try:
            rows = ARP.neighbors()
        except Exception as exc:
            self.log("读邻居表失败：%s" % exc, "err")
            return
        name = (self.iface() or {}).get("name", "")
        mine = [row for row in rows if row.get("iface") == name]
        if mine:
            rows = mine
        # 网关不进受害机列表：它是「被冒充的对象」，不是「要断网的人」。
        # 双向场景已经自动为它生成反向方向，列在这里只会让人以为选错了。
        gateway_ip = (self.iface() or {}).get("gateway", "")
        rows = [row for row in rows if row["ip"] != gateway_ip]
        self._merge([{"ip": row["ip"], "mac": row["mac"]} for row in rows])
        if announce:
            self.log("邻居表 %d 条（要更多就点「扫描网段」）" % len(rows), "info")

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
        """并进列表：按 IP 去重，保留原有勾选，列表为空时自动全选（省一步点击）。"""
        had_selection = bool(self.lst.curselection())
        known = dict((row["ip"], row) for row in self.rows)
        for row in rows:
            if row.get("ip") and row.get("mac"):
                known[row["ip"]] = {"ip": row["ip"], "mac": row["mac"].upper()}
        self.rows = sorted(known.values(), key=lambda item: tuple(
            int(part) for part in item["ip"].split(".") if part.isdigit()) or (0,))
        self.lst.delete(0, "end")
        for row in self.rows:
            self.lst.insert("end", "%-16s %s" % (row["ip"], row["mac"]))
        if not had_selection and self.rows:
            self.lst.selection_set(0, "end")
        self._sync_count()
        self._on_change()

    def select_all(self):
        self.lst.selection_set(0, "end")
        self._sync_count()
        self._on_change()

    def select_none(self):
        self.lst.selection_clear(0, "end")
        self._sync_count()
        self._on_change()

    def victims(self):
        picked = []
        for index in self.lst.curselection():
            if 0 <= index < len(self.rows):
                picked.append(dict(self.rows[index]))
        return picked

    def _sync_count(self):
        picked = len(self.lst.curselection())
        if not self.rows:
            self.lbl_count.config(text="列表为空：点「扫描网段」找机器")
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
