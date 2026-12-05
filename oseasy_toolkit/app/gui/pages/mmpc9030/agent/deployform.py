# -*- coding: utf-8 -*-
"""投放配置：端口 / 等待 / 目标端模式 / 解释器（默认收起，一行摘要交代现状）。

从 tab.py 拆出来的理由：这一块只回答一个问题——「下一台按什么参数投放」，
与「现在有几台在线」「点了投放之后怎么编排」无关。它自己读写偏好、自己联动
控件的可用状态，面板只在投放那一刻来取一次 profile()。

布局原则（沿用 1.26.0 的结论）：

  * 一行只放「每次都要用」的东西——那些在面板的动作栏里；
  * 端口/模式/解释器这类「配一次就不动」的收进折叠区，默认收起，收起时用一行
    摘要交代现状，不让人猜现在是什么配置；
  * 长说明（IEX 兼容性、端口挑选规则、SYSTEM 找不到 python 怎么办）交给
    config/tooltips.py 的悬停说明，不在界面上常驻。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.config import agent as agent_cfg
from oseasy_toolkit.features.agent import templates_py as AP
from oseasy_toolkit.features.preferences import settings as prefs

BS = chr(92)


class DeployForm(ttk.Frame):
    """投放参数表单。"""

    def __init__(self, parent, app, on_probe=None, on_log=None):
        ttk.Frame.__init__(self, parent)
        self.app = app
        self.on_probe = on_probe or (lambda: None)
        self.on_log = on_log or (lambda text, tag="info": None)
        self._build()

    # ================================================================ 构建
    def _build(self):
        head = ttk.Frame(self)
        head.pack(fill="x")
        self.v_adv = tk.BooleanVar(value=False)
        self.chk_adv = ttk.Checkbutton(head, text="高级设置", variable=self.v_adv,
                                       command=self._toggle_adv)
        self.chk_adv.pack(side="left")
        self.lbl_summary = ttk.Label(head, text="", foreground="#666666")
        self.lbl_summary.pack(side="left", padx=(10, 0))

        adv = ttk.Frame(self)
        adv.pack(fill="x", pady=(4, 0))
        self.adv = adv

        # ---- 第一行：端口与等待 ----
        line1 = ttk.Frame(adv)
        line1.pack(fill="x")
        self.v_auto_port = tk.BooleanVar(value=True)
        ttk.Checkbutton(line1, text="自动端口", variable=self.v_auto_port,
                        command=self._toggle_ports).pack(side="left")
        # 出厂默认值在 config/agent.py；用户改过的值存 prefs.json，prefs 优先
        self.v_http = tk.StringVar(
            value=str(prefs.get("http_port", "") or agent_cfg.HTTP_PORT_DEFAULT))
        self.v_rev = tk.StringVar(
            value=str(prefs.get("rev_port", "") or agent_cfg.REV_PORT_DEFAULT))
        self.v_wait = tk.StringVar(
            value=str(prefs.get("wait_s", "") or agent_cfg.WAIT_S_DEFAULT))
        ttk.Label(line1, text="脚本HTTP").pack(side="left", padx=(12, 2))
        self.e_http = ttk.Entry(line1, textvariable=self.v_http, width=6)
        self.e_http.pack(side="left")
        ttk.Label(line1, text="反连").pack(side="left", padx=(10, 2))
        self.e_rev = ttk.Entry(line1, textvariable=self.v_rev, width=6)
        self.e_rev.pack(side="left")
        ttk.Label(line1, text="等待(秒)").pack(side="left", padx=(10, 2))
        self.e_wait = ttk.Entry(line1, textvariable=self.v_wait, width=5)
        self.e_wait.pack(side="left")

        # ---- 第二行：目标端模式与解释器 ----
        line2 = ttk.Frame(adv)
        line2.pack(fill="x", pady=(4, 0))
        ttk.Label(line2, text="目标端模式").pack(side="left", padx=(0, 4))
        self.v_mode = tk.StringVar(
            value=str(prefs.get("mode", "") or agent_cfg.TARGET_MODE_DEFAULT))
        self.cb_mode = ttk.Combobox(line2, textvariable=self.v_mode,
                                    values=list(agent_cfg.MODE_CHOICES),
                                    state="readonly", width=11)
        self.cb_mode.pack(side="left")
        self.cb_mode.bind("<<ComboboxSelected>>", self._mode_changed)
        ttk.Label(line2, text="解释器").pack(side="left", padx=(10, 4))
        self.v_interp = tk.StringVar(
            value=str(prefs.get("interp", "") or agent_cfg.INTERP_DEFAULT))
        self.cb_interp = ttk.Combobox(line2, textvariable=self.v_interp,
                                      values=list(AP.PY_INTERPS), state="disabled",
                                      width=9)
        self.cb_interp.pack(side="left")
        ttk.Label(line2, text="解释器路径").pack(side="left", padx=(10, 4))
        # 默认给机房镜像里 Python 3.8 的绝对路径：SYSTEM 账户解析不到用户目录、
        # 也不一定继承 PATH，留空时 PY 模式几乎必然失败（见 config/agent.py）。
        self.v_py_exe = tk.StringVar(
            value=str(prefs.get("py_exe", "") or agent_cfg.PY_EXE_DEFAULT))
        self.e_py_exe = ttk.Entry(line2, textvariable=self.v_py_exe)
        self.e_py_exe.pack(side="left", fill="x", expand=True, padx=(0, 6))
        self.btn_probe = ttk.Button(line2, text="探测", width=6,
                                    command=self.on_probe)
        self.btn_probe.pack(side="left")

        # ---- 第三行：回退策略与就地提示 ----
        line3 = ttk.Frame(adv)
        line3.pack(fill="x", pady=(4, 0))
        # 默认关：换 Python 模式就是为了绕开 powershell 报毒，兜底里带 powershell
        # 会把同样的拦截请回来。需要时再手动勾。
        self.v_ps_fallback = tk.BooleanVar(
            value=bool(prefs.get("ps_fallback", agent_cfg.PS_FALLBACK_DEFAULT)))
        self.chk_ps_fallback = ttk.Checkbutton(
            line3, text="失败时回退 PowerShell（会重新引入 powershell 进程）",
            variable=self.v_ps_fallback)
        self.chk_ps_fallback.pack(side="left")
        self.lbl_exe_hint = ttk.Label(line3, text="", foreground="#666666")
        self.lbl_exe_hint.pack(side="left", padx=(10, 0))
        self.lbl_exe_hint.pack_forget()

        adv.pack_forget()                  # 默认收起
        for var in (self.v_http, self.v_rev, self.v_wait, self.v_auto_port,
                    self.v_interp, self.v_py_exe):
            var.trace_add("write", lambda *_a: self._update_summary())
        self._toggle_ports()
        self._mode_changed()

    # ============================================================== 折叠与摘要
    def _toggle_adv(self):
        if self.v_adv.get():
            self.adv.pack(fill="x", pady=(4, 0))
        else:
            self.adv.pack_forget()

    def _update_summary(self):
        """折叠区收起时，用一行交代「下一台投放会用什么配置」。

        实际端口属于每个目标（左侧列表的「端口」列），这里只讲配置本身，
        免得把「本次」和「下次」混成一句话。
        """
        if not hasattr(self, "lbl_summary"):
            return
        if self.v_auto_port.get():
            ports = "端口 自动"
        else:
            ports = "端口 脚本 %s / 反连 %s" % (self.v_http.get() or "?",
                                              self.v_rev.get() or "?")
        if self.mode() == "python":
            exe = self.py_exe()
            # 远端是 Windows，路径用反斜杠；os.path.basename 在 Linux 上只认 /，
            # 会把整条路径原样返回，摘要就被撑成一行长路径。
            name = (exe.replace(BS, "/").rsplit("/", 1)[-1] if exe
                    else (self.v_interp.get() or "auto"))
            detail = "Python · 解释器 %s" % name
        else:
            detail = "PowerShell"
        self.lbl_summary.config(
            text="%s · %s · 等待 %s 秒" % (ports, detail, self.v_wait.get() or "?"))

    # ================================================================== 联动
    def _mode_changed(self, _evt=None):
        py = self.v_mode.get() == "Python"
        self.cb_interp.configure(state="readonly" if py else "disabled")
        for w in (getattr(self, "e_py_exe", None), getattr(self, "btn_probe", None),
                  getattr(self, "chk_ps_fallback", None)):
            if w is not None:
                try:
                    w.configure(state="normal" if py else "disabled")
                except tk.TclError:
                    pass
        if py:
            tip = ("SYSTEM 找不到 python 时先点「探测」；仍不行就填 python.exe "
                   "的绝对路径") if not self.v_py_exe.get().strip() else ""
            self._exe_hint(tip)
        else:
            self._exe_hint("")
        self._update_summary()

    def _exe_hint(self, tip, color="#b26a00"):
        """更新「解释器路径」右边的提示；空提示就整行撤掉。

        空 Label 也会占一行高度，一直 pack 着会在路径与下面的勾选框之间撑出一条
        空白带（1.23.1 beta 的截图里就有）。
        """
        self.lbl_exe_hint.config(text=tip or "", foreground=color)
        if tip:
            self.lbl_exe_hint.pack(side="left", padx=(10, 0))
        else:
            self.lbl_exe_hint.pack_forget()

    def _toggle_ports(self):
        state = "disabled" if self.v_auto_port.get() else "normal"
        for w in (self.e_http, self.e_rev):
            w.configure(state=state)
        self._update_summary()

    def restore_probe(self):
        """探测结束：按当前模式决定「探测」按钮能不能用。"""
        try:
            self.btn_probe.configure(
                state="normal" if self.mode() == "python" else "disabled")
        except tk.TclError:
            pass

    # ================================================================ 读取
    def mode(self):
        return "python" if self.v_mode.get() == "Python" else "powershell"

    def py_exe(self):
        return self.v_py_exe.get().strip()

    def wait_seconds(self):
        """等待反连的秒数；非法输入回落到默认值（不在这里报错）。"""
        try:
            return max(10, int(self.v_wait.get() or 120))
        except ValueError:
            return 120

    def ports(self):
        """{'http': n, 'rev': n}；0 表示自动。非法输入返回 None。"""
        if self.v_auto_port.get():
            return {"http": 0, "rev": 0}
        try:
            return {"http": int(self.v_http.get() or agent_cfg.HTTP_PORT_DEFAULT),
                    "rev": int(self.v_rev.get() or agent_cfg.REV_PORT_DEFAULT)}
        except ValueError:
            return None

    def profile(self):
        """这次的投放参数（Tk 变量必须在主线程读）。"""
        return {"wait": self.wait_seconds(), "mode": self.mode(),
                "interp": self.v_interp.get() or "auto",
                "py_exe": self.py_exe(),
                "ps_fallback": bool(self.v_ps_fallback.get())}

    # ================================================================ 偏好
    def remember(self):
        """把这一栏的输入记进 prefs，下次打开原样带回。

        以前这段写在「Python 模式」分支里，于是 PowerShell 模式下改的端口/等待从不保存；
        而且每次投放都无脑写 7 个键（每个键一次读改写盘）。现在两种模式都记，且只写
        真正变了的项。
        """
        wanted = {
            "mode": self.v_mode.get(),
            "interp": self.v_interp.get() or "auto",
            "py_exe": self.py_exe(),
            "ps_fallback": bool(self.v_ps_fallback.get()),
            "http_port": self.v_http.get(),
            "rev_port": self.v_rev.get(),
            "wait_s": self.v_wait.get(),
        }
        stored = prefs.load()
        changed = dict((key, value) for key, value in wanted.items()
                       if stored.get(key) != value)
        if not changed:
            return
        stored.update(changed)
        if not prefs.save(stored):
            self.on_log("保存投放设置失败（偏好文件不可写？）：%s"
                        % "、".join(sorted(changed)), "warn")


__all__ = ["DeployForm"]
