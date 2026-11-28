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
        self.btn_portable = ttk.Button(
            bar, text="解包并使用（不装安装器 / 不重启）", command=self._portable)
        self.btn_portable.pack(side="left")
        self.btn_npcap = ttk.Button(bar, text="跑官方安装器（/S 静默）",
                                    command=self._npcap)
        self.btn_npcap.pack(side="left", padx=(8, 0))
        self.btn_undo = ttk.Button(bar, text="撤销（删驱动服务）", command=self._undo)
        self.btn_undo.pack(side="left", padx=(8, 0))
        self.lbl_repair = ttk.Label(bar, text="", foreground="#888888")
        self.lbl_repair.pack(side="left", padx=(10, 0))
        
    # ---- 检查 ----------------------------------------------------------
    def refresh(self):
        """重新体检并把结论回给页面（页面据此决定按钮能不能点）。"""
        try:
            diag = ARP.diag()
        except Exception as exc:
            self.ok = False
            self.lbl.config(text="✘ 检查失败：%s" % exc, foreground="#b00020")
            self._on_change(False, {})
            return
        self.diag = diag
        self.ok = bool(diag["backend"]["ok"])
        self.lbl.config(text=("✔ " if self.ok else "✘ ") + diag["backend"]["note"],
                        foreground="#1e7b34" if self.ok else "#b00020")
        self._sync_repair()
        self._on_change(self.ok, diag)

    def _sync_repair(self):
        """三条修复按钮的可点状态 + 为什么（不解释「灰」是最常见的困惑来源）。"""
        path, _note = ARP.installer()
        can_install = bool(path)
        eligible, _why = ARP.portable_available()
        can_fix = (not self.ok) and eligible and can_install
        self.btn_portable.config(state="normal" if can_fix else "disabled")
        self.btn_npcap.config(state="normal" if ((not self.ok) and can_install)
                              else "disabled")
        self.btn_undo.config(state="normal" if ((not self.ok) and eligible)
                             else "disabled")
        if self.ok:
            self.lbl_repair.config(
                text="（当前后端已就绪，这三项只在 Windows 缺 Npcap 时用）")
        elif not can_install:
            self.lbl_repair.config(
                text="（安装目录里没有 npcapSetup.exe，无法自动修复）")
        else:
            self.lbl_repair.config(text="（点「解包并使用」即可，不需重启）")

    # ---- 三条修复路径 --------------------------------------------------
    def _portable(self):
        if not self.app.confirm(
                "将从安装目录的 x64\\npcapSetup.exe 里解出三个文件到临时目录：\n"
                "  wpcap.dll（用户态 pcap API）\n"
                "  Packet.dll（它的下层）\n"
                "  NPCAP.sys（内核驱动，已签名）\n\n"
                "然后把 NPCAP.sys 复制到 System32\\drivers 并 sc create + sc start。\n"
                "start=demand 的驱动 sc start 即生效，**不需要重启**；随时可用「撤销」删掉。\n"
                "需要管理员权限。继续？"):
            return
        self.log("正在解包并安装驱动…", "info")
        self.app.bg.submit(ARP.portable_install, on_done=self._portable_done,
                           on_error=lambda exc: self.log("解包安装失败: %s" % exc, "err"))

    def _portable_done(self, res):
        ok, msg, results = res
        for desc, good, out in results:
            self.log("%s：%s" % (desc, "成功" if good else "失败"),
                     "done" if good else "err")
            if not good and out:
                self.log("    %s" % out.splitlines()[-1][:160], "warn")
        self.log(msg, "done" if ok else "err")
        self.refresh()

    def _npcap(self):
        path, note = ARP.installer()
        if not path:
            self.log(note, "err")
            return
        if not self.app.confirm(
                "将运行：\n%s\n\n静默参数 /S，会弹 UAC 请求管理员权限。\n"
                "Npcap 是抓包驱动（Os-Easy 自带的 LISSNetInfoSniffer 也在用它），"
                "本工具不用任何 Python 第三方包。\n\n继续？" % path):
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
