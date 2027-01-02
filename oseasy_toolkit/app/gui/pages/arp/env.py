# -*- coding: utf-8 -*-
"""① 环境检查：能不能发二层帧，以及 Windows 缺后端时的三条修复路径。

修复入口**常驻**（置灰而不是隐藏）：靠「先失败」才能发现的入口等于没有入口，
而且截图与文档里也拍不到它 —— 上一版就踩过这个坑。
"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.features.discovery import arp as ARP


class EnvSection(ttk.LabelFrame):
    """环境区块：一行结论 + 常驻修复按钮 + 动态原因说明。"""

    def __init__(self, parent, app, log, on_change):
        ttk.LabelFrame.__init__(self, parent, text="① 环境检查", padding=6)
        self.app = app
        self.log = log
        self._on_change = on_change
        self.ok = False
        self.diag = {}
        self.columnconfigure(0, weight=1)
        self.lbl = ttk.Label(self, text="检查中…")
        self.lbl.grid(row=0, column=0, sticky="w")
        ttk.Button(self, text="重新检查", command=self.refresh).grid(
            row=0, column=1, sticky="e")
        ttk.Label(self, justify="left", wraplength=1180, foreground="#666666", text=(
            "这个页签发的是二层原始帧：Linux 用 AF_PACKET（需 root）；Windows 没有 "
            "AF_PACKET，只能借系统里已装的 Npcap 驱动（wpcap.dll，需管理员）。"
            "两者都不需要装任何 Python 第三方包。")
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))
        bar = ttk.Frame(self)
        bar.grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Label(bar, text="Windows 缺后端时：", foreground="#666666").pack(
            side="left", padx=(0, 6))
        # 「解包 + sc create/start」那条路在真机上不成立：Npcap 是 NDIS LWF 驱动，必须经 INF
        # 注册协议实例，否则 StartService 报 error 31（设备无法工作）。已用 GitHub Actions 的
        # Windows runner 实测过，所以界面上只留验证过的那条 —— 官方安装器 /S，装完即用。
        self.btn_npcap = ttk.Button(
            bar, text="跑官方安装器（/S 静默 · 装完即用，无需重启）",
            command=self._npcap)
        self.btn_npcap.pack(side="left", padx=(8, 0))
        self.btn_undo = ttk.Button(bar, text="撤销（删驱动服务）", command=self._undo)
        self.btn_undo.pack(side="left", padx=(8, 0))
        self.lbl_repair = ttk.Label(bar, text="", foreground="#888888")
        self.lbl_repair.pack(side="left", padx=(10, 0))
        
    # ---- 检查 ----------------------------------------------------------
    def refresh(self):
        """后台体检并把结论回给页面（页面据此决定按钮能不能点）。

        ARP.diag() 会枚举网卡、读邻居表、检查转发开关；在 Windows 上含子进程，
        放主线程会让打开页面/点「重新检查」时卡一下，所以全部丢到后台线程。
        """
        try:
            self.lbl.config(text="检查中…", foreground="#666666")
        except Exception:            # noqa: BLE001
            pass

        def work():
            try:
                return ARP.diag()
            except Exception as exc:        # noqa: BLE001 - 在 done 里统一处理
                return exc

        def done(result):
            if isinstance(result, Exception):
                self.ok = False
                try:
                    self.lbl.config(text="✘ 检查失败：%s" % result,
                                    foreground="#b00020")
                except Exception:       # noqa: BLE001
                    pass
                self._on_change(False, {})
                return
            self.diag = result
            self.ok = bool(result["backend"]["ok"])
            try:
                self.lbl.config(
                    text=("✔ " if self.ok else "✘ ") + result["backend"]["note"],
                    foreground="#1e7b34" if self.ok else "#b00020")
                self._sync_repair()
            except Exception:           # noqa: BLE001
                pass
            self._on_change(self.ok, result)

        def failed(exc):
            self.ok = False
            try:
                self.lbl.config(text="✘ 检查失败：%s" % exc, foreground="#b00020")
            except Exception:       # noqa: BLE001
                pass
            self._on_change(False, {})

        self.app.bg.submit(work, on_done=done, on_error=failed)

    def _sync_repair(self):
        """三条修复按钮的可点状态 + 为什么（不解释「灰」是最常见的困惑来源）。"""
        path, _note = ARP.installer()
        can_install = bool(path)
        eligible, _why = ARP.portable_available()
        self.btn_npcap.config(state="normal" if ((not self.ok) and can_install)
                              else "disabled")
        self.btn_undo.config(state="normal" if ((not self.ok) and eligible)
                             else "disabled")
        if self.ok:
            self.lbl_repair.config(
                text="（当前后端已就绪，这两项只在 Windows 缺 Npcap 时用）")
        elif not can_install:
            self.lbl_repair.config(
                text="（安装目录里没有 npcapSetup.exe，无法自动修复）")
        else:
            self.lbl_repair.config(
                text="（点「跑官方安装器」，装完即用、不用重启）")

    # ---- 两条修复路径 --------------------------------------------------

    def _npcap(self):
        path, note = ARP.installer()
        if not path:
            self.log(note, "err")
            return
        if not self.app.confirm(
                "将运行：\n%s\n\n静默参数 /S，会弹 UAC 请求管理员权限。\n"
                "Npcap 是抓包驱动（Os-Easy 自带的 LISSNetInfoSniffer 也在用它），"
                "本工具不用任何 Python 第三方包。\n\n"
                "已在 Windows Server 2025 的 GitHub Actions runner 上实测：安装器返回 0，"
                "立刻就能枚举设备、发帧、收帧、扫网段，**不需要重启**。"
                "（只把 .sys 拷进去再 sc create/start 是不行的：LWF 驱动必须经 INF 注册。）"
                "\n\n继续？" % path):
            return
        self.log("正在安装 Npcap：%s" % note, "info")
        self.app.bg.submit(lambda: ARP.install(timeout=300), on_done=self._npcap_done,
                           on_error=lambda exc: self.log("安装失败: %s" % exc, "err"))

    def _npcap_done(self, res):
        ok, note = res
        self.log(note, "done" if ok else "err")
        self.refresh()

    def _undo(self):
        if not self.app.confirm("将执行 sc stop NPCAP → sc delete NPCAP，并解除解包目录。\n"
                                "（解出来的临时文件不会自动删除。）\n\n继续？"):
            return
        self.app.bg.submit(ARP.portable_remove, on_done=self._undo_done,
                           on_error=lambda exc: self.log("撤销失败: %s" % exc, "err"))

    def _undo_done(self, res):
        ok, msg, _results = res
        self.log(msg, "done" if ok else "err")
        self.refresh()


__all__ = ["EnvSection"]
