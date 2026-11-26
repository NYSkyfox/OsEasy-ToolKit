# -*- coding: utf-8 -*-
"""Agent「文件浏览」子页：远端目录树 + 下载/上传/新建/重命名/复制/删除/截图/复制路径。

依赖由 AgentPanel 装配时以 host 注入（本页不反向依赖外壳）：

    host.alog(text, tag)            写会话日志
    host.need()                     Agent 是否在线（False 时已自行报错）
    host.run(fn, on_done=)          后台执行 + 回主线程
    host.agent                      当前 Agent 连接对象
    host.ask(title, prompt, initial=)  单行输入框
    host.confirm(text)              是/否确认
    host.local_ip()                 本机 IP（此处未用，保留给后续扩展）
    host.xfer_start/tick/done(...)  传输进度条
"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.features.udp import mmpc9030 as S


def norm_remote(path):
    """规范化 Windows 远端路径（R34）。

    统一反斜杠、折叠重复分隔符（保留 UNC 前导 \\）、盘符根补回尾部反斜杠。
    远端默认值此前写成 r"C:\\\\Windows"（实际是两个反斜杠），↑ 会算出畸形路径。
    """
    p = (path or "").strip().replace("/", "\\")
    if not p:
        return p
    unc = p.startswith("\\\\")
    if unc:
        p = p[2:]
    while "\\\\" in p:
        p = p.replace("\\\\", "\\")
    p = p.rstrip("\\")
    if not p:
        p = "\\"
    if unc:
        return "\\\\" + p
    if len(p) == 2 and p[1] == ":":
        return p + "\\"
    return p


class FilesPage(ttk.Frame):
    """远端文件浏览子页。"""

    def __init__(self, parent, host):
        ttk.Frame.__init__(self, parent, padding=4)
        self.host = host
        self._entries = {}
        self._cur_path = ""
        self._build()

    # ---- 构建 ----
    def _build(self):
        bar = ttk.Frame(self)
        bar.grid(row=0, column=0, sticky="we")
        ttk.Label(bar, text="路径").grid(row=0, column=0, sticky="w")
        # R34：raw 字符串里写 "\\\\" 实际是两个字面反斜杠，默认路径会畸形
        self.v_remote_path = tk.StringVar(value=r"C:\Windows")
        self.e_path = ttk.Entry(bar, textvariable=self.v_remote_path)
        self.e_path.grid(row=0, column=1, sticky="we", padx=4)
        self.e_path.bind("<Return>", lambda _e: self.refresh())
        ttk.Button(bar, text="↑", width=3,
                   command=self.up_dir).grid(row=0, column=2)
        ttk.Button(bar, text="进入", width=6,
                   command=self.refresh).grid(row=0, column=3, padx=2)
        ttk.Button(bar, text="刷新", width=6,
                   command=self.refresh).grid(row=0, column=4, padx=2)
        bar.columnconfigure(1, weight=1)

        box = ttk.Frame(self)
        box.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.tree = ttk.Treeview(box, columns=("name", "size", "mtime"),
                                 show="headings", height=10)
        for col, width in (("name", 320), ("size", 90), ("mtime", 150)):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=width, anchor="w")
        fbar = ttk.Scrollbar(box, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=fbar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        fbar.grid(row=0, column=1, sticky="ns")
        self.tree.bind("<Double-1>", self._open_selected)
        self.tree.bind("<Return>", self._open_selected)
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, sticky="we", pady=(4, 0))
        for text, fn in (("下载", self.download), ("上传", self.upload),
                         ("新建目录", self.mkdir), ("重命名", self.rename),
                         ("复制到", self.copy_to), ("删除", self.delete),
                         ("截图", self.shot), ("复制路径", self.copy_remote)):
            ttk.Button(btns, text=text, command=fn).pack(side="left", padx=(0, 4))
        self.lbl = ttk.Label(self, text="双击目录进入，双击文件下载",
                             foreground="#666666")
        self.lbl.grid(row=3, column=0, sticky="w", pady=(2, 0))
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

    # ---- 列表 ----
    def refresh(self, initial=False):
        """刷新远端目录。initial=True 时以 Agent 当前目录为起点。"""
        if not self.host.need():
            return
        path = self.v_remote_path.get().strip()
        if initial and not path:
            path = self.host.agent.pwd()
            self.v_remote_path.set(path)
        agent = self.host.agent

        def work():
            if initial or not path:
                return agent.pwd(), agent.ls(agent.pwd())
            return path, agent.ls(path)

        self.host.run(work, on_done=self._fill)

    def _fill(self, payload):
        path, entries = payload
        path = norm_remote(path)
        self._cur_path = path
        self.v_remote_path.set(path)
        self._entries = {}
        self.tree.delete(*self.tree.get_children())
        for idx, entry in enumerate(entries):
            iid = "f%d" % idx
            self._entries[iid] = entry
            self.tree.insert("", "end", iid=iid, values=(
                entry["name"],
                "目录" if entry["dir"] else S.natural_size(entry["size"]),
                S.ticks_to_str(entry["ticks"])))
        self.lbl.config(text="%s · %d 项（双击目录进入 / 双击文件下载）"
                        % (path, len(entries)))

    def up_dir(self):
        if not self.host.need():
            return
        # 统一规范化：避免默认值/手工输入里的双反斜杠让 remote_parent 算出畸形路径
        self.v_remote_path.set(norm_remote(S.remote_parent(
            self.v_remote_path.get().strip())))
        self.refresh()

    def _selected_entry(self, quiet=True):
        sel = self.tree.selection()
        if not sel:
            if not quiet:
                self.host.alog("请先在列表里选中一项", "warn")
            return None
        return self._entries.get(sel[0])

    def _selected_remote(self):
        entry = self._selected_entry(quiet=False)
        if entry is None:
            return None
        return S.remote_join(self._cur_path, entry["name"])

    def _open_selected(self, _evt=None):
        entry = self._selected_entry()
        if entry is None:
            return
        if entry["dir"]:
            self.v_remote_path.set(S.remote_join(self._cur_path, entry["name"]))
            self.refresh()
        else:
            self.download()

    # ---- 文件操作 ----
    def download(self):
        if not self.host.need():
            return
        remote = self._selected_remote()
        if not remote:
            return
        entry = self._selected_entry()
        local = filedialog.asksaveasfilename(initialfile=entry["name"])
        if not local:
            return
        agent = self.host.agent
        size = entry["size"]
        self.host.xfer_start("下载 %s (%s)" % (entry["name"], S.natural_size(size)))
        self.host.run(
            lambda: agent.download(remote, local, size=size, progress=self.host.progress),
            on_done=lambda n: self.host.xfer_done(
                "下载完成 %s，%s" % (local, S.natural_size(n))))

    def upload(self):
        if not self.host.need():
            return
        local = filedialog.askopenfilename()
        if not local:
            return
        name = os.path.basename(local)
        remote = S.remote_join(self._cur_path, name)
        agent = self.host.agent
        self.host.xfer_start("上传 %s → %s" % (name, remote))
        self.host.run(
            lambda: agent.put_file(local, remote, progress=self.host.progress),
            on_done=lambda n: self._after_upload(n, remote))

    def _after_upload(self, sent, remote):
        self.host.xfer_done("上传完成 %s，%s" % (remote, S.natural_size(sent)))
        self.refresh()

    def mkdir(self):
        if not self.host.need():
            return
        name = self.host.ask("新建目录", "目录名")
        if not name:
            return
        remote = S.remote_join(self._cur_path, name)
        agent = self.host.agent
        self.host.run(lambda: agent.op("MKDIR", remote),
                      on_done=lambda _r: self._op_done("已创建 %s" % remote))

    def rename(self):
        if not self.host.need():
            return
        entry = self._selected_entry(quiet=False)
        if entry is None:
            return
        new = self.host.ask("重命名", "新名称", initial=entry["name"])
        if not new or new == entry["name"]:
            return
        src = S.remote_join(self._cur_path, entry["name"])
        dst = S.remote_join(self._cur_path, new)
        if not self.host.confirm("重命名\n%s\n→ %s" % (src, dst)):
            return
        agent = self.host.agent
        self.host.run(lambda: agent.op("REN", src, dst),
                      on_done=lambda _r: self._op_done("已重命名为 %s" % dst))

    def copy_to(self):
        if not self.host.need():
            return
        remote = self._selected_remote()
        if not remote:
            return
        target_dir = self.host.ask("复制到", "目标目录", initial=self._cur_path)
        if not target_dir:
            return
        if not self.host.confirm("复制\n%s\n→ %s" % (remote, target_dir)):
            return
        agent = self.host.agent
        self.host.run(lambda: agent.op("CP", remote, target_dir),
                      on_done=lambda _r: self._op_done("已复制到 %s" % target_dir))

    def delete(self):
        if not self.host.need():
            return
        entry = self._selected_entry(quiet=False)
        if entry is None:
            return
        remote = S.remote_join(self._cur_path, entry["name"])
        kind = "目录（含全部内容）" if entry["dir"] else "文件"
        if not self.host.confirm("删除%s\n%s\n\n此操作不可恢复，确定继续？"
                                 % (kind, remote)):
            return
        agent = self.host.agent
        self.host.run(lambda: agent.op("RM", remote),
                      on_done=lambda _r: self._after_delete(remote))

    def _after_delete(self, remote):
        self._op_done("已删除 %s" % remote)
        self.refresh()

    def shot(self):
        if not self.host.need():
            return
        path = filedialog.asksaveasfilename(defaultextension=".png",
                                            initialfile="screen.png",
                                            filetypes=[("PNG", "*.png")])
        if not path:
            return
        agent = self.host.agent
        self.host.run(lambda: agent.shot(),
                      on_done=lambda data: self._after_shot(path, data))

    def _after_shot(self, path, data):
        with open(path, "wb") as fh:
            fh.write(data)
        self.host.alog("截图已保存 %s (%s)"
                       % (path, S.natural_size(len(data))), "done")

    def copy_remote(self):
        remote = self._selected_remote()
        if not remote:
            return
        self.clipboard_clear()
        self.clipboard_append(remote)
        self.host.alog("已复制路径 %s" % remote, "info")

    def _op_done(self, text):
        self.host.alog(text, "done")
        self.host.echo("[ok] %s\n" % text)


__all__ = ["FilesPage", "norm_remote"]