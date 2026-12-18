# -*- coding: utf-8 -*-
"""9030 / 8045 共用的三栏 UDP 页基类（UdpBatchTab）。"""
from __future__ import annotations

import json
import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.core import net as NET
from oseasy_toolkit.app.gui.dialog.scan import ScanDialog
from oseasy_toolkit.app.gui.common.widgets import CommandTable, FormBuilder, LogPanel


class UdpBatchTab(ttk.Frame):
    """9030 / 8045 共用的三栏 UDP 页（R54）。

    三栏：左「目标/批量 + 并发 + 命令表」、中「[子类额外区] 参数 → 报文正文 → 大小」、
    右「发送报文 → 日志」。

    构造参数：
      port        目标 UDP 端口（9030 / 8045）
      catalog     命令目录模块（COMMANDS / get()）
      payload_api 报文三件套模块（build_payload / serialize / check_payload / send_one / send_many）
      kind_label  文案里的端口标识（"9030" / "8045"）

    子类只实现差异 UI 钩子（默认均为空）：
      _build_center_extra(mid, row) -> 占用的行数（9030 的「预设组合」区域）
      _build_preset_area(parent)    -> 发送区下方的额外按钮（8045 的探针按钮）
    """

    def __init__(self, parent, app, port, catalog, payload_api, kind_label):
        # 内边距由基类统一给（原来是各页签自己写的 padding=4）
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self.port = int(port)
        self.catalog = catalog
        self.api = payload_api
        self.kind_label = str(kind_label)
        self.timeout = 1.5
        self.scan_mode = "udp%s" % self.kind_label
        self.current = None
        self.form = None
        self._batch_t0 = None
        self._build()

    # ================= 构建 =================
    def _build(self):
        # 目标与批量合并成一个输入框：单发取第一个目标，批量发全部。
        # v_batch / v_host 都指向同一个变量，保持旧代码与 gui_smoke 里的引用可用。
        self.v_target = tk.StringVar(value="127.0.0.1")
        self.v_batch = self.v_target
        self.v_host = self.v_target
        self.v_workers = tk.StringVar(value="16")
        # 授权是全局姿态：9030 命令页与远程控制页共用同一个变量（1.29.1）
        from oseasy_toolkit.app.gui.pages.shared import auth_var
        self.v_auth = auth_var(self.app)
        self.v_want = tk.BooleanVar(value=True)

        left = ttk.Frame(self)
        # sticky="nsew"（原来是 "nsw"）：左栏现在按列权重拿宽度，而不是被命令表
        # 的写死列宽撑开。窄了以后表头两列还能用横向滚动看全（1.41.0）。
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        ttk.Label(left, text="目标/批量").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=2)
        self.e_target = ttk.Entry(left, textvariable=self.v_target, width=24)
        self.e_target.grid(row=0, column=1, sticky="we", pady=2)
        ttk.Button(left, text="扫描局域网…", command=self.scan_lan).grid(
            row=0, column=2, sticky="w", padx=(4, 0))

        ttk.Label(left, text="批量并发").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=2)
        self.e_workers = ttk.Entry(left, textvariable=self.v_workers, width=6)
        self.e_workers.grid(row=1, column=1, sticky="w", pady=2)
        # 授权是全局姿态（与「远程控制」页共用同一个变量）：标题里写清楚，
        # 免得用户以为只是本页的开关
        ttk.Checkbutton(left, text="已获授权（全局）", variable=self.v_auth).grid(
            row=1, column=2, sticky="w", padx=(4, 0))

        self.lbl_batch = ttk.Label(left, text="", foreground="#666666")
        self.lbl_batch.grid(row=2, column=0, columnspan=3, sticky="w")
        self.table = CommandTable(
            left, [(c["type"], c["desc"], c["risk"]) for c in self.catalog.COMMANDS],
            on_select=self._select_cmd)
        self.table.grid(row=3, column=0, columnspan=3, sticky="nsew", pady=4)
        left.rowconfigure(3, weight=1)
        left.columnconfigure(1, weight=1)
        self.v_target.trace_add("write", lambda *_a: self._update_batch_hint())

        mid = ttk.Frame(self)
        mid.grid(row=0, column=1, sticky="nsew", padx=(0, 6))
        mid.columnconfigure(0, weight=1)
        form_row = self._build_center_extra(mid, 0) or 0

        self.form_holder = ttk.LabelFrame(mid, text="参数", padding=6)
        # sticky 带 n/s：多余高度只给参数框（上面的预设组合保持自然高度，
        # 否则它也会被拉高、出现一大片空白）
        self.form_holder.grid(row=form_row, column=0, sticky="nsew",
                              pady=(6, 0) if form_row else 0)

        body_box = ttk.LabelFrame(mid, text="报文正文", padding=4)
        body_box.grid(row=form_row + 1, column=0, sticky="nsew", pady=(6, 0))
        body_box.columnconfigure(0, weight=1)
        self.form_box = body_box
        # 多余高度给「参数」（展开报文正文时才转给正文）：原来固定给正文框，
        # 收起状态下中间列下半截是一片空白（1.41.0）
        mid.rowconfigure(form_row, weight=1)
        # 报文 JSON 平时没人手改，却占掉中间一大块；默认收起，
        # 需要看/改原文时再展开（1.37.0）
        self.v_body_open = tk.BooleanVar(value=False)
        self.btn_body = ttk.Checkbutton(
            body_box, text="高级：查看/编辑报文正文",
            variable=self.v_body_open, command=self._toggle_body)
        self.btn_body.grid(row=0, column=0, sticky="w")
        self.preview = tk.Text(body_box, height=10, wrap="word", font=("Consolas", 9))
        self.preview.grid(row=1, column=0, sticky="nsew")
        self.preview.grid_remove()
        # 9030 页历史上叫 v_preview（gui_smoke 依赖），两个名字指向同一个控件
        self.v_preview = self.preview
        self.lbl_size = ttk.Label(mid, text="", foreground="#666666")
        self.lbl_size.grid(row=form_row + 2, column=0, sticky="w", pady=(2, 0))

        right = ttk.Frame(self)
        right.grid(row=0, column=2, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(1, weight=1)

        send_box = ttk.LabelFrame(right, text="发送报文", padding=4)
        send_box.grid(row=0, column=0, sticky="we")
        line1 = ttk.Frame(send_box)
        line1.pack(fill="x")
        ttk.Button(line1, text="发送", command=self.send_current).pack(side="left")
        ttk.Button(line1, text="发送到批量", command=self.send_batch).pack(side="left", padx=4)
        ttk.Checkbutton(line1, text="等待回包", variable=self.v_want).pack(side="left", padx=6)
        self._build_preset_area(send_box)

        log_box = ttk.LabelFrame(right, text="日志", padding=4)
        log_box.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        log_box.rowconfigure(0, weight=1)
        log_box.columnconfigure(0, weight=1)
        self.log = LogPanel(log_box, height=18)
        self.log.grid(row=0, column=0, sticky="nsew")
        ttk.Button(log_box, text="清空", command=self.log.clear).grid(
            row=1, column=0, sticky="e", pady=(2, 0))

        self.rowconfigure(0, weight=1)
        # 中列是干活的地方（预设组合 + 参数 + 报文正文）。原来只有中/右两列各
        # weight=1，而实际宽度由内容请求宽度决定：17 行命令表把左列顶宽，中列
        # 就只剩一条（参数说明被反复折行）。现在中列拿最大权重。
        # 三列必须放在同一个 uniform 组：否则切换命令时中列表单的请求宽度会变，
        # grid 会按 2:3:2 重新分配整页宽度，中列就在每次勾选时左右跳（1.46.2）。
        self.columnconfigure(0, weight=2, uniform="udp")
        self.columnconfigure(1, weight=3, uniform="udp")
        self.columnconfigure(2, weight=2, uniform="udp")
        self._select_cmd(self.catalog.COMMANDS[0]["type"])
        self._update_batch_hint()

    # ---- 子类差异钩子 --------------------------------------------------
    def _build_center_extra(self, mid, row):
        """中间栏顶部额外区域；返回占用的行数（默认 0）。"""
        return 0

    def _build_preset_area(self, parent):
        """发送区下方的额外按钮行（默认无）。"""
        return None

    # ---- 目标解析 ------------------------------------------------------
    def _targets(self):
        """解析「目标/批量」输入框里的全部目标。"""
        return NET.parse_targets(self.v_target.get().strip())

    def _batch_targets(self):
        return self._targets()

    def _batch_workers(self):
        try:
            return max(1, min(128, int(self.v_workers.get())))
        except (AttributeError, ValueError):
            return 16

    def _update_batch_hint(self):
        try:
            targets = self._batch_targets()
            if len(targets) <= 1:
                text = "将发送到 1 个目标（单发）"
            else:
                text = "共 %d 个目标：单发只发第一个，批量全发，并发 %d" % (
                    len(targets), self._batch_workers())
            if any(":" in t for t in targets):
                text += "（只填主机/IP，端口固定 %d）" % self.port
            self.lbl_batch.config(text=text)
        except Exception as exc:
            self.lbl_batch.config(text="目标解析失败: %s" % exc)

    def _first_target(self, who):
        """单发/探针取第一个目标；多个目标时提示改用批量。"""
        try:
            targets = self._targets()
        except Exception as exc:
            self.log.log("目标解析失败: %s" % exc, "err")
            return None
        if not targets:
            self.log.log("请先填写目标 IP", "err")
            return None
        if len(targets) > 1:
            self.log.log("已填 %d 个目标，%s只针对第一个 %s（全部发送请用「发送到批量」）" % (
                len(targets), who, targets[0]), "warn")
        return targets[0]

    def scan_lan(self):
        def use(hosts):
            if not hosts:
                return
            self.v_target.set(", ".join(hosts))
            self.log.log("扫描选中 %d 台，已填入「目标/批量」" % len(hosts), "done")
        ScanDialog(self.winfo_toplevel(), use,
                   title="扫描局域网 → %s 批量" % self.kind_label,
                   defaults={"mode": self.scan_mode})

    # ---- 命令选择与预览 ------------------------------------------------
    def _select_cmd(self, type_name):
        """按命令目录重建参数表单（C2：字段按 type 渲染，兼容旧四元组）。"""
        cmd = self.catalog.get(type_name) or self.catalog.COMMANDS[0]
        for w in self.form_holder.winfo_children():
            w.destroy()
        self.form = FormBuilder(self.form_holder, cmd.get("fields") or [])
        self.form.pack(fill="x")
        # 目录里的注意项（实测结论/身份/副作用）随命令展示；早期只写目录不渲染。
        if cmd.get("warn"):
            ttk.Label(self.form_holder, text="注意: " + cmd["warn"],
                      foreground="#b26a00", wraplength=400,
                      justify="left").pack(fill="x", pady=(6, 0))
        # 「触发条件 / 发送方」跟着命令走：用这条命令之前先知道谁会发它。
        # 发送方一行一个 —— 拼成一句会被窄面板折行拆断 exe 名（试过，很难看）。
        if cmd.get("trigger"):
            ttk.Label(self.form_holder, text="触发: " + cmd["trigger"],
                      foreground="#666666", wraplength=400,
                      justify="left").pack(fill="x", pady=(6, 0))
        if cmd.get("senders"):
            ttk.Label(self.form_holder, text="发送方:",
                      foreground="#666666").pack(anchor="w", pady=(2, 0))
            for who in cmd["senders"]:
                ttk.Label(self.form_holder, text="   · " + who,
                          foreground="#666666").pack(anchor="w")
        self.current = cmd
        for var in self.form.vars.values():
            var.trace_add("write", lambda *_a: self._refresh_preview())
        self._refresh_preview()

    def _select(self, type_name):
        """旧名保留：8045 页与外部脚本曾用 _select。"""
        self._select_cmd(type_name)

    def _current_obj(self):
        if self.form is None:
            raise ValueError("未选择命令")
        return self.api.build_payload(self.current, self.form.get())

    def _toggle_body(self):
        """报文正文展开/收起：收起时让出中间区域，参数区仍完整可见。"""
        parent = self.form_box.master
        if self.v_body_open.get():
            self.preview.grid()
            self.form_box.rowconfigure(1, weight=1)
            parent.rowconfigure(int(self.form_box.grid_info()["row"]),
                                weight=0)
        else:
            self.preview.grid_remove()
            self.form_box.rowconfigure(1, weight=0)
            parent.rowconfigure(int(self.form_box.grid_info()["row"]) - 1,
                                weight=1)

    def _refresh_preview(self):
        try:
            obj = self._current_obj()
            self.preview.delete("1.0", "end")
            self.preview.insert("1.0", json.dumps(obj, ensure_ascii=False, indent=2))
            ok, size, msg = self.api.check_payload(obj)
            # 上限来自 core/limits.py（api 模块用别名转出）；取不到时只显示字节数，
            # 不再像旧代码那样退化成 "N / 0 字节" 这种自相矛盾的提示。
            limit = getattr(self.api, "MAX_PAYLOAD", None)
            head = ("%d / %d 字节" % (size, limit)) if limit else ("%d 字节" % size)
            self.lbl_size.config(text="报文大小：%s %s" % (head, "" if ok else msg),
                                 foreground="#1e7b34" if ok else "#b00020")
        except Exception as exc:
            self.lbl_size.config(text=str(exc), foreground="#b00020")

    def _preview(self):
        """旧名保留：8045 页外部引用。"""
        self._refresh_preview()

    # ---- 发送 ----------------------------------------------------------
    def _guard(self, risk):
        if risk in ("高", "极高") and not self.v_auth.get():
            self.log.log("高危命令需勾选「已获授权」", "err")
            return False
        return True

    def _want_reply(self):
        return bool(self.v_want.get()) and bool(self.current.get("replies"))

    def _do_send(self, host):
        obj = self._current_obj()
        ok, _size, msg = self.api.check_payload(obj)
        if not ok:
            self.log.log(msg, "err")
            return
        want = self._want_reply()
        label = self.current["type"]

        # 网络 I/O 一律放到后台线程：绝不在 Tk 主线程里等超时（否则界面会假死）
        def work():
            return self.api.send_one(host, self.port, obj, timeout=self.timeout,
                                     want_reply=want, drain=False)

        def done(res):
            if res["error"]:
                self.log.log("%s: %s" % (host, res["error"]), "err")
                return
            self.log.log("→ %s %s (%d B)" % (host, label, res["bytes"]), "done")
            for rep in res["replies"]:
                self.log.log("   ← %s %r" % (rep["from"], rep["text"]), "info")
            if want and not res["replies"]:
                self.log.log("   ← %s 无回包（超时）" % host, "warn")

        self.app.bg.submit(work, on_done=done,
                           on_error=lambda exc: self.log.log("发送失败: %s" % exc, "err"))

    def _remote_argv(self, hosts):
        """把当前表单翻译成 CLI：9030 → mmpc，8045 → liss（1.32.0）。"""
        cli = "mmpc" if int(self.port) == 9030 else "liss"
        argv = [cli]
        if len(hosts) == 1:
            argv += ["--host", hosts[0]]
        else:
            argv += ["--targets", ",".join(hosts)]
        try:
            obj = self._current_obj()
        except Exception:
            obj = dict((k, v) for k, v in (self.current.get("fields") or {}))
        argv += ["--type", str(obj.get("type") or self.current.get("type") or "")]
        fields = dict((k, v) for k, v in obj.items()
                      if k != "type" and v is not None and str(v) != "")
        if fields:
            argv += ["--json", json.dumps(fields, ensure_ascii=False)]
        if self._want_reply():
            argv += ["--reply"]
        if len(hosts) > 1:
            argv += ["--workers", str(self._batch_workers())]
        return argv

    def send_current(self):
        if not self._guard(self.current.get("risk")):
            return
        host = self._first_target("单发")
        if host is None:
            return
        if self.app.run_remote(self._remote_argv([host]), on_log=self.log.log,
                               label="%s → %s" % (self.current.get("type"), host)):
            return
        self._do_send(host)

    def send(self):
        """旧名保留：8045 页用「发送」。"""
        self.send_current()

    def send_batch(self):
        if not self._guard(self.current.get("risk")):
            return
        try:
            obj = self._current_obj()
        except Exception as exc:
            self.log.log(str(exc), "err")
            return
        targets = self._batch_targets()
        if not targets:
            self.log.log("没有目标", "err")
            return
        want = self._want_reply()
        workers = self._batch_workers()
        if self.app.run_remote(self._remote_argv(targets), on_log=self.log.log,
                               label="批量 %s → %d 台" % (self.current.get("type"),
                                                         len(targets))):
            return
        self._batch_t0 = time.time()
        self.log.log("批量发送：%d 个目标，并发 %d" % (len(targets), workers), "info")

        def work():
            # 两个服务的 send_many 都接受关键字参数（9030 的 obj 在第 2 位、8045 在第 3 位）
            return self.api.send_many(targets=targets, obj=obj, port=self.port,
                                      timeout=self.timeout, want_reply=want,
                                      workers=workers, drain=False)
        self.app.bg.submit(
            work,
            on_done=lambda rows: self._after_batch(rows, want),
            on_error=lambda exc: self.log.log("批量发送失败: %s" % exc, "err"))

    def _after_batch(self, rows, want):
        ok = fail = replies = 0
        for host, res in rows:
            if res["error"]:
                fail += 1
                self.log.log("→ %s 失败: %s" % (host, res["error"]), "err")
                continue
            ok += 1
            self.log.log("→ %s %s (%d B)" % (host, self.current["type"], res["bytes"]), "done")
            for rep in res["replies"]:
                replies += 1
                self.log.log("   ← %s %r" % (rep["from"], rep["text"]), "info")
            if want and not res["replies"]:
                self.log.log("   ← %s 无回包（超时）" % host, "warn")
        cost = ""
        if getattr(self, "_batch_t0", None):
            cost = "，耗时 %.1f s" % (time.time() - self._batch_t0)
            self._batch_t0 = None
        self.log.log("批量完成: %d 个目标，成功 %d，失败 %d，回包 %d%s" % (
            len(rows), ok, fail, replies, cost), "done" if not fail else "warn")

    def shutdown(self):
        """退出钩子（R36）：本页只有一次性发送任务，没有长驻服务/线程。"""
        return None

