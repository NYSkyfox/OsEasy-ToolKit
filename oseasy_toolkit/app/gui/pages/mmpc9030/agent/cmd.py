# -*- coding: utf-8 -*-
"""Agent「命令终端」子页：预设命令、命令历史、黑底终端输出。

本类只管界面与交互，所有需要 Agent 连接/CSP 的动作都通过注入的 host 回调：

    host.alog(text, tag)       写会话日志（同时也是主页可见日志）
    host.need()                Agent 是否在线（False 时已自行报错）
    host.run(fn, on_done=)     后台执行 + 回主线程
    host.agent                 当前 Agent 连接对象

这样本页不知道 AgentPanel 长什么样，外壳改装配也不用动这里。
"""
from __future__ import annotations

import json
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.widgets import trim_text
from oseasy_toolkit.config import limits

#: 预设命令（标签, 命令）。顺序照运维排障习惯：身份 → 系统 → 网络 → 服务。
PRESETS = (
    ("whoami · 当前身份", "whoami"),
    ("hostname · 主机名", "hostname"),
    ("ipconfig · 网络配置", "ipconfig /all"),
    ("systeminfo · 系统信息", "systeminfo"),
    ("ver · 系统版本", "ver"),
    ("tasklist · 进程列表", "tasklist"),
    ("netstat · 监听端口", "netstat -ano | findstr LISTENING"),
    ("query user · 登录用户", "query user"),
    ("sc · 运行中的服务", "sc query state= running"),
    ("netsh · 防火墙状态", "netsh advfirewall show allprofiles state"),
    ("sc oenetlimit · 网络管控服务", "sc query oenetlimit"),
    ("tasklist · 学生端进程", "tasklist | findstr /I \"Student MMPC MultiClient MultiCast\""),
)


class CmdPage(ttk.Frame):
    """命令终端子页。"""

    def __init__(self, parent, host):
        ttk.Frame.__init__(self, parent, padding=4)
        self.host = host
        self._hist = []
        self._hist_pos = 0
        self._build()

    # ---- 构建 ----
    def _build(self):
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="we")
        ttk.Label(bar, text="预设").grid(row=0, column=0, sticky="w")
        self.v_preset = tk.StringVar(value="")
        self.cb_preset = ttk.Combobox(bar, textvariable=self.v_preset,
                                      values=[p[0] for p in PRESETS],
                                      state="readonly", width=26)
        self.cb_preset.grid(row=0, column=1, sticky="w", padx=(4, 8))
        self.cb_preset.bind("<<ComboboxSelected>>", self._preset_pick)
        ttk.Label(bar, text="命令").grid(row=0, column=2, sticky="w")
        self.v_cmd = tk.StringVar(value="whoami")
        self.e_cmd = ttk.Entry(bar, textvariable=self.v_cmd)
        self.e_cmd.grid(row=0, column=3, sticky="we", padx=4)
        self.e_cmd.bind("<Return>", lambda _e: self._exec())
        self.e_cmd.bind("<Up>", self._hist_up)
        self.e_cmd.bind("<Down>", self._hist_down)
        ttk.Button(bar, text="执行", width=7, command=self._exec).grid(row=0, column=4)
        ttk.Button(bar, text="清空输出", width=9,
                   command=self.clear).grid(row=0, column=5, padx=(6, 0))
        ttk.Button(bar, text="复制", width=6,
                   command=self._copy).grid(row=0, column=6, padx=2)
        ttk.Button(bar, text="保存会话", width=9,
                   command=self._save).grid(row=0, column=7, padx=2)
        bar.columnconfigure(3, weight=1)
        ttk.Label(self,
                  text="↑↓ 取历史，Enter 直接执行；"
                       "命令按 cmd.exe 语法执行（不是 PowerShell），输出为追加模式。",
                  foreground="#666666").grid(row=1, column=0, sticky="w", pady=(2, 2))

        box = ttk.Frame(self)
        box.grid(row=2, column=0, sticky="nsew")
        # 黑底终端配色（浅色文字 + 深色选区），与右侧浅色日志区分开
        self.out_text = tk.Text(box, height=14, wrap="word", font=("Consolas", 9),
                                background="#0c0c0c", foreground="#d4d4d4",
                                insertbackground="#ffffff",
                                selectbackground="#264f78", selectforeground="#ffffff",
                                borderwidth=0, highlightthickness=1,
                                highlightbackground="#3c3c3c", highlightcolor="#3c3c3c")
        self.out_text.tag_configure("prompt", foreground="#4ec9b0")   # "$ 命令" 回显
        self.out_text.tag_configure("err", foreground="#f48771")
        self.out_text.tag_configure("dim", foreground="#8a8a8a")
        obar = ttk.Scrollbar(box, orient="vertical", command=self.out_text.yview)
        self.out_text.configure(yscrollcommand=obar.set)
        self.out_text.grid(row=0, column=0, sticky="nsew")
        obar.grid(row=0, column=1, sticky="ns")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)
        self.columnconfigure(0, weight=1)
        # R70：右键菜单的「清空」优先读显式注入的回调。终端嵌在 Notebook/Frame 第 6 层，
        # 靠祖先链猜方法名猜不到，菜单里会缺这一项。
        self.out_text._ctx_clear = self.clear

    # ---- 预设与历史 ----
    def _preset_pick(self, _evt=None):
        name = self.v_preset.get()
        for label, cmd in PRESETS:
            if label == name:
                self.v_cmd.set(cmd)
                self.e_cmd.focus_set()
                return

    def _hist_up(self, _evt=None):
        if not self._hist:
            return "break"
        self._hist_pos = max(0, self._hist_pos - 1)
        self.v_cmd.set(self._hist[self._hist_pos])
        return "break"

    def _hist_down(self, _evt=None):
        if not self._hist:
            return "break"
        self._hist_pos = min(len(self._hist), self._hist_pos + 1)
        self.v_cmd.set("" if self._hist_pos >= len(self._hist)
                       else self._hist[self._hist_pos])
        return "break"

    # ---- 执行 ----
    def _exec(self):
        if not self.host.need():
            return
        cmd = self.v_cmd.get().strip()
        if not cmd:
            return
        self._remember(cmd)
        self.append("\n$ %s\n" % cmd, tag="prompt")
        agent = self.host.agent
        self.host.run(lambda: agent.exec_cmd(cmd), on_done=self.append,
                      on_error=self._failed)

    def _failed(self, exc):
        """执行失败写进终端（红字），而不是只留在另一个子页签的日志里。"""
        self.append("\n[错误] %s\n" % exc, tag="err")
        self.host.alog("命令执行失败: %s" % exc, "err")

    def _remember(self, cmd):
        """记一条历史，并裁到上限（config/limits.py 的 CMD_HISTORY_MAX）。

        以前 _hist 只增不减：长时间排障一下午，翻历史要按几十次 ↑，而且占内存。
        裁完必须同步 _hist_pos，否则第一次按 ↑ 会取到空字符串（索引越界）。
        """
        self._hist.append(cmd)
        if len(self._hist) > limits.CMD_HISTORY_MAX:
            del self._hist[:len(self._hist) - limits.CMD_HISTORY_MAX]
        self._hist_pos = len(self._hist)

    def append(self, text, tag=None):
        """追加输出（主线程调用）。"""
        if text is None:
            return
        if not isinstance(text, str):
            text = json.dumps(text, ensure_ascii=False, default=str)
        # Windows 侧输出是 CRLF，Tk 的 Text 会把 \r 画成小方块，先归一化
        if "\r" in text:
            text = text.replace("\r\n", "\n").replace("\r", "\n")
        tags = (tag,) if tag else ()
        self.out_text.insert("end", text, tags)
        if not text.endswith("\n"):
            self.out_text.insert("end", "\n", tags)
        # R35：终端是只追加控件，不裁剪会随使用时长无限膨胀（与 LogPanel 同一套逻辑）
        trim_text(self.out_text)
        self.out_text.see("end")

    def clear(self):
        self.out_text.delete("1.0", "end")

    def _copy(self):
        text = self.out_text.get("1.0", "end").strip()
        self.clipboard_clear()
        self.clipboard_append(text)
        self.host.alog("已复制输出 %d 字符到剪贴板" % len(text), "info")

    def _save(self):
        path = filedialog.asksaveasfilename(defaultextension=".txt",
                                            initialfile="agent_session.txt",
                                            filetypes=[("文本", "*.txt"), ("全部", "*.*")])
        if not path:
            return
        text = self.out_text.get("1.0", "end")
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        except OSError as exc:
            # 目标路径只读/被占用/无权限：必须说出来，否则用户以为存好了
            self.append("\n[错误] 保存失败: %s\n" % exc, tag="err")
            self.host.alog("会话保存失败 %s: %s" % (path, exc), "err")
            return
        self.host.alog("会话已保存 %s（%d 字符）" % (path, len(text)), "done")


__all__ = ["CmdPage", "PRESETS"]