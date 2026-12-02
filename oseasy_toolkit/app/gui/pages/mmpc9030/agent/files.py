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

from oseasy_toolkit.app.gui.pages.mmpc9030.agent.icons import IconSet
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
        # 按钮顺序照 Windows 资源管理器：向上一层在路径**左边**，路径框吃掉剩余宽度。
        # 旧版把 ↑ 放在路径右边、名称只有一个箭头，既不像资源管理器，也容易和
        # 「命令终端」页的 ↑（翻历史）混淆，所以这里写成带文字的「↑ 上一层」。
        self.btn_up = ttk.Button(bar, text="↑ 上一层", width=10,
                                 command=self.up_dir)
        self.btn_up.grid(row=0, column=0)
        # R34：raw 字符串里写 "\\\\" 实际是两个字面反斜杠，默认路径会畸形
        self.v_remote_path = tk.StringVar(value=r"C:\Windows")
        self.e_path = ttk.Entry(bar, textvariable=self.v_remote_path)
        self.e_path.grid(row=0, column=1, sticky="we", padx=4)
        self.e_path.bind("<Return>", lambda _e: self.refresh())
        ttk.Button(bar, text="进入", width=6,
                   command=self.refresh).grid(row=0, column=2, padx=2)
        ttk.Button(bar, text="刷新", width=6,
                   command=self.refresh).grid(row=0, column=3, padx=2)
        bar.columnconfigure(1, weight=1)

        box = ttk.Frame(self)
        box.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        # show="tree headings"：图标只能挂在 #0（树列）上，所以名字放 #0、图标跟着它走；
        # size/mtime 仍是普通表头列。只写 show="headings" 的话 image 无处可放。
        self.tree = ttk.Treeview(box, columns=("size", "mtime"),
                                 show="tree headings", height=10)
        self.icons = IconSet(self.winfo_toplevel())
        # 表头用中文：整页其他文案都是中文，留 name/size/mtime 三个英文字段名很突兀
        self.tree.heading("#0", text="名称")
        self.tree.column("#0", width=320, anchor="w",
                         stretch=True)
        for col, title, width in (("size", "大小", 90), ("mtime", "修改时间", 150)):
            self.tree.heading(col, text=title)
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
    def show_error(self, text):
        """把失败原因显示在按钮下面那行灰字上（红色），否则只在日志里，很容易漏看。"""
        self.lbl.config(text=text, foreground="#b00020")
        self.host.alog(text, "err")
        self.host.echo("[err] %s\n" % text)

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
            # 图标按扩展名缓存（一个目录通常只有十几种），取不到就留空
            self.tree.insert("", "end", iid=iid, text=" " + entry["name"],
                             image=self.icons.get(entry) or "",
                             values=("目录" if entry["dir"]
                                     else S.natural_size(entry["size"]),
                                     S.ticks_to_str(entry["ticks"])))
        self.lbl.config(text="%s · %d 项（双击目录进入 / 双击文件下载）"
                        % (path, len(entries)), foreground="#666666")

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

    def _synced_path(self):
        """当前列表真正对应的目录；与路径框不一致时先刷新并拒绝操作。

        为什么必须挡：列表内容是上一次 refresh 的结果，操作却按 _cur_path 拼远端路径。
        用户把路径框改成 D:\ 却没按「进入」就点删除，删掉的其实是 C:\ 旧目录下的同名
        文件——看起来「我明明在 D 盘」，实际动了别的盘。宁可不做，也不能删错。
        """
        typed = norm_remote(self.v_remote_path.get().strip())
        if not typed:
            self.show_error("路径为空：请填写远端目录后按「进入」")
            return None
        if typed != self._cur_path:
            self.show_error("路径已改成 %s，但列表还是 %s：正在按新路径刷新，请刷新后重新选择"
                            % (typed, self._cur_path or "（未加载）"))
            self.refresh()
            return None
        return self._cur_path

    def _selected_remote(self):
        entry = self._selected_entry(quiet=False)
        if entry is None:
            return None
        base = self._synced_path()
        if base is None:
            return None
        return S.remote_join(base, entry["name"])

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
        entry = self._selected_entry(quiet=False)
        if entry is None:
            return
        base = self._synced_path()
        if base is None:
            return
        remote = S.remote_join(base, entry["name"])
        if entry["dir"]:
            self._download_dir(entry, remote)
            return
        local = filedialog.asksaveasfilename(initialfile=entry["name"])
        if not local:
            return
        agent = self.host.agent
        size = entry["size"]
        self.host.xfer_start("下载 %s (%s)" % (entry["name"], S.natural_size(size)))
        self.host.run(
            lambda: agent.download(remote, local, size=size, progress=self.host.progress),
            on_done=lambda n: self.host.xfer_done(
                "下载完成 %s，%s" % (local, S.natural_size(n))),
            on_error=lambda exc: self._xfer_failed("下载 %s" % entry["name"], exc))

    def _download_dir(self, entry, remote):
        """目录走递归下载。

        旧版对目录也调 agent.download(..., size=entry["size"])，而目录的 size 是 0，
        下载循环一次都不进就「成功」返回 0 —— 用户得到的就是一个 0 字节空文件。
        """
        local = filedialog.askdirectory(title="选择保存到哪个目录")
        if not local:
            return
        target = os.path.join(local, entry["name"])
        agent = self.host.agent
        self.host.xfer_start("下载目录 %s → %s" % (entry["name"], target))
        self.host.alog("开始递归下载 %s → %s（先遍历目录算总量）" % (remote, target),
                       "info")

        def work():
            return agent.download_dir(remote, target, progress=self.host.progress)

        self.host.run(work, on_done=lambda res: self._dir_done(target, res),
                      on_error=lambda exc: self._xfer_failed(
                          "下载目录 %s" % entry["name"], exc))

    def _dir_done(self, target, res):
        files, size = res if isinstance(res, tuple) else (res, 0)
        skipped = getattr(self.host.agent, "last_skipped", None) or []
        self.host.xfer_done("目录下载完成 %s：%d 个文件，%s"
                            % (target, files, S.natural_size(size)))
        if skipped:
            # 部分目录读不到时不能只报「完成」：用户会以为整个目录都拿到了
            detail = "；".join("%s（%s）" % (path, why) for path, why in skipped[:5])
            more = "…共 %d 个" % len(skipped) if len(skipped) > 5 else ""
            self.show_error("有 %d 个目录没下下来：%s%s" % (len(skipped), detail, more))
        else:
            self.lbl.config(text="目录下载完成：%d 个文件，%s"
                            % (files, S.natural_size(size)), foreground="#1e7b34")

    def _xfer_failed(self, what, exc):
        """传输失败的统一出口：进度条复位、红字提示、日志留痕。"""
        self.host.xfer_done("%s 失败" % what)
        self.show_error("%s 失败：%s" % (what, exc))

    def upload(self):
        if not self.host.need():
            return
        local = filedialog.askopenfilename()
        if not local:
            return
        name = os.path.basename(local)
        base = self._synced_path()
        if base is None:
            return
        remote = S.remote_join(base, name)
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
        base = self._synced_path()
        if base is None:
            return
        remote = S.remote_join(base, name)
        agent = self.host.agent
        self.host.run(lambda: agent.op("MKDIR", remote),
                      on_done=lambda _r: self._op_done("已创建 %s" % remote),
                      on_error=lambda exc: self._op_failed("新建目录", remote, exc))

    def rename(self):
        if not self.host.need():
            return
        entry = self._selected_entry(quiet=False)
        if entry is None:
            return
        new = self.host.ask("重命名", "新名称", initial=entry["name"])
        if not new or new == entry["name"]:
            return
        base = self._synced_path()
        if base is None:
            return
        src = S.remote_join(base, entry["name"])
        dst = S.remote_join(base, new)
        if not self.host.confirm("重命名\n%s\n→ %s" % (src, dst)):
            return
        agent = self.host.agent
        self.host.run(lambda: agent.op("REN", src, dst),
                      on_done=lambda _r: self._after_rename(dst),
                      on_error=lambda exc: self._op_failed("重命名/移动", src, exc))

    def copy_to(self):
        if not self.host.need():
            return
        remote = self._selected_remote()
        if not remote:
            return
        target_dir = self.host.ask("复制到", "目标目录",
                                   initial=self._cur_path or self.v_remote_path.get())
        if not target_dir:
            return
        if not self.host.confirm("复制\n%s\n→ %s" % (remote, target_dir)):
            return
        agent = self.host.agent
        self.host.run(lambda: agent.op("CP", remote, target_dir),
                      on_done=lambda _r: self._op_done("已复制到 %s" % target_dir),
                      on_error=lambda exc: self._op_failed(
                          "复制", remote + " → " + target_dir, exc))

    def delete(self):
        if not self.host.need():
            return
        entry = self._selected_entry(quiet=False)
        if entry is None:
            return
        base = self._synced_path()
        if base is None:
            return
        remote = S.remote_join(base, entry["name"])
        kind = "目录（含全部内容）" if entry["dir"] else "文件"
        if not self.host.confirm("删除%s\n%s\n\n此操作不可恢复，确定继续？"
                                 % (kind, remote)):
            return
        agent = self.host.agent
        self.host.run(lambda: agent.op("RM", remote),
                      on_done=lambda _r: self._after_delete(remote),
                      on_error=lambda exc: self._op_failed("删除", remote, exc))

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
        try:
            with open(path, "wb") as fh:
                fh.write(data)
        except OSError as exc:
            # 保存到只读/无权限目录：以前异常直接抛进 Tk 回调，用户看不到任何提示
            self.show_error("截图保存失败 %s：%s" % (path, exc))
            return
        self.lbl.config(text="截图已保存 %s" % path, foreground="#1e7b34")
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
        self.lbl.config(text=text, foreground="#1e7b34")
        self.host.alog(text, "done")
        self.host.echo("[ok] %s\n" % text)

    def _op_failed(self, action, target, exc):
        """文件操作失败的统一出口：红字 + 会话日志 + 命令终端。

        以前失败只会落到会话日志（agent.op 返回 'OK'/异常都被忽略），文件浏览页
        自己的那行灰字不会变，于是一堆「点了删除什么反应都没有」的反馈。
        这里把常见原因翻译成人话，原始异常照样附在后面，方便对日志。
        """
        self.show_error("%s失败：%s\n%s" % (action, target, _explain(exc)))

    def _after_rename(self, dst):
        self._op_done("已重命名为 %s" % dst)
        self.refresh()


#: PowerShell / Python 远端报错的常见措辞 -> 人话。命中就补一句「怎么办」，
#: 没命中就把原始异常原样放出来（绝不吞掉，原始信息是排查的唯一依据）。
_REASONS = (
    ("拒绝访问", "没有权限：该文件/目录受 ACL 保护，或需要 SYSTEM 之外的权限"),
    ("access is denied", "没有权限：目标受 ACL 保护"),
    ("being used by another process", "被占用：有程序正打开它，先关掉那个程序"),
    ("另一个程序正在使用", "被占用：有程序正打开它"),
    ("cannot find", "路径不存在：可能已被删除或改名"),
    ("找不到路径", "路径不存在：可能已被删除或改名"),
    ("already exists", "目标已存在：改名/新建时撞名了"),
    ("已存在", "目标已存在：改名/新建时撞名了"),
    ("read-only", "目标是只读的"),
    ("只读", "目标是只读的"),
    ("目录不是空的", "目录非空：Windows 下需逐项删除（本工具已用递归，仍失败说明有受保护项）"),
    ("not empty", "目录非空：有受保护项删不掉"),
)


def _explain(exc):
    """把远端异常翻成人话；识别不了就返回原文。"""
    text = str(exc or "").strip() or "未知原因"
    low = text.lower()
    for needle, human in _REASONS:
        if needle.lower() in low:
            return "%s（原始信息：%s）" % (human, text)
    return text


__all__ = ["FilesPage", "norm_remote", "_explain"]