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


#: 文件浏览最上级的虚拟目录名（类似 Windows 资源管理器的「此电脑」）
THIS_PC = "此电脑"


def is_drive_root(path):
    """是否是盘符根（norm_remote 规范化之后的 C:\\ 这类）。"""
    p = norm_remote(path)
    return len(p) == 3 and p[1] == ":" and p[2] == "\\"


def _drive_root_of(path):
    """取路径所在磁盘根；UNC 共享保留共享根，其它退回 C:\\。"""
    p = norm_remote(path)
    if len(p) >= 2 and p[1] == ":":
        return p[:2] + "\\"
    if p.startswith("\\\\"):
        return p
    return "C:\\"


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
        # 最上级是「此电脑」虚拟根（列可用磁盘），不再默认停在 C:\Windows
        self.v_remote_path = tk.StringVar(value=THIS_PC)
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
        # selectmode="extended"：Ctrl/Shift 多选，批量下载/删除/复制都基于它
        self.tree = ttk.Treeview(box, columns=("size", "mtime"),
                                 show="tree headings", height=10,
                                 selectmode="extended")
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
        self.tree.bind("<<TreeviewSelect>>", self._selection_changed)
        # 拖出到资源管理器：ttk 没有 OLE 拖出，用「拖离控件后松手」这个手势代替下载
        self.tree.bind("<ButtonPress-1>", self._drag_press, add="+")
        self.tree.bind("<B1-Motion>", self._drag_motion, add="+")
        self.tree.bind("<ButtonRelease-1>", self._drag_release, add="+")
        box.rowconfigure(0, weight=1)
        box.columnconfigure(0, weight=1)

        btns = ttk.Frame(self)
        btns.grid(row=2, column=0, sticky="we", pady=(4, 0))
        for text, fn in (("下载", self.download), ("上传", self.upload),
                         ("新建目录", self.mkdir), ("重命名", self.rename),
                         ("复制到", self.copy_to), ("删除", self.delete),
                         ("截图", self.shot), ("复制路径", self.copy_remote)):
            ttk.Button(btns, text=text, command=fn).pack(side="left", padx=(0, 4))
        self.btn_mount = ttk.Button(btns, text="挂载为网络磁盘",
                                    command=self.go_mount)
        self.btn_mount.pack(side="left", padx=(0, 4))
        self.lbl = ttk.Label(
            self,
            text="双击目录进入，双击文件下载 · 建议将目标机磁盘挂载为本机网络磁盘，"
                 "之后可在资源管理器中直接访问",
            foreground="#666666")
        self.lbl.grid(row=3, column=0, sticky="w", pady=(2, 0))
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        self._drag_out_ready = False
        self._drag_from = None
        self._register_drop()
        # 同一个顶层窗口只有一个 WM_DROPFILES 回调：多目标时哪一页被切到前面，
        # 谁就把回调抢回来。否则「拖进去的文件传到了另一个目标」——比闪退更隐蔽。
        self.bind("<Map>", lambda _event: self._register_drop(), add="+")

    # ---- 挂载入口 ----
    def go_mount(self):
        """跳到「挂载」页并把目标预填为当前 Agent 的目标地址。"""
        app = getattr(self.host, "app", None)
        if app is None:
            return False
        try:
            mount = app.mount
            app.nb.select(mount)
            pick = getattr(mount, "select_host", None)
            if callable(pick):
                pick(getattr(self.host, "host", ""))
        except Exception as exc:            # noqa: BLE001 - 跳页失败不该影响文件浏览
            self.show_error("打开挂载页失败：%s" % exc)
            return False
        return True

    # ---- 列表 ----
    def show_error(self, text):
        """把失败原因显示在按钮下面那行灰字上（红色），否则只在日志里，很容易漏看。"""
        self.lbl.config(text=text, foreground="#b00020")
        self.host.alog(text, "err")
        self.host.echo("[err] %s\n" % text)

    def refresh(self, initial=False):
        """刷新远端目录。initial=True 时默认进入「此电脑」（列出可用磁盘）。"""
        if not self.host.need():
            return
        path = norm_remote(self.v_remote_path.get().strip())
        if initial and not path:
            path = THIS_PC
            self.v_remote_path.set(path)
        agent = self.host.agent

        def work():
            target = path
            if not target:
                target = agent.pwd()
            if target == THIS_PC:
                return THIS_PC, self._list_drives(agent)
            return target, agent.ls(target)

        self.host.run(work, on_done=self._fill)

    def restore_after_reconnect(self):
        """断线重连后回到断开前所在目录。

        默认的 initial=True 会以 Agent 当前目录（通常是 system32）为起点，等于把用户
        正在看的目录丢掉 —— 掉一次线就「跳回 system32」正是这么来的（1.44.3）。
        """
        path = (getattr(self, "_cur_path", "") or "").strip()
        if not path or not self.host.need():
            return False
        self.v_remote_path.set(path)
        self.refresh()
        return True

    def _fill(self, payload):
        path, entries = payload
        if path == THIS_PC:
            self._cur_path = THIS_PC
            self.v_remote_path.set(THIS_PC)
            self._entries = {}
            self.tree.delete(*self.tree.get_children())
            for idx, entry in enumerate(entries):
                iid = "f%d" % idx
                self._entries[iid] = entry
                self.tree.insert("", "end", iid=iid, text=" " + entry["name"],
                                 image=self.icons.get(entry) or "",
                                 values=("磁盘", "-"))
            self.lbl.config(text="此电脑 · %d 个磁盘（双击进入某个磁盘）"
                            % len(entries), foreground="#666666")
            return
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
        self.lbl.config(text="%s · %d 项（双击进入；Ctrl/Shift 多选；可拖文件进来上传）"
                        % (path, len(entries)), foreground="#666666")

    def _list_drives(self, agent):
        """目标机可用磁盘条目；老版本 Agent 不支持 DRIVES 时用当前目录所在盘兜底。"""
        fn = getattr(agent, "drives", None)
        if callable(fn):
            try:
                roots = fn()
                if roots:
                    return [self._drive_entry(one) for one in roots]
            except Exception:          # noqa: BLE001 - 老 Agent 没有 DRIVES，退回当前盘
                pass
        try:
            pwd = agent.pwd()
        except Exception:              # noqa: BLE001 - 取不到当前目录也不该让整页空掉
            pwd = "C:\\"
        return [self._drive_entry(_drive_root_of(pwd))]

    @staticmethod
    def _drive_entry(root):
        root = norm_remote(root)
        return {"name": (root.rstrip("\\") or root), "size": 0, "ticks": 0,
                "dir": True, "drive": True, "root": root}

    def up_dir(self):
        if not self.host.need():
            return
        cur = norm_remote(self.v_remote_path.get().strip())
        if cur == THIS_PC:
            target = THIS_PC          # 已在最上级：保持不动（幂等）
        elif is_drive_root(cur):
            target = THIS_PC          # 盘根再往上就是「此电脑」
        else:
            # 统一规范化：避免默认值/手工输入里的双反斜杠让 remote_parent 算出畸形路径
            target = norm_remote(S.remote_parent(cur))
        self.v_remote_path.set(target)
        self.refresh()

    def _selected_entry(self, quiet=True):
        sel = self.tree.selection()
        if not sel:
            if not quiet:
                self.host.alog("请先在列表里选中一项", "warn")
            return None
        return self._entries.get(sel[0])

    def _selected_entries(self):
        """当前多选的所有条目（按列表顺序）。"""
        rows = []
        for iid in self.tree.selection():
            entry = self._entries.get(iid)
            if entry is not None:
                rows.append(entry)
        return rows

    def _selection_changed(self, _evt=None):
        """选中项变化时更新那行灰字：多选时明确告诉用户支持批量操作。"""
        if not hasattr(self, 'lbl'):
            return
        picked = len(self._selected_entries())
        if self._cur_path == THIS_PC:
            if picked > 1:
                self.lbl.config(text="此电脑 · 已选 %d 个磁盘" % picked,
                                foreground="#1f4e79")
            else:
                self.lbl.config(text="此电脑 · %d 个磁盘（双击进入某个磁盘）"
                                % len(self._entries), foreground="#666666")
            return
        if picked > 1:
            self.lbl.config(text="%s · 已选 %d 项（可批量下载/删除/复制，或拖到资源管理器）"
                            % (self._cur_path, picked), foreground="#1f4e79")
        else:
            self.lbl.config(text="%s · %d 项（双击进入；Ctrl/Shift 多选）"
                            % (self._cur_path, len(self._entries)),
                            foreground="#666666")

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
        if typed == THIS_PC or self._cur_path == THIS_PC:
            self.show_error("「此电脑」下不能执行文件操作：请先双击进入某个磁盘（如 C:）")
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
            if entry.get("drive"):
                self.v_remote_path.set(entry.get("root")
                                       or norm_remote(entry["name"]))
            else:
                self.v_remote_path.set(S.remote_join(self._cur_path, entry["name"]))
            self.refresh()
        else:
            self.download()

    # ---- 文件操作 ----
    def download(self):
        """下载：单选文件走「另存为」，多选（或含目录）走「选目录批量下载」。"""
        if not self.host.need():
            return
        base = self._synced_path()
        if base is None:
            return
        entries = self._selected_entries()
        if not entries:
            self.host.alog("请先在列表里选中要下载的项（可 Ctrl/Shift 多选）", "warn")
            return
        if len(entries) == 1 and not entries[0]["dir"]:
            entry = entries[0]
            local = filedialog.asksaveasfilename(initialfile=entry["name"])
            if not local:
                return
            remote = S.remote_join(base, entry["name"])
            agent = self.host.agent
            size = entry["size"]
            self.host.xfer_start("下载 %s (%s)" % (entry["name"],
                                                   S.natural_size(size)))
            self.host.run(
                lambda: agent.download(remote, local, size=size,
                                       progress=self.host.progress),
                on_done=lambda n: self.host.xfer_done(
                    "下载完成 %s，%s" % (local, S.natural_size(n))),
                on_error=lambda exc: self._xfer_failed(
                    "下载 %s" % entry["name"], exc))
            return
        target = filedialog.askdirectory(title="选择保存到哪个目录（%d 项）"
                                               % len(entries))
        if not target:
            return
        self._download_many(base, entries, target)

    def _download_many(self, base, entries, target):
        """逐个下载到 target（目录会递归）。全部在一个后台任务里跑，进度按累计字节算。"""
        agent = self.host.agent
        self.host.xfer_start("下载 %d 项 → %s" % (len(entries), target))

        def work():
            done_bytes = 0
            files = 0
            failed = []
            # 分母 = 这批文件的总字节（目录要下完才知道大小）。以前传的是
            # progress(done, done)，进度条永远 100%，看不出还剩多少（1.34.1）。
            planned = sum(int(entry.get("size") or 0) for entry in entries
                          if not entry["dir"])
            for entry in entries:
                remote = S.remote_join(base, entry["name"])
                local = os.path.join(target, entry["name"])
                try:
                    if entry["dir"]:
                        count, size = agent.download_dir(remote, local)
                        files += count
                        done_bytes += size
                    else:
                        done_bytes += agent.download(remote, local,
                                                     size=entry["size"])
                        files += 1
                    self.host.progress(done_bytes, max(planned, done_bytes))
                except Exception as exc:      # noqa: BLE001 - 单个失败不拖垮整批
                    failed.append("%s（%s）" % (entry["name"], exc))
            return files, done_bytes, failed

        self.host.run(work, on_done=lambda res: self._many_done(target, res),
                      on_error=lambda exc: self._xfer_failed(
                          "批量下载 → %s" % target, exc))

    def _many_done(self, target, res):
        files, size, failed = res
        self.host.xfer_done("下载完成 %s：%d 个文件，%s"
                            % (target, files, S.natural_size(size)))
        if failed:
            self.show_error("有 %d 项没下下来：%s" % (len(failed),
                                                    "；".join(failed[:5])))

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

    def upload(self, local=None):
        """上传本地文件到当前远端目录。

        local 可以是单个路径、路径列表（拖入时用），或 None（弹多选对话框）。
        """
        if not self.host.need():
            return
        base = self._synced_path()
        if base is None:
            return
        if local is None:
            picked = filedialog.askopenfilenames(title="选择要上传的文件（可多选）")
            if not picked:
                return
            paths = list(picked)
        elif isinstance(local, (list, tuple)):
            paths = [one for one in local if one]
        else:
            paths = [local] if local else []
        if not paths:
            return
        self._upload_many(base, paths)

    def _upload_many(self, base, paths):
        agent = self.host.agent
        total = 0
        for one in paths:
            try:
                total += os.path.getsize(one)
            except OSError:
                pass
        self.host.xfer_start("上传 %d 个文件 → %s" % (len(paths), base))

        def work():
            sent_total = 0
            done = []
            failed = []
            for one in paths:
                name = os.path.basename(one)
                remote = S.remote_join(base, name)
                base_sent = sent_total

                def sub(got, _whole, _base=base_sent):
                    self.host.progress(_base + got, total)

                try:
                    sent_total += agent.put_file(one, remote, progress=sub)
                    done.append(name)
                except Exception as exc:      # noqa: BLE001 - 单个失败继续
                    failed.append("%s（%s）" % (name, exc))
            return done, sent_total, failed

        self.host.run(work, on_done=lambda res: self._upload_done(base, res),
                      on_error=lambda exc: self._xfer_failed(
                          "上传 → %s" % base, exc))

    def _upload_done(self, base, res):
        done, sent, failed = res
        self.host.xfer_done("上传完成 %d 个文件，%s"
                            % (len(done), S.natural_size(sent)))
        if failed:
            self.show_error("有 %d 个文件没传上去：%s"
                            % (len(failed), "；".join(failed[:5])))
        self.refresh()

    def _after_upload(self, sent, remote):
        self.host.xfer_done("上传完成 %s，%s" % (remote, S.natural_size(sent)))
        self.refresh()

    def mkdir(self):
        if not self.host.need():
            return
        base = self._synced_path()
        if base is None:
            return
        name = self.host.ask("新建目录", "目录名")
        if not name:
            return
        remote = S.remote_join(base, name)
        agent = self.host.agent
        self.host.run(lambda: agent.op("MKDIR", remote),
                      on_done=lambda _r: self._op_done("已创建 %s" % remote),
                      on_error=lambda exc: self._op_failed("新建目录", remote, exc))

    def rename(self):
        if not self.host.need():
            return
        base = self._synced_path()
        if base is None:
            return
        entries = self._selected_entries()
        if not entries:
            self.host.alog("请先选中要重命名的一项", "warn")
            return
        if len(entries) > 1:
            self.host.alog("重命名一次只能处理一项（已选 %d 项）" % len(entries), "warn")
            return
        entry = entries[0]
        new = self.host.ask("重命名", "新名称", initial=entry["name"])
        if not new or new == entry["name"]:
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
        base = self._synced_path()
        if base is None:
            return
        entries = self._selected_entries()
        if not entries:
            self.host.alog("请先选中要复制的项（可多选）", "warn")
            return
        target_dir = self.host.ask("复制到", "目标目录（远端路径）",
                                   initial=self._cur_path or self.v_remote_path.get())
        if not target_dir:
            return
        srcs = [S.remote_join(base, entry["name"]) for entry in entries]
        head = srcs[0] if len(srcs) == 1 else "%d 项（%s …）" % (len(srcs), srcs[0])
        if not self.host.confirm("复制\n%s\n→ %s" % (head, target_dir)):
            return
        agent = self.host.agent

        def work():
            failed = []
            for src in srcs:
                try:
                    agent.op("CP", src, target_dir)
                except Exception as exc:      # noqa: BLE001 - 单项失败继续
                    failed.append("%s（%s）" % (src, exc))
            return failed

        def done(failed):
            if failed:
                self._op_failed("复制", target_dir, "；".join(failed[:5]))
            else:
                self._op_done("已复制 %d 项到 %s" % (len(srcs), target_dir))

        self.host.run(work, on_done=done,
                      on_error=lambda exc: self._op_failed("复制", target_dir, exc))

    def delete(self):
        if not self.host.need():
            return
        base = self._synced_path()
        if base is None:
            return
        entries = self._selected_entries()
        if not entries:
            self.host.alog("请先选中要删除的项（可多选）", "warn")
            return
        remotes = [S.remote_join(base, entry["name"]) for entry in entries]
        has_dir = any(entry["dir"] for entry in entries)
        kind = "目录（含全部内容）" if has_dir else "文件"
        if len(remotes) == 1:
            question = "删除%s\n%s\n\n此操作不可恢复，确定继续？" % (kind, remotes[0])
        else:
            question = ("删除 %d 项%s\n%s\n…\n\n此操作不可恢复，确定继续？"
                        % (len(remotes), "（含目录及其内容）" if has_dir else "",
                           remotes[0]))
        if not self.host.confirm(question):
            return
        agent = self.host.agent

        def work():
            failed = []
            for remote in remotes:
                try:
                    agent.op("RM", remote)
                except Exception as exc:      # noqa: BLE001 - 单项失败继续
                    failed.append("%s（%s）" % (remote, exc))
            return failed

        def done(failed):
            if failed:
                self._op_failed("删除", "%d 项中的 %d 项" % (len(remotes), len(failed)),
                                "；".join(failed[:5]))
            else:
                self._op_done("已删除 %d 项" % len(remotes))
            self.refresh()

        self.host.run(work, on_done=done,
                      on_error=lambda exc: self._op_failed("删除", base, exc))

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
        entries = self._selected_entries()
        if not entries:
            self.host.alog("请先选中一项", "warn")
            return
        base = self._synced_path()
        if base is None:
            return
        paths = [S.remote_join(base, entry["name"]) for entry in entries]
        self.clipboard_clear()
        self.clipboard_append("\n".join(paths))
        self.host.alog("已复制 %d 条路径" % len(paths), "info")

    # ---- 拖入上传 / 拖出下载 ----
    def _register_drop(self):
        """把手动拖入的文件接到本页：拖到窗口上松手即上传到当前目录。"""
        from oseasy_toolkit.platform.win import dropfiles
        self.drop_ready = False
        try:
            self.drop_ready = dropfiles.enable(self, self._on_files_dropped)
        except Exception:            # noqa: BLE001 - 拖放是加分项，失败不影响主流程
            self.drop_ready = False
        if not self.drop_ready:
            # 非 Windows / 挂钩失败：把提示写进那行灰字，用户点「上传」照样能用
            self._drop_hint = "拖入不可用（需 Windows），用「上传」按钮"

    def shutdown(self):
        """页签关闭/退出：把拖放钩子摘掉。

        拖放挂钩是**按顶层窗口共用**的（dropfiles._HOOKS[hwnd]），不摘的话
        关掉一个文件页会让其它页的拖入静默失效（1.34.1）。
        """
        try:
            if getattr(self, "drop_ready", False):
                from oseasy_toolkit.platform.win import dropfiles
                dropfiles.disable(self)
        except Exception:                # noqa: BLE001 - 退出流程不抛
            pass
        self.drop_ready = False

    def _on_files_dropped(self, paths):
        """窗口收到拖放：全部上传到当前目录（可多选，一次拖多个也行）。

        整个函数包了一层：这里由窗口过程间接触发，任何没兜住的异常都会变成
        「拖一下就没了」，日志里连一行都不留。
        """
        try:
            self._do_files_dropped(paths)
        except Exception as exc:         # noqa: BLE001 - 拖放失败不该杀进程
            self.show_error("处理拖入文件失败：%s: %s" % (type(exc).__name__, exc))

    def _do_files_dropped(self, paths):
        if not self.host.need():
            return
        base = self._synced_path()
        if base is None:
            return
        files = [one for one in paths if os.path.isfile(one)]
        dirs = [one for one in paths if os.path.isdir(one)]
        if dirs:
            self.host.alog("拖入的是目录，暂不支持整目录上传：%s"
                           % "、".join(dirs[:3]), "warn")
        if not files:
            return
        self.host.alog("拖入 %d 个文件 → %s" % (len(files), base), "info")
        self._upload_many(base, files)

    def _drag_press(self, event):
        """记录按下位置，用于判断「拖出控件」这个手势。"""
        self._drag_from = None
        iid = self.tree.identify_row(event.y)
        if iid:
            self._drag_from = (event.x_root, event.y_root)

    def _drag_motion(self, event):
        # 默认拖选行为要保留：只有指针明显离开控件才认为是「拖出」
        if not self._drag_from:
            return
        x, y = event.x_root, event.y_root
        left, top = self.tree.winfo_rootx(), self.tree.winfo_rooty()
        right = left + self.tree.winfo_width()
        bottom = top + self.tree.winfo_height()
        margin = 24
        if (x < left - margin or x > right + margin
                or y < top - margin or y > bottom + margin):
            self._drag_out_ready = True

    def _drag_release(self, event):
        """拖出控件后松手 = 下载到指定目录（ttk 没有 OLE 拖出，见 docs/CHANGELOG.md 的 1.27.0 条目）。"""
        if not getattr(self, "_drag_out_ready", False):
            return
        self._drag_out_ready = False
        self._drag_from = None
        base = self._synced_path()
        if base is None or not self.host.need():
            return
        entries = self._selected_entries()
        if not entries:
            return
        target = filedialog.askdirectory(
            title="拖出：选择保存到哪个目录（%d 项）" % len(entries))
        if not target:
            return
        self._download_many(base, entries, target)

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


__all__ = ["FilesPage", "THIS_PC", "is_drive_root", "norm_remote", "_explain"]
