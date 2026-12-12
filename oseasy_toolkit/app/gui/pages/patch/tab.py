# -*- coding: utf-8 -*-
"""补丁页外壳：安装目录、体检表、详情/日志、后台刷新调度与工具子页装配。"""
from __future__ import annotations

import os
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.patch import procwatch, report_export, tables, verify
from oseasy_toolkit.app.gui.common.widgets import (LogFanout, LogPanel, labeled_entry,
                                                  save_text_dialog)
from oseasy_toolkit.app.gui.pages.patch.files import FILTERS, FilesPage
from oseasy_toolkit.app.gui.pages.patch.memory import MemoryPage
from oseasy_toolkit.app.gui.pages.patch.tools import (BackupPage, BroadcastPage,
                                                    FakeScreenPage, FfmpegSdlPage)


class PatchTab(ttk.Frame):
    """补丁页：体检表（勾选/筛选/详情）、应用与还原（进度+汇总）、备份管理、运行时工具。

    本类是外壳：建顶部目录栏与体检表、右侧详情/日志、下方工具子页的 Notebook，并持有
    体检后台任务的生命周期（refresh / 过期结果丢弃重跑 / shutdown）。
    行模型与勾选在 FilesPage，内存补丁在 MemoryPage，运行时工具在 tools/ 的几个子页
    （backup / fake_screen / broadcast / ffmpeg_sdl，一个页面对应一个文件）；
    本层只按旧路径转发它们的公开属性/方法（外部脚本按 app.patch.xxx 访问）。
    """

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self._report = None
        # 体检是后台任务（R32）：记录在跑/待办状态，避免重复排队
        self._refreshing = False
        self._refresh_pending = False
        self._refreshing_dir = None
        self._closing = False
        self._action_buttons = []
        self._watch_id = None        # 进程看门狗（进程状态列 + 自动 Patch）
        self._watch_err = 0
        self._build()
        self._watch_start()

    def _build(self):
        # 一份日志投到所有子页的日志格（内存页/文件页各一格，内容始终一致）
        self.log = LogFanout()
        self._build_dir()
        # 子页 Notebook 挪到顶部：原来它在最底下，和文件表抢纵向空间。
        # 顺序：内存 patch（默认打开）→ 文件 patch → 备份/密码/假截图/广播窗口化
        self.nb = ttk.Notebook(self)
        self.nb.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.tools = self.nb
        # 文件 patch 页内：第 0 行动作栏，第 1 行是「表格 | 详情+日志」
        self.files_frame = ttk.Frame(self.nb, padding=2)
        self.nb.add(self.files_frame, text="文件 patch")
        self._build_main()
        self._build_actions()
        self._build_tools()
        # 内存页要用到 self.log，只能等文件页建好再加；加完前置成第一个页签
        self.memory = MemoryPage(self.nb, self.app, self.log, self._log_cb,
                                 self._prog_start, self._batch_step,
                                 self._batch_error, self._prog_text,
                                 save_log=self._save_log)
        self.log.add(self.memory.log_panel)   # 内存页也有自己的日志格
        self.nb.insert(0, self.memory)
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        self.nb.select(self.memory)
        self._sync_actions()
        self.refresh()

    def _sync_actions(self):
        """勾选/选中变化时刷新按钮上的计数与可用状态（不用来回找"能不能点"）。"""
        files = getattr(self, "files", None)
        if files is None or not hasattr(self, "btn_apply"):
            return
        n = len(files.selected)
        busy = bool(getattr(self, "_refbusy", False)) or bool(getattr(self, "_batch_busy", False))
        self.btn_apply.config(text=("应用选中 (%d)" % n) if n else "应用选中",
                              state=("normal" if (n and not busy) else "disabled"))
        self.btn_restore.config(text=("还原选中 (%d)" % n) if n else "还原选中",
                                state=("normal" if (n and not busy) else "disabled"))
        has_cur = bool(files.current_key())
        self.btn_one_apply.config(state=("normal" if (has_cur and not busy) else "disabled"))
        self.btn_one_restore.config(state=("normal" if (has_cur and not busy) else "disabled"))

    def _apply_current(self):
        """只对表格里当前选中的那一行应用补丁。"""
        key = self.files.current_key()
        if not key:
            return
        if self.app.run_remote(["patch", "--dir", self.v_dir.get(), "--apply", key],
                               on_log=self.log.log, label="应用补丁 %s" % key):
            return
        self.files.apply_keys([key])

    def _restore_current(self):
        """只对表格里当前选中的那一行从 .bak 还原。"""
        key = self.files.current_key()
        if not key:
            return
        if self.app.run_remote(["patch", "--dir", self.v_dir.get(), "--restore", key],
                               on_log=self.log.log, label="还原补丁 %s" % key):
            return
        self.files.restore_keys([key])

    def _build_dir(self):
        top = ttk.LabelFrame(self, text="安装目录", padding=4)
        top.grid(row=0, column=0, sticky="we")
        self.v_dir = tk.StringVar(value=self._guess_dir())
        labeled_entry(top, "目录", self.v_dir, width=58, row=0)
        ttk.Button(top, text="浏览…", command=self._browse).grid(row=0, column=2, padx=4)
        ttk.Button(top, text="打开", command=self._open_dir).grid(row=0, column=3)
        self.btn_check = ttk.Button(top, text="检测状态", command=self.refresh)
        self.btn_check.grid(row=0, column=4, padx=4)
        # 摘要挪到同一行右侧：原来它单独占一行，把表格压矮了 20 多像素
        self.lbl_summary = ttk.Label(top, text="", foreground="#666666")
        self.lbl_summary.grid(row=0, column=5, sticky="w", padx=(12, 0))
        self.v_dir.trace_add("write", self._sync_paths)

    def _build_main(self):
        paned = ttk.Panedwindow(self.files_frame, orient="horizontal")
        paned.grid(row=1, column=0, sticky="nsew", pady=(4, 0))
        self.files_frame.rowconfigure(1, weight=1)
        self.files_frame.columnconfigure(0, weight=1)
        # 先建右侧「详情 / 日志」（文件方案页要拿 detail 写行详情），
        # 再按「左 → 右」的顺序加进 paned，保证子页顺序与拆分前一致。
        right = ttk.Panedwindow(paned, orient="vertical")
        det = ttk.LabelFrame(right, text="详情", padding=4)
        # 详情内容通常只有 6~8 行，给太多高度只会空着；日志才需要空间
        right.add(det, weight=1)
        self.detail = tk.Text(det, height=7, wrap="word", font=("Consolas", 9),
                              background="#fbfbfb")
        dbar = ttk.Scrollbar(det, orient="vertical", command=self.detail.yview)
        self.detail.configure(yscrollcommand=dbar.set, state="disabled")
        self.detail.grid(row=0, column=0, sticky="nsew")
        dbar.grid(row=0, column=1, sticky="ns")
        # 单条操作：不用先去左边勾选，选中一行就能直接改这一条
        opbar = ttk.Frame(det)
        opbar.grid(row=1, column=0, columnspan=2, sticky="we", pady=(2, 0))
        ttk.Label(opbar, text="只改这一条：", foreground="#666666").pack(side="left")
        self.btn_one_apply = ttk.Button(opbar, text="应用", width=6,
                                        command=self._apply_current)
        self.btn_one_apply.pack(side="left", padx=(2, 2))
        self.btn_one_restore = ttk.Button(opbar, text="还原", width=6,
                                          command=self._restore_current)
        self.btn_one_restore.pack(side="left")
        det.rowconfigure(0, weight=1)
        det.columnconfigure(0, weight=1)
        logf = ttk.LabelFrame(right, text="日志", padding=4)
        right.add(logf, weight=2)
        btns = ttk.Frame(logf)
        btns.pack(side="bottom", fill="x", pady=(2, 0))   # 先占住底部，日志再吃剩余高度
        self.log_panel = self.log.add(LogPanel(logf, height=8))
        self.log_panel.pack(fill="both", expand=True)
        ttk.Button(btns, text="清空", command=self.log.clear).pack(side="right")
        ttk.Button(btns, text="保存", command=self._save_log).pack(side="right", padx=4)
        self.files = FilesPage(paned, self.app, self.v_dir, self.log, self.detail,
                               self._log_cb, self._run_batch,
                               on_change=self._sync_actions)
        paned.add(self.files, weight=6)
        paned.add(right, weight=4)

    def _build_actions(self):
        bar = ttk.Frame(self.files_frame)
        bar.grid(row=0, column=0, sticky="we")
        ttk.Label(bar, text="筛选").pack(side="left")
        cb = ttk.Combobox(bar, textvariable=self._filter, values=FILTERS,
                          state="readonly", width=9)
        cb.pack(side="left", padx=(2, 8))
        cb.bind("<<ComboboxSelected>>", lambda _e: self._render())
        ttk.Label(bar, text="搜索").pack(side="left")
        ent = ttk.Entry(bar, textvariable=self._search, width=16)
        ent.pack(side="left", padx=(2, 8))
        self._search.trace_add("write", lambda *_a: self._render())
        # 勾选类留在左边（贴着表格），执行类靠右：两类动作不再混在一起
        self.btn_sel_all = ttk.Button(bar, text="全选/反选", command=self._toggle_select_all)
        self.btn_sel_all.pack(side="left", padx=(4, 2))
        self.btn_export = ttk.Button(bar, text="导出报告", command=self.export_report)
        self.btn_export.pack(side="right", padx=2)
        self.btn_rollback = ttk.Button(bar, text="备份全部回滚", command=self.rollback_all)
        self.btn_rollback.pack(side="right", padx=2)
        ttk.Separator(bar, orient="vertical").pack(side="right", fill="y", padx=10)
        self.btn_restore = ttk.Button(bar, text="还原选中", command=self.restore_selected)
        self.btn_restore.pack(side="right", padx=2)
        self.btn_apply = ttk.Button(bar, text="应用选中", command=self.apply_selected)
        self.btn_apply.pack(side="right", padx=2)
        self._action_buttons = [self.btn_sel_all, self.btn_apply, self.btn_restore,
                               self.btn_rollback, self.btn_export]
        # 进度条/结果文字平时不显示：空闲时它只是一条空凹槽，看着像个
        # 不明用途的控件（用户报的「右上角多出来的东西」就是它）。
        self.prog = ttk.Progressbar(bar, mode="determinate", maximum=100, length=120)
        self.lbl_prog = ttk.Label(bar, text="", foreground="#666666")
        self._prog_visible = False

    # ---- 进程看门狗 -----------------------------------------------------
    #: 兜底值；实际每轮都从「可调间隔」里读，改完立刻生效
    WATCH_MS = 2000

    @staticmethod
    def _watch_ms():
        from oseasy_toolkit.features.preferences import timing
        return timing.get_int("patch.watch_ms")

    def _watch_start(self):
        """启动进程状态轮询：驱动「进程」列与自动 Patch。"""
        self._watch_tick()

    def _watch_tick(self):
        self._watch_id = None
        if self._closing:
            return
        try:
            procs = procwatch.snapshot()
            self.files.tick(procs)
            self.memory.tick(procs)
            self._watch_err = 0
        except Exception as exc:                      # noqa: BLE001 - 看门狗不能把界面带崩
            self._watch_err += 1
            if self._watch_err <= 3:
                self.log.log("进程状态刷新失败：%s" % exc, "warn")
        if not self._closing:
            self._watch_id = self.after(self._watch_ms(), self._watch_tick)

    def _watch_stop(self):
        if self._watch_id is not None:
            try:
                self.after_cancel(self._watch_id)
            except Exception:                          # noqa: BLE001 - after 已失效无所谓
                pass
            self._watch_id = None

    def _build_tools(self):
        # 子页自己 add 进顶部那个 Notebook（内存页在 _build 里已建好并前置）
        tools = self.nb
        self.backup = BackupPage(tools, self.app, self.log, self.v_dir,
                                 self._prog_start, self._batch_error, self._run_batch)
        self.fake_screen = FakeScreenPage(tools, self.app, self.log,
                                          self._log_cb, self.v_dir)
        self.broadcast = BroadcastPage(tools, self.app, self.log, self.v_dir)
        self.ffmpeg_sdl = FfmpegSdlPage(tools, self.app, self.log, self.v_dir)

    def _guess_dir(self):
        found = OSPATHS.existing_install_dir()
        if found:
            return found
        # 探测不到时：Windows 上预填真实默认目录（C:\\Program Files (x86)\\Os-Easy\\...），
        # 免得空着让人填错；其它平台退回工作目录，保持「打开就能用」。
        if os.name == "nt":
            return OSPATHS.default_install_dir()
        return os.getcwd()

    def _browse(self):
        d = filedialog.askdirectory()
        if d:
            self.v_dir.set(d)

    def _open_dir(self):
        d = self.v_dir.get()
        if not os.path.isdir(d):
            self.log.log("目录不存在: %s" % d, "err")
            return
        try:
            if os.name == "nt":
                os.startfile(d)
            else:
                import subprocess
                subprocess.Popen(["xdg-open", d])
        except Exception as exc:
            self.log.log("打开目录失败: %s" % exc, "warn")

    def _log_cb(self, text, tag="info"):
        """工作线程写日志的统一入口（切回主线程）。"""
        self.app.bg.post(lambda: self.log.log(text, tag))

    def _save_log(self):
        path, err = save_text_dialog(self, self.log.dump(), "patch_log.txt")
        if err:
            self.log.log("保存失败: %s" % err, "err")
        elif path:
            self.log.log("日志已保存 %s" % path, "done")

    def _sync_paths(self, *_args):
        """安装目录变化时同步各子页默认路径（修掉此前路径不跟随的问题）。"""
        # 子页在 _build_tools 里建好；_build_dir 只登记 trace，不会在装配中途触发。
        # 退出密码已搬到「OsEasy 配置」页（它改的是配置，不是程序字节）。
        self.broadcast.sync_paths()
        self.ffmpeg_sdl.sync_paths()

    # ================= 报告与渲染 =================
    def refresh(self, sync=False):
        """重新检测状态（verify 带缓存，文件未变时几乎不耗磁盘）。

        R32：未命中缓存时要逐个目标读几十 MB 算 MD5，放主线程会让界面白屏一下，
        所以默认丢到后台线程；sync=True 保留同步语义，供 --dir 启动分支与
        自动化测试使用（那种场景没有人盯着界面）。
        """
        if self._closing:
            return
        d = self.v_dir.get()
        if not os.path.isdir(d):
            self.log.log("目录不存在: %s" % d, "err")
            self.lbl_summary.config(text="目录不存在", foreground="#b00020")
            return
        if sync:
            if self._refreshing:
                # 已经有一次异步检测在跑（页面构建时起的）：那份报告马上就会渲染，
                # 这里再同步跑一遍只会产生第二条「状态检测完成」（1.37.0）
                return
            try:
                self._apply_report(verify.report(d))
            except Exception as exc:
                self._refresh_error(exc)
            return
        if self._refreshing:
            # 已有一次检测在跑：只记一个待办，等它结束再补一次，不排队几十次
            self._refresh_pending = True
            return
        self._refreshing = True
        self._refreshing_dir = d
        self._set_refbusy(True)
        self.lbl_summary.config(text="正在检测状态…", foreground="#666666")
        self.app.bg.submit(lambda: verify.report(d),
                           on_done=self._refresh_done,
                           on_error=self._refresh_error)

    def _set_refbusy(self, busy):
        """检测期间禁用相关按钮，避免重复点（按钮本身也是防重入的一层）。"""
        state = "disabled" if busy else "normal"
        self._refbusy = bool(busy)
        for btn in [self.btn_check, self.btn_sel_all, self.btn_rollback, self.btn_export]:
            try:
                btn.configure(state=state)
            except tk.TclError:
                pass
        # 应用/还原要同时看"有没有勾选"和"是否正在检测"，交给 _sync_actions 决定
        self._sync_actions()

    def _refresh_done(self, rep):
        self._refreshing = False
        self._set_refbusy(False)
        _pending, self._refresh_pending = self._refresh_pending, False
        # 期间换过目录：这份结果已经过期，直接丢掉重跑。
        # 若照旧渲染，会先闪一屏"文件缺失"再纠正（启动时默认目录的那次检测最常撞上）。
        if not self._closing and self.v_dir.get() != self._refreshing_dir:
            self.refresh()
            return
        self._apply_report(rep)

        if _pending and not self._closing:
            # 检测进行中有人要求过刷新：补一次。原先只把标志清零、从不重跑，
            # 批量应用/还原后表格会停在应用前的状态（1.33.0）。
            self.refresh()

    def _refresh_error(self, exc):
        self._refreshing = False
        self._refresh_pending = False
        self._set_refbusy(False)
        self.lbl_summary.config(text="状态检测失败", foreground="#b00020")
        self.log.log("状态检测失败: %s" % exc, "err")

    def _apply_report(self, rep):
        """把一份体检报告渲染到界面（主线程调用）。"""
        self._report = rep
        self.files.build_rows(rep)
        self.files.render()
        stat = verify.summary(rep)
        self.lbl_summary.config(
            text="共 %d 项 · 可应用 %d · 已修改 %d · 文件缺失 %d · 异常 %d"
                 % (stat["total"], stat["apply"], stat["applied"],
                    stat["missing"], stat["bad"]),
            foreground="#666666")
        # 同样的结果不重复刷日志：启动时两次检测、或连点「检测状态」都会出现
        # 两行一模一样的「状态检测完成」，看着像出了两回事。
        stamp = "%d/%d/%d" % (stat["total"], stat["apply"], stat["applied"])
        if stamp != getattr(self, "_last_stat", None):
            self._last_stat = stamp
            self.log.log("状态检测完成：%d 项（可应用 %d）"
                         % (stat["total"], stat["apply"]), "info")
        self.memory.fill(rep)
        self.backup.refresh(silent=True)

    # ================= 批量执行（进度 + 汇总） =================
    def _prog_show(self, show=True):
        """进度条只在真跑批处理时出现，结束后收回，不留空槽。"""
        if show and not self._prog_visible:
            self.prog.pack(side="right", padx=(6, 0))
            self.lbl_prog.pack(side="right")
            self._prog_visible = True
        elif not show and self._prog_visible:
            self.prog.pack_forget()
            self.lbl_prog.pack_forget()
            self._prog_visible = False

    def _prog_start(self, text, total):
        self._prog_show(True)
        self.prog.configure(value=0, maximum=max(1, total))
        self.lbl_prog.config(text=text)
        self.log.log(text, "head")

    def _prog_finish(self, text):
        """批处理结束：显示最终结果，2.5 秒后把进度区整体收起。"""
        self._prog_show(True)
        self.lbl_prog.config(text=text)
        self._cancel_prog_hide()
        try:
            from oseasy_toolkit.features.preferences import timing
            self._prog_hide_id = self.after(
                timing.get_int("patch.progress_hide_ms"), self._prog_hide)
        except tk.TclError:
            self._prog_hide_id = None

    def _cancel_prog_hide(self):
        hid = getattr(self, "_prog_hide_id", None)
        if hid is not None:
            try:
                self.after_cancel(hid)
            except Exception:
                pass
            self._prog_hide_id = None

    def _prog_hide(self):
        self._prog_hide_id = None
        self.lbl_prog.config(text="")
        self._prog_show(False)

    def _prog_text(self, text):
        """进度条右侧的最终结果文字（内存补丁等子页结束时写）。"""
        self._prog_finish(text)

    def _batch_step(self, key, ok, msg, idx, total):
        self.prog.configure(value=idx + 1)
        self.lbl_prog.config(text="%d/%d" % (idx + 1, total))
        self.files.mark_row(key, state="已修改" if ok else "失败",
                            tag="done" if ok else "err")
        self.log.log("%s: %s %s" % (key, "OK" if ok else "FAIL", msg),
                     "done" if ok else "err")

    def _batch_done(self, results, title):
        ok_n = sum(1 for _k, ok, _m in results if ok)
        fail = [k for k, ok, _m in results if not ok]
        self.prog.configure(value=len(results), maximum=max(1, len(results)))
        self._prog_finish("完成 %d/%d" % (ok_n, len(results)))
        self.log.log("%s 完成：成功 %d，失败 %d%s"
                     % (title, ok_n, len(fail),
                        "（%s）" % ", ".join(fail) if fail else ""),
                     "done" if not fail else "warn")
        self.refresh()

    def _batch_error(self, exc):
        self._prog_finish("失败")
        self.log.log("执行异常: %s" % exc, "err")
        self.refresh()

    def _run_batch(self, items, title):
        total = len(items)
        self._prog_start("%s（%d 项）" % (title, total), total)

        def work():
            results = []
            for idx, (key, fn) in enumerate(items):
                try:
                    ok, msg = fn()
                except Exception as exc:
                    ok, msg = False, "%s: %s" % (type(exc).__name__, exc)
                results.append((key, ok, msg))
                self.app.bg.post(lambda k=key, o=ok, m=msg, i=idx:
                                 self._batch_step(k, o, m, i, total))
            return results
        self.app.bg.submit(work, on_done=lambda res: self._batch_done(res, title),
                           on_error=self._batch_error)

    # ================= 导出报告 =================
    def export_report(self):
        rep = self._report
        if rep is None:
            # 体检已改后台线程：无报告时不要在导出按钮里同步跑一遍（R32）
            self.log.log("状态检测尚未完成，请稍候再导出", "warn")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json", initialfile="patch_report.json",
            filetypes=[("JSON", "*.json"), ("Markdown", "*.md")])
        if not path:
            return
        try:
            report_export.write(path, self.v_dir.get(), self.rows, rep)
            self.log.log("报告已导出 %s" % path, "done")
        except Exception as exc:
            self.log.log("导出失败: %s" % exc, "err")

    def shutdown(self):
        """退出钩子（R36）：本页不持有长驻服务，只阻止后台结果再回写界面。"""
        self._closing = True
        self._refresh_pending = False
        self._watch_stop()
        self._cancel_prog_hide()
        if self._refreshing:
            self.log.log("退出时仍有状态检测在后台运行，结果将被丢弃", "warn")

    # ================= 文件方案页的公开路径（转发到 FilesPage） =================
    tree = property(lambda self: self.files.tree)
    rows = property(lambda self: self.files.rows)
    _filter = property(lambda self: self.files.filter_var)
    _search = property(lambda self: self.files.search_var)

    @property
    def selected(self):
        """已勾选的目标 key 集合（行状态在文件方案页里）。"""
        return self.files.selected

    @selected.setter
    def selected(self, value):
        self.files.selected = value

    def _render(self):
        """按筛选/搜索条件重画表格。"""
        return self.files.render()

    def _toggle_key(self, key):
        """切换单个目标的勾选状态。"""
        return self.files.toggle_key(key)

    def _toggle_current(self):
        """切换当前选中行的勾选状态。"""
        return self.files.toggle_current()

    def _select_all(self, on):
        """全选 / 全不选（受筛选影响；保留旧入口给脚本与测试）。"""
        return self.files.select_all(on)

    def _toggle_select_all(self):
        """全选/反选：可见行已全选则清空，否则全选（一个按钮承担原来的两个）。"""
        return self.files.toggle_all()

    def _select_applicable(self):
        """选中所有「未修改且无异常」的可应用目标。"""
        return self.files.select_applicable()

    def _apply_items(self, keys):
        """把勾选的 key 变成批量任务列表。"""
        return self.files.apply_items(keys)

    def apply_selected(self):
        """应用选中的文件方案。"""
        return self.files.apply_selected()

    def restore_selected(self):
        """从 .bak 还原选中的文件方案。"""
        return self.files.restore_selected()

    def rollback_all(self):
        """把目录下所有 .bak 全部回滚。"""
        return self.files.rollback_all()

    # ================= 内存 / 备份 / 密码 / 广播子页的公开路径 =================
    mem_tree = property(lambda self: self.memory.mem_tree)
    mem_selected = property(lambda self: self.memory.mem_selected)
    mem_auto = property(lambda self: self.memory.mem_auto)
    v_auto = property(lambda self: self.memory.v_auto)
    mem_applied = property(lambda self: self.memory._applied)
    lbl_mem = property(lambda self: self.memory.lbl_mem)
    bak_tree = property(lambda self: self.backup.bak_tree)
    lbl_bak = property(lambda self: self.backup.lbl_bak)
    lbl_hint = property(lambda self: self.files.lbl_hint)
    # 学生端密码（原「退出密码」）搬到「OsEasy 配置」页；这里保留旧路径转发，外部脚本按
    # app.patch.read_pw() / v_conf 访问仍然可用。
    password = property(lambda self: getattr(self.app, "oseasy_config", None)
                        and self.app.oseasy_config.core.password)
    v_conf = property(lambda self: self.password.v_conf)
    v_stu = property(lambda self: self.password.v_stu)
    v_bmp = property(lambda self: self.fake_screen.v_bmp)
    v_bin = property(lambda self: self.broadcast.v_bin)
    v_bout = property(lambda self: self.broadcast.v_bout)
    v_scheme = property(lambda self: self.broadcast.v_scheme)

    def _mem_fill(self):
        """按最近一次体检报告重填内存补丁表。"""
        return self.memory.fill(self._report)

    def _mem_select_all(self, on):
        """内存补丁表全选 / 全不选。"""
        return self.memory.select_all(on)

    def _mem_run(self, enable):
        """批量启用 / 还原勾选的内存补丁。"""
        return self.memory.run(enable)

    def _backup_refresh(self, silent=False):
        """刷新备份列表。"""
        return self.backup.refresh(silent=silent)

    def read_pw(self):
        """兼容旧调用：密码区已改成自动读取，这里等于强制刷新一次。"""
        pw = self.password
        return pw.load(silent=False) if pw is not None else None

    def set_pw(self):
        """兼容旧调用：密码区改成输入框 + 「确认修改」，这里应用输入框里的值。"""
        pw = self.password
        return pw.apply_pw() if pw is not None else None

    def _bc_apply(self):
        """对 MultiClient.exe 应用广播窗口化方案。"""
        return self.broadcast.apply()

    def _bc_dry(self):
        """只校验广播窗口化方案，不写文件。"""
        return self.broadcast.dry()

    def _bc_revert(self):
        """与原始样本对比，校验回滚。"""
        return self.broadcast.revert()

    # ---- ffmpeg 整窗刷补丁：属性/方法照 broadcast 的样式转发 ----
    v_ffbin = property(lambda self: self.ffmpeg_sdl.v_bin)
    v_ffout = property(lambda self: self.ffmpeg_sdl.v_bout)

    def _ff_apply(self):
        """给 ffmpeg.exe 打 SDL_UpdateRect 整窗刷补丁。"""
        return self.ffmpeg_sdl.apply()

    def _ff_dry(self):
        """只校验 ffmpeg 的补丁站点，不写文件。"""
        return self.ffmpeg_sdl.dry()

    def _ff_revert(self):
        """与原始 ffmpeg.exe 对比，校验回滚。"""
        return self.ffmpeg_sdl.revert()
