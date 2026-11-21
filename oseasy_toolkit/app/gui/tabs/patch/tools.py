# -*- coding: utf-8 -*-
"""补丁页的运行时工具子页：备份管理、密码、USB/网络解锁、假截图、广播窗口化。"""
from __future__ import annotations

import os
import time
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk

from oseasy_toolkit.features.patch import (broadcast, crypto, engine,
                                           runtime_unlock, shellcode, verify)
from oseasy_toolkit.app.gui.widgets import labeled_entry


def _read_bytes(path):
    """读整份文件并立即关句柄（R33）。

    Windows 上 open(...).read() 不关句柄，随后写回同一文件会撞
    PermissionError: 另一个程序正在使用。
    """
    with open(path, "rb") as fh:
        return fh.read()


class BackupPage(ttk.Frame):
    """备份管理子页：.bak 清单、刷新、回滚选中、删除选中。

    依赖由 PatchTab 注入：
      app        后台任务泵与确认框
      log        日志面板
      v_dir      安装目录变量（备份就在它下面）
      prog_start 批量进度开始（PatchTab._prog_start）
      batch_error 批量异常（PatchTab._batch_error）
      run_batch  批量执行入口（PatchTab._run_batch）
    """

    def __init__(self, parent, app, log, v_dir, prog_start, batch_error, run_batch):
        ttk.Frame.__init__(self, parent, padding=4)
        parent.add(self, text="备份管理")
        self.app = app
        self.log = log
        self.v_dir = v_dir
        self._prog_start = prog_start
        self._batch_error = batch_error
        self._run_batch = run_batch
        self._bak_items = {}
        self._build()

    # ---- 构建 ----------------------------------------------------------
    def _build(self):
        ttk.Label(self, text="目录下的 .bak 备份；回滚 = 用备份覆盖原文件（备份本身保留）。",
                  foreground="#666666").grid(row=0, column=0, columnspan=2, sticky="w")
        cols = ("name", "size", "mtime", "orig")
        self.bak_tree = ttk.Treeview(self, columns=cols, show="headings", height=6)
        for col, title, width in (("name", "备份文件", 260), ("size", "大小", 90),
                                  ("mtime", "时间", 150), ("orig", "原文件", 120)):
            self.bak_tree.heading(col, text=title)
            self.bak_tree.column(col, width=width, anchor="w")
        self.bak_tree.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=4)
        bbar = ttk.Scrollbar(self, orient="vertical", command=self.bak_tree.yview)
        bbar.grid(row=1, column=2, sticky="ns")
        self.bak_tree.configure(yscrollcommand=bbar.set)
        side = ttk.Frame(self)
        side.grid(row=2, column=0, columnspan=3, sticky="we")
        ttk.Button(side, text="刷新", command=self.refresh).pack(side="left")
        ttk.Button(side, text="回滚选中",
                   command=self.restore_selected).pack(side="left", padx=4)
        ttk.Button(side, text="删除选中备份",
                   command=self.delete_selected).pack(side="left")
        self.lbl_bak = ttk.Label(self, text="", foreground="#666666")
        self.lbl_bak.grid(row=3, column=0, columnspan=3, sticky="w")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)

    # ---- 列表 ----------------------------------------------------------
    def refresh(self, silent=False):
        # bak_tree 在 _build 里建好之后才会有人调到这里（R49 的恒真守卫已删）
        files = verify.backup_files(self.v_dir.get())
        self.bak_tree.delete(*self.bak_tree.get_children())
        self._bak_items = {}
        for idx, item in enumerate(files):
            iid = "b%d" % idx
            self._bak_items[iid] = item
            self.bak_tree.insert("", "end", iid=iid, values=(
                item["name"],
                ("%d B" % item["size"]) if item["size"] is not None else "-",
                time.strftime("%Y-%m-%d %H:%M:%S",
                              time.localtime(item["mtime"])) if item["mtime"] else "-",
                "存在" if item["original_exists"] else "缺失"))
        self.lbl_bak.config(text="共 %d 个备份文件" % len(files))
        if not silent:
            self.log.log("备份列表已刷新：%d 个" % len(files), "info")

    def _selected(self):
        items = getattr(self, "_bak_items", {})
        return [items[iid] for iid in self.bak_tree.selection() if iid in items]

    # ---- 回滚 / 删除 ----------------------------------------------------
    def restore_selected(self):
        items = self._selected()
        if not items:
            self.log.log("未选择备份文件", "warn")
            return
        if not self.app.confirm("用 %d 个备份覆盖对应原文件？" % len(items)):
            return
        self._run_batch([(it["name"], lambda i=it: verify.restore_backup(i["path"],
                                                                       i["original"]))
                         for it in items], "备份回滚")

    def delete_selected(self):
        items = self._selected()
        if not items:
            self.log.log("未选择备份文件", "warn")
            return
        if not self.app.confirm("删除 %d 个备份文件？删除后无法再回滚。" % len(items)):
            return

        def work():
            results = []
            for it in items:
                try:
                    os.remove(it["path"])
                    results.append((it["name"], True, "已删除"))
                except OSError as exc:
                    results.append((it["name"], False, str(exc)))
            return results
        self._prog_start("删除备份（%d 个）" % len(items), len(items))
        self.app.bg.submit(work, on_done=self._delete_done,
                           on_error=self._batch_error)

    def _delete_done(self, results):
        for name, ok, msg in results:
            self.log.log("%s: %s %s" % (name, "OK" if ok else "FAIL", msg),
                         "done" if ok else "err")
        self.refresh()


class PasswordPage(ttk.Frame):
    """core.conf / Student.exe 密码子页：读取明文密码、设置新密码。"""

    def __init__(self, parent, log, v_dir):
        ttk.Frame.__init__(self, parent, padding=6)
        parent.add(self, text="core.conf 密码")
        self.log = log
        self.v_dir = v_dir
        self._build()

    def _build(self):
        self.v_conf = tk.StringVar(value=self._derive("core.conf"))
        self.v_stu = tk.StringVar(value=self._derive("Student.exe"))
        labeled_entry(self, "core.conf", self.v_conf, width=52, row=0)
        labeled_entry(self, "Student.exe", self.v_stu, width=52, row=1)
        ttk.Button(self, text="读取明文密码",
                   command=self.read_pw).grid(row=2, column=0, sticky="w", pady=4)
        ttk.Button(self, text="设置新密码",
                   command=self.set_pw).grid(row=2, column=1, sticky="w")
        ttk.Label(self, text="算法: Crypto++ Mash + DES-EDE2-CBC + HMAC-SHA1；"
                             "写回时自动重算 /MD5/ 签名；路径跟随安装目录自动更新。",
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w")

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        """安装目录变化时同步默认路径（修掉此前路径不跟随的问题）。"""
        self.v_conf.set(self._derive("core.conf"))
        self.v_stu.set(self._derive("Student.exe"))

    def _pp(self):
        try:
            return crypto.passphrase(self.v_stu.get().strip() or None,
                                     self.v_conf.get().strip())
        except Exception as exc:
            self.log.log("passphrase 获取失败: %s" % exc, "err")
            return None, None

    def read_pw(self):
        pp, src = self._pp()
        if not pp:
            return
        try:
            raw = _read_bytes(self.v_conf.get())
            blob = bytes.fromhex(crypto.conf_field(raw))
            text = crypto.decrypt(blob, pp).decode("utf-8", "replace")
            self.log.log("passphrase 来源: %s" % src, "info")
            self.log.log("明文密码: %r" % text, "done")
        except Exception as exc:
            self.log.log("读取失败: %s" % exc, "err")

    def set_pw(self):
        new = simpledialog.askstring("设置密码", "新的退出密码（≤8 字节）", show="*",
                                     parent=self.winfo_toplevel())
        if not new:
            return
        pp, _src = self._pp()
        if not pp:
            return
        try:
            blob = crypto.encrypt(new.encode("utf-8"), pp)
            sig = crypto.conf_write(self.v_conf.get(), blob, resign=True)
            self.log.log("已写入新密码（签名 %s）" % sig, "done")
        except Exception as exc:
            self.log.log("写入失败: %s" % exc, "err")


class UnlockPage(ttk.Frame):
    """USB / 网络解锁子页：只改运行时状态，不改文件。"""

    def __init__(self, parent, app, log, log_cb):
        ttk.Frame.__init__(self, parent, padding=6)
        parent.add(self, text="USB/网络解锁")
        self.app = app
        self.log = log
        self._log_cb = log_cb
        self._build()

    def _build(self):
        ttk.Button(self, text="USB 解锁（StopWorking + 重枚举）",
                   command=lambda: self._bg(runtime_unlock.usb_unlock_full)
                   ).pack(anchor="w", pady=3)
        ttk.Button(self, text="解除 OeNetLimit 网络限制",
                   command=lambda: self._bg(runtime_unlock.net_enable_full)).pack(anchor="w")
        ttk.Label(self, text="仅修改运行时状态，不改文件；需 Windows + 管理员。",
                  foreground="#666666").pack(anchor="w", pady=6)

    def _bg(self, fn):
        self.app.bg.submit(lambda: fn(self._log_cb),
                           on_done=lambda r: self.log.log("完成: %s" % (r,), "done"),
                           on_error=lambda e: self.log.log(str(e), "err"))


class FakeScreenPage(ttk.Frame):
    """假截图子页：用本地 BMP 替换截图函数（文件模式 / 内存模式）。"""

    def __init__(self, parent, app, log, log_cb, v_dir):
        ttk.Frame.__init__(self, parent, padding=6)
        parent.add(self, text="假截图")
        self.app = app
        self.log = log
        self._log_cb = log_cb
        self.v_dir = v_dir
        self.v_bmp = tk.StringVar(value="")
        self._build()

    def _build(self):
        labeled_entry(self, "BMP(32bpp)", self.v_bmp, width=48, row=0)
        ttk.Button(self, text="选择…", command=self._pick_bmp).grid(row=0, column=2, padx=4)
        ttk.Button(self, text="应用到文件（StudentLogic.dll）",
                   command=self.apply_file).grid(row=1, column=0, sticky="w", pady=4)
        ttk.Button(self, text="应用到运行中进程",
                   command=self.apply_mem).grid(row=1, column=1, sticky="w")
        ttk.Label(self, text="把 FUN_1008CB70 函数体替换为读取本地 BMP 的 shellcode；"
                             "文件模式会先备份。", foreground="#666666").grid(
            row=2, column=0, columnspan=3, sticky="w")

    def _pick_bmp(self):
        p = filedialog.askopenfilename(filetypes=[("BMP", "*.bmp")])
        if p:
            self.v_bmp.set(p)

    def apply_file(self):
        # R7：Tk 变量只能在主线程读；worker 里只接收普通字符串
        bmp = self.v_bmp.get().strip()
        d = self.v_dir.get().strip()
        if not bmp or not os.path.isfile(bmp):
            self.log.log("请先选择 BMP 文件", "warn")
            return
        tgt = engine.target_for("screencap_fake")
        if not tgt:
            self.log.log("数据表缺少 screencap_fake 目标", "err")
            return
        self.app.bg.submit(
            lambda: shellcode.apply_fake_screen(d, tgt, bmp, self._log_cb),
            on_done=lambda _r: self.log.log("假截图 patch 完成", "done"),
            on_error=lambda e: self.log.log(str(e), "err"))

    def apply_mem(self):
        # R7：同上，后台线程不碰 Tk
        bmp = self.v_bmp.get().strip()
        if not bmp or not os.path.isfile(bmp):
            self.log.log("请先选择 BMP 文件", "warn")
            return
        self.app.bg.submit(
            lambda: shellcode.apply_fake_screen_mem(self._log_cb, bmp),
            on_done=lambda r: self.log.log("完成: %s" % (r,), "done"),
            on_error=lambda e: self.log.log(str(e), "err"))


class BroadcastPage(ttk.Frame):
    """广播窗口化子页：对 MultiClient.exe 套用/校验/回滚窗口化方案。"""

    def __init__(self, parent, app, log, v_dir):
        ttk.Frame.__init__(self, parent, padding=6)
        parent.add(self, text="广播窗口化")
        self.app = app
        self.log = log
        self.v_dir = v_dir
        self._build()

    def _build(self):
        self.v_bin = tk.StringVar(value=self._derive("MultiClient.exe"))
        self.v_bout = tk.StringVar(value=os.path.join(self.v_dir.get(),
                                                      "MultiClient.patched.exe"))
        labeled_entry(self, "输入", self.v_bin, width=48, row=0)
        labeled_entry(self, "输出", self.v_bout, width=48, row=1)
        ttk.Button(self, text="选择…", command=self._pick_input).grid(row=0, column=2, padx=4)
        self.v_scheme = tk.StringVar(value="E")
        ttk.Label(self, text="方案").grid(row=2, column=0, sticky="w")
        ttk.Combobox(self, textvariable=self.v_scheme, values=sorted(broadcast.SCHEMES),
                     state="readonly", width=6).grid(row=2, column=1, sticky="w")
        ttk.Label(self, text="；".join("%s: %s" % (k, v)
                                       for k, v in broadcast.SCHEME_DESC.items()),
                  foreground="#666666").grid(row=3, column=0, columnspan=3, sticky="w")
        ttk.Button(self, text="应用",
                   command=self.apply).grid(row=4, column=0, sticky="w", pady=4)
        ttk.Button(self, text="仅校验(dry)",
                   command=self.dry).grid(row=4, column=1, sticky="w")
        ttk.Button(self, text="回滚校验",
                   command=self.revert).grid(row=4, column=2, sticky="w")

    def _derive(self, name):
        return os.path.join(self.v_dir.get(), name)

    def sync_paths(self):
        """安装目录变化时同步输入/输出默认路径。"""
        self.v_bin.set(self._derive("MultiClient.exe"))
        self.v_bout.set(os.path.join(self.v_dir.get(), "MultiClient.patched.exe"))

    def _pick_input(self):
        p = filedialog.askopenfilename(filetypes=[("可执行文件", "*.exe"), ("全部", "*.*")])
        if p:
            self.v_bin.set(p)

    def apply(self):
        src, dst = self.v_bin.get(), self.v_bout.get()
        if not os.path.isfile(src):
            self.log.log("输入不存在: %s" % src, "err")
            return

        scheme = self.v_scheme.get()

        def work():
            ok, digest, size = broadcast.check_identity(src)
            if not ok:
                return False, "非预期样本 SHA256=%s size=%d" % (digest, size)
            data = bytearray(_read_bytes(src))
            points = broadcast.SCHEMES[scheme]
            errs = broadcast.verify_points(data, points)
            if errs:
                return False, "; ".join(errs)
            applied = broadcast.apply_points(data, points)
            with open(dst, "wb") as fh:
                fh.write(bytes(data))
            return True, "写入 %s（改动 %d 处）" % (dst, len(applied))

        self.app.bg.submit(
            work,
            on_done=lambda r: self.log.log(("OK: " if r[0] else "FAIL: ") + r[1],
                                           "done" if r[0] else "err"),
            on_error=lambda e: self.log.log(str(e), "err"))

    def dry(self):
        src = self.v_bin.get()
        if not os.path.isfile(src):
            self.log.log("输入不存在", "err")
            return
        points = broadcast.SCHEMES[self.v_scheme.get()]

        def work():
            return broadcast.verify_points(bytearray(_read_bytes(src)), points)
        self.app.bg.submit(work, on_done=self._dry_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _dry_done(self, errs):
        self.log.log("校验通过" if not errs else "校验失败: %s" % errs,
                     "done" if not errs else "err")

    def revert(self):
        src = self.v_bin.get()
        orig = filedialog.askopenfilename(title="选择原始 MultiClient.exe")
        if not orig:
            return
        points = broadcast.SCHEMES[self.v_scheme.get()]

        def work():
            return broadcast.revert_report(points, _read_bytes(src), _read_bytes(orig))
        self.app.bg.submit(work, on_done=self._revert_done,
                           on_error=lambda e: self.log.log(str(e), "err"))

    def _revert_done(self, rows):
        for name, status in rows:
            self.log.log("%s: %s" % (name, status), "info")
