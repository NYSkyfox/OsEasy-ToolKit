# -*- coding: utf-8 -*-
"""「其他」页：广播画面直连 + 本机 IP 配置。

页面分两块：上面「广播画面直连」占满主区域（可自动监听并拉起播放器），
下面「本机 IP」压成紧凑几行（座位号→IP→掩码/网关/DNS，改 IP 用）。右侧日志纵贯两行。

广播那块自己做「加组播 → 重组 H.264 分片」，之后有两种交法（见 SCHEME_*）：
「直连」把整帧裸 H.264 直接喂给解码器（默认，路径接近官方 ScreenRender.exe）；
「TS」再封成 MPEG-TS 走本地 HTTP（兼容外部播放器）。播放交给 ffmpeg
（优先学生端自带的那份）。键盘鼠标被锁、桌面被切发生在 MultiClient 侧，与本页无关。
"""
from __future__ import annotations

import os
import threading
import time
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.picker import TeacherIpPicker
from oseasy_toolkit.app.gui.common.interval import IntervalField
from oseasy_toolkit.app.gui.common.widgets import LogPanel, save_text_dialog
from oseasy_toolkit.app.gui import cast_window as CASTWIN
from oseasy_toolkit.domain import netplan as NETPLAN
from oseasy_toolkit.features.screencast import live as LIVECAST
from oseasy_toolkit.features.screencast import player as PLAYER
from oseasy_toolkit.features.screencast import view as CASTVIEW
from oseasy_toolkit.features.screencast import watchdog as WATCHDOG
from oseasy_toolkit.features.home import status as HOME_STATUS
from oseasy_toolkit.features.patch import ffmpeg_sdl as FFPATCH
from oseasy_toolkit.app.gui.common.collapse import CollapsibleNotes
from oseasy_toolkit.app.gui.common import notice as NOTICE
from oseasy_toolkit.app.gui.common.visibility import is_shown
from oseasy_toolkit.platform.win import netcfg as NETCFG

#: 底部预览区在「还没收到广播流」时显示的话
CAST_IDLE_TEXT = "老师好像还没有启动屏幕广播呢，先去干会儿别的吧"

# 画面停多久算「广播结束」（秒）——兜底值，实际取「间隔设置」里的 cast.stall_s

from oseasy_toolkit.app.gui.pages.other.common import *  # noqa: F401,F403
from oseasy_toolkit.app.gui.pages.other.common import _brief, _cast_timing, _exe_hint  # noqa: F401


class CastMixin(object):
    """广播画面直连：收流方案、播放器、自动监听、指标。"""

    def _build_cast(self, parent):
        cast = ttk.LabelFrame(parent, text="广播画面直连（不走 ScreenRender）", padding=6)
        cast.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        cast.columnconfigure(0, weight=1)

        # 三个方案平铺在顶部，三选一（顺序按「原生窗口 → 自绘窗口 → VLC」）
        # 两层选择：第一行「收流方案」（二选一，决定怎么把帧交给解码器），
        # 第二行「画面样式」（三个单选）。分两行是因为下拉 + 三个单选放一行会超出右边界
        # （VLC 那个单选被挤出可视区，看着像没做）。
        plan = ttk.Frame(cast)
        plan.grid(row=0, column=0, sticky="we")
        scheme_line = ttk.Frame(plan)
        scheme_line.pack(fill="x")
        ttk.Label(scheme_line, text="收流方案").pack(side="left")
        self.v_cast_scheme = tk.StringVar(value=SCHEME_LABELS[SCHEME_DIRECT])
        self.cb_cast_scheme = ttk.Combobox(
            scheme_line, textvariable=self.v_cast_scheme, state="readonly", width=34,
            values=(SCHEME_LABELS[SCHEME_DIRECT], SCHEME_LABELS[SCHEME_TS]))
        self.cb_cast_scheme.pack(side="left", padx=(4, 10))
        self.cb_cast_scheme.bind("<<ComboboxSelected>>",
                                 lambda _e: self._cast_scheme_changed())
        self.lbl_cast_scheme = ttk.Label(
            scheme_line, text="整帧直接进解码器：不封 TS、不起 HTTP", foreground="#666666")
        self.lbl_cast_scheme.pack(side="left")

        kind_line = ttk.Frame(plan)
        kind_line.pack(fill="x", pady=(4, 0))
        ttk.Label(kind_line, text="画面样式").pack(side="left")
        self.v_cast_kind = tk.StringVar(value=PLAYER.KIND_WINDOW)
        self.rb_cast_kind = {}
        for kind in (PLAYER.KIND_FFMPEG, PLAYER.KIND_WINDOW, PLAYER.KIND_VLC):
            rb = ttk.Radiobutton(kind_line, text=PLAYER.label_of(kind), value=kind,
                                 variable=self.v_cast_kind,
                                 command=self._cast_kind_changed)
            rb.pack(side="left", padx=(10, 0))
            self.rb_cast_kind[kind] = rb
        # 默认是新方案（直连）：VLC 收不了裸流 stdin，先把这个单选禁掉
        self.rb_cast_kind[PLAYER.KIND_VLC].configure(state="disabled")
        self.lbl_cast_tip = ttk.Label(cast, text=KIND_TIPS[PLAYER.KIND_WINDOW],
                                      foreground="#666666", wraplength=660)
        self.lbl_cast_tip.grid(row=1, column=0, sticky="w", pady=(4, 0))

        self.picker = TeacherIpPicker(cast, self.app, on_log=self._log,
                                      on_change=self._teacher_changed)
        self.picker.grid(row=2, column=0, sticky="we")
        # 对外以 v_cast_teacher 暴露，与 picker 共用同一个变量
        self.v_cast_teacher = self.picker.v_ip

        line = ttk.Frame(cast)
        line.grid(row=3, column=0, sticky="we", pady=(6, 0))
        ttk.Label(line, text="组播组").pack(side="left")
        self.v_cast_group = tk.StringVar(value="")
        ttk.Entry(line, textvariable=self.v_cast_group, width=16).pack(side="left", padx=(4, 0))
        self.lbl_cast_group = ttk.Label(line, text="（留空按 229.1.x.y 推）",
                                        foreground="#666666")
        self.lbl_cast_group.pack(side="left", padx=(6, 0))
        ttk.Label(line, text="UDP").pack(side="left", padx=(12, 0))
        self.v_cast_udp = tk.StringVar(value=str(LIVECAST.DEFAULT_UDP_PORT))
        ttk.Entry(line, textvariable=self.v_cast_udp, width=7).pack(side="left", padx=(4, 0))
        ttk.Label(line, text="HTTP").pack(side="left", padx=(8, 0))
        self.v_cast_http = tk.StringVar(value=str(LIVECAST.DEFAULT_HTTP_PORT))
        ttk.Entry(line, textvariable=self.v_cast_http, width=7).pack(side="left", padx=(4, 0))

        ops = ttk.Frame(cast)
        ops.grid(row=4, column=0, sticky="we", pady=(8, 0))
        self.btn_cast_start = ttk.Button(ops, text="开始收流", command=self._cast_start)
        self.btn_cast_start.pack(side="left")
        self.btn_cast_stop = ttk.Button(ops, text="停止", command=self._cast_stop,
                                        state="disabled")
        self.btn_cast_stop.pack(side="left", padx=4)
        ttk.Button(ops, text="复制地址", command=self._cast_copy).pack(side="left", padx=(0, 12))
        # 默认不勾：勾上就等于「全自动」（立刻开始收流，有画面就开窗），
        # 不勾则保持手动——不会在启动时悄悄占端口。
        self.v_cast_auto = tk.BooleanVar(value=False)
        ttk.Checkbutton(ops, text="自动监听（全局：发现广播先问你）",
                        command=self._auto_toggled,
                        variable=self.v_cast_auto).pack(side="left")

        # 自动监听自己的两个间隔：单独一行，免得和上面那排按钮抢宽度被挤出可视区
        tune = ttk.Frame(cast)
        tune.grid(row=5, column=0, sticky="we", pady=(4, 0))
        ttk.Label(tune, text="轮询间隔", foreground="#666666").pack(side="left")
        IntervalField(tune, "cast.watch_s", label="", width=5,
                      on_error=lambda m: self._log(m, "warn")).pack(side="left", padx=(4, 12))
        ttk.Label(tune, text="画面停多久算结束", foreground="#666666").pack(side="left")
        IntervalField(tune, "cast.stall_s", label="", width=5,
                      on_error=lambda m: self._log(m, "warn")).pack(side="left", padx=(4, 0))

        prow = ttk.Frame(cast)
        prow.grid(row=6, column=0, sticky="we", pady=(6, 0))
        ttk.Label(prow, text="播放器").pack(side="left")
        self.v_cast_ffmpeg = tk.StringVar(value="")
        self.e_cast_ffmpeg = ttk.Entry(prow, textvariable=self.v_cast_ffmpeg)
        self.e_cast_ffmpeg.pack(side="left", padx=(4, 0), fill="x", expand=True)
        ttk.Button(prow, text="浏览", command=self._cast_browse_ffmpeg).pack(side="left", padx=4)
        self.lbl_cast_player = ttk.Label(prow, text="", foreground="#666666")
        self.lbl_cast_player.pack(side="left", padx=(6, 0))

        self.v_cast_status = tk.StringVar(value="状态：未启动")
        ttk.Label(cast, textvariable=self.v_cast_status, justify="left").grid(
            row=7, column=0, sticky="w", pady=(8, 0))

        notes = (
            "两条收流方案：新方案「直连」= 加组播 → 重组分片 → 整帧 H.264 直接进解码器"
            "（不封 TS、不起 HTTP，路径与官方 ScreenRender 一致，延迟最低）；",
            "现有方案「TS」= 再封成 MPEG-TS，在 http://127.0.0.1:HTTP端口/live.ts 出一路直播"
            "（外部播放器 PotPlayer 等要用这个）；",
            "不需要 ScreenRender.exe 参与（它坏了也能看）。视频组 229.1.x.y:7778，teacher 心跳 229.9.x.y:7771。",
            "画面方案选「自带窗口」时窗口可自由拉伸：画面等比居中，多出来的地方补黑边。",
            "只解决「画面」——键鼠被锁、桌面被切发生在 MultiClient 侧，与本功能无关。",
        )
        # 说明默认收起：这五条常驻会吃掉 200 多像素，只在第一次用时有用
        self.help = CollapsibleNotes(
            cast, "说明：两条收流方案怎么选、延迟差异、组播地址", notes,
            wraplength=660)
        self.help.grid(row=8, column=0, sticky="we", pady=(6, 0))
        # 剩余空间做成实时状态卡片（免得留一大片空白）
        live = ttk.LabelFrame(cast, text="运行状态", padding=8)
        live.grid(row=9, column=0, sticky="nsew", pady=(8, 0))
        self.v_m_res = tk.StringVar(value="分辨率：—")
        self.v_m_fps = tk.StringVar(value="帧率：—")
        self.v_m_count = tk.StringVar(value="累计：0 帧 / 0 包")
        self.v_m_player = tk.StringVar(value="播放器：未启动")
        for col, var in enumerate((self.v_m_res, self.v_m_fps)):
            ttk.Label(live, textvariable=var, font=("", 11)).grid(
                row=0, column=col, sticky="w", padx=(0, 24), pady=2)
        for col, var in enumerate((self.v_m_count, self.v_m_player)):
            ttk.Label(live, textvariable=var).grid(row=1, column=col, sticky="w",
                                                  padx=(0, 24), pady=2)
        # 底部实时预览：有广播流时显示画面；没有流时显示一句提示
        self.cast_preview = CASTWIN.CastPreview(live, on_log=self._log)
        self.cast_preview.grid(row=2, column=0, columnspan=2, sticky="nsew",
                               pady=(8, 0))
        self.cast_preview.set_placeholder(CAST_IDLE_TEXT)
        live.rowconfigure(2, weight=1)
        live.columnconfigure(0, weight=1)
        live.columnconfigure(1, weight=1)
        cast.rowconfigure(9, weight=1)
        return cast

    def _refresh_player_hint(self):
        kind = self._cast_kind()
        exe, source = self._resolve_player()
        if exe:
            label = {"bundled": "学生端自带", "path": "系统 PATH",
                     "explicit": "手工指定"}.get(source, "")
            self.lbl_cast_player.config(text="已找到：%s（%s）"
                                             % (os.path.basename(exe), label))
        else:
            self.lbl_cast_player.config(
                text="没找到 %s，可手工指定" % _exe_hint(kind))
    def _teacher_changed(self):
        ip = self.picker.get()
        if not ip:
            self._watch_cfg_cache = None
            self.lbl_cast_group.config(text="（留空按 229.1.x.y 推）", foreground="#666666")
            return
        try:
            group = LIVECAST.group_for_teacher(ip, self.v_cast_group.get().strip() or None)
        except ValueError as exc:
            self.lbl_cast_group.config(text=str(exc), foreground="#b00020")
            return
        self.lbl_cast_group.config(text="→ %s:%s" % (group, self.v_cast_udp.get().strip() or
                                                   LIVECAST.DEFAULT_UDP_PORT),
                                   foreground="#1e7b34")
        # 给探测器一份配置快照：watchdog 线程只读它，绝不在后台线程碰 Tk 变量
        try:
            self._watch_cfg_cache = {
                "teacher": ip, "group": group,
                "udp": int(str(self.v_cast_udp.get()).strip()
                           or LIVECAST.DEFAULT_UDP_PORT),
                "local": "", "join_group": True}
        except (TypeError, ValueError):
            self._watch_cfg_cache = None
        # 一直等在等 IP 的「自动监听」：拿到就武装全局探测器
        if self._auto_pending and self.v_cast_auto.get():
            self._auto_pending = False
            self.after(200, self._arm_if_enabled)
    def _cast_options(self):
        teacher = self.picker.get() or self.v_cast_teacher.get().strip()
        if not teacher:
            raise ValueError("先填教师机 IP（或点「自动获取」）")
        group = LIVECAST.group_for_teacher(teacher, self.v_cast_group.get().strip() or None)
        try:
            udp = int(str(self.v_cast_udp.get()).strip() or LIVECAST.DEFAULT_UDP_PORT)
            http = int(str(self.v_cast_http.get()).strip() or LIVECAST.DEFAULT_HTTP_PORT)
        except (TypeError, ValueError):
            raise ValueError("端口要填整数")
        for name, port in (("UDP", udp), ("HTTP", http)):
            if not 0 < port < 65536:
                raise ValueError("%s 端口超出范围：%d" % (name, port))
        if udp == http:
            raise ValueError("UDP 与 HTTP 端口不能相同")
        return teacher, group, udp, http
    def _cast_kind(self):
        """当前选中的画面方案（三个单选里存的就是代号）。"""
        kind = self.v_cast_kind.get()
        return kind if kind in PLAYER.KINDS else PLAYER.KIND_WINDOW
    def _resolve_player(self):
        """按播放方式找可执行文件。返回 (路径, 来源)。"""
        kind = self._cast_kind()
        explicit = self.v_cast_ffmpeg.get().strip()
        if kind == PLAYER.KIND_WINDOW and explicit and "ffmpeg" not in os.path.basename(
                explicit).lower():
            # 自带窗口要的是「解码器」不是播放器：别把 vlc.exe 当 ffmpeg 用
            return PLAYER.find_exe(kind)
        return PLAYER.find_exe(kind, explicit=explicit)
    def _resolve_ffmpeg(self):
        return PLAYER.find_ffmpeg(explicit=self.v_cast_ffmpeg.get())
    def _cast_scheme(self):
        """当前收流方案：下拉里存的是中文标签，这里翻回代号。"""
        text = (self.v_cast_scheme.get() or "").strip()
        for code, label in SCHEME_LABELS.items():
            if text == label:
                return code
        return SCHEME_DIRECT
    def _cast_scheme_changed(self):
        """切换收流方案：直连下 VLC 无法用 stdin 收裸流，直接禁掉那一个单选。"""
        scheme = self._cast_scheme()
        direct = scheme == SCHEME_DIRECT
        vlc = self.rb_cast_kind.get(PLAYER.KIND_VLC)
        if vlc is not None:
            vlc.configure(state="disabled" if direct else "normal")
        if direct and self._cast_kind() == PLAYER.KIND_VLC:
            self.v_cast_kind.set(PLAYER.KIND_WINDOW)
            self._cast_kind_changed()
        if self.cast is not None and self.cast.running:
            self._cast_stop()
            self._log("切换收流方案：已停止当前收流，请重新点「开始收流」", "warn")
        try:
            self.lbl_cast_scheme.config(
                text=("整帧直接进解码器：不封 TS、不起 HTTP" if direct
                      else "封成 TS 经本地 HTTP 输出：外部播放器要用这个"))
        except (AttributeError, tk.TclError):
            pass
        self._log("收流方案 → %s。%s" % (
            SCHEME_LABELS[scheme],
            "整帧 H.264 直接进解码器：不封 TS、不起本地 HTTP（延迟最低）"
            if direct else
            "封成 MPEG-TS 经本地 HTTP 输出：外部播放器（PotPlayer 等）要用这个"), "info")
    def _cast_kind_changed(self):
        kind = self._cast_kind()
        self._refresh_player_hint()
        tip = KIND_TIPS.get(kind, "")
        try:
            self.lbl_cast_tip.config(text=tip)
        except (AttributeError, tk.TclError):
            pass
        self._log("画面方案 → %s。%s" % (PLAYER.label_of(kind), tip), "info")
    def _cast_window_size(self):
        """ffmpeg-SDL 档的窗口尺寸：按画面比例塞进屏幕 85%，窗口钉死。"""
        size = tuple(getattr(self.cast, "first_size", None) or ()) if self.cast else ()
        if len(size) != 2:
            size = CASTVIEW.FALLBACK_SIZE
        try:
            box = (int(self.winfo_screenwidth() * 0.85),
                   int(self.winfo_screenheight() * 0.85))
        except tk.TclError:
            box = (1280, 960)
        return CASTVIEW.fit_inner(size[0], size[1], box[0], box[1])
    def _cast_window_closed(self):
        """自带窗口被用户关掉了。"""
        self.player = None
        self._suppress_auto = True
        self._log("自带播放窗口已关闭", "info")
    def _cast_browse_ffmpeg(self):
        name = _exe_hint(self._cast_kind())
        path = filedialog.askopenfilename(parent=self, title="选择播放器",
                                         initialfile=name,
                                         filetypes=[("播放器", "*.exe"), ("全部", "*")])
        if path:
            self.v_cast_ffmpeg.set(path)
            self._refresh_player_hint()
    def _cast_start(self):
        """开始收流。选「ffmpeg 原生窗口」时，先问要不要顺手修补那份 ffmpeg。"""
        if self.cast is not None and self.cast.running:
            return
        if self._cast_kind() == PLAYER.KIND_FFMPEG:
            self._maybe_patch_ffmpeg(self._cast_start_real)
            return
        self._cast_start_real()
    def _maybe_patch_ffmpeg(self, next_fn):
        """ffmpeg 档启动前的修补询问：已打过就直接走，没打过就问一句。"""
        exe, _source = self._resolve_player()
        if not exe:
            self._log("没找到 ffmpeg：先指定播放器，或改用「自带窗口」方案", "err")
            next_fn()
            return
        try:
            state = FFPATCH.probe_state(exe)
        except OSError as exc:
            self._log("读 ffmpeg 失败：%s（按未修补继续）" % exc, "warn")
            next_fn()
            return
        if state == "patched":
            self._log("这份 ffmpeg 已打过「整窗刷」补丁：窗口可以自由拉伸", "info")
            next_fn()
            return
        if state in ("unknown", "mixed"):
            self._log("这份 ffmpeg 的站点字节不认识（%s），不自动修补：拉大窗口会花屏" % state,
                      "warn")
            next_fn()
            return
        if not self.app.confirm(PATCH_ASK):
            self._log("按「不修补」继续：ffmpeg 原生窗口拉大后会花屏；"
                      "需要时到补丁页的「ffmpeg 补丁」再打一次", "warn")
            next_fn()
            return

        def work():
            return FFPATCH.patch_file(
                exe, log=lambda t, tag="info": self.app.bg.post(
                    lambda: self._log(t, tag)))

        def done(r):
            ok, msg = r
            self._log(("已修补：%s" % msg) if ok else ("修补失败：%s" % msg),
                      "done" if ok else "err")
            next_fn()

        def failed(exc):
            self._log("修补失败：%s（按未修补继续）" % exc, "err")
            next_fn()

        self.app.bg.submit(work, on_done=done, on_error=failed)
    def _cast_start_real(self):
        if self.cast is not None and self.cast.running:
            return
        try:
            teacher, group, udp, http = self._cast_options()
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        direct = self._cast_scheme() == SCHEME_DIRECT
        if direct:
            cast = LIVECAST.DirectCast(teacher, group=group, udp_port=udp,
                                       on_event=self._cast_event)
        else:
            cast = LIVECAST.LiveCast(teacher, group=group, udp_port=udp,
                                     http_port=http, on_event=self._cast_event)
        # 收流回调统一走本 mixin 的分发：直连播放器、底部预览都要同一份整帧，
        # 不能各自占用 cast.on_frame（以前谁后写谁生效，另一路就拿不到帧）。
        cast.on_frame = self._on_cast_frame
        try:
            url = cast.start()
        except OSError as exc:
            self._log("启动失败：%s（端口被占用或没有加入组播的权限）" % exc, "err")
            return
        self.cast = cast
        self._last_frames = 0
        self._last_progress = 0.0
        self._suppress_auto = False
        self._reset_metrics()
        self.btn_cast_start.configure(state="disabled")
        self.btn_cast_stop.configure(state="normal")
        self._teacher_changed()
        if direct:
            self.v_cast_status.set("状态：等待画面 · 直连（组播 %s）" % group)
            self._log("收流已启动（直连）：组播 %s:%d → 整帧 H.264 直接进解码器"
                      % (group, udp), "done")
        else:
            self.v_cast_status.set("状态：等待画面 · %s（组播 %s）" % (url, group))
            self._log("收流已启动：组播 %s:%d → %s" % (group, udp, url), "done")
        self.watchdog.stop()            # 已经在收流，探测器让位（避免抢同一个 UDP 端口）
        # 收流监控与「自动监听」不是一回事：手动点开始收流后也必须监控帧数，
        # 这样新方案的整帧才能自动交给播放器（以前只在勾自动监听时才起监控，
        # 结果手动收流底部有帧数、播放器却永远不出来）。
        self._start_watch()
    def _cast_stop(self):
        self._stop_watch()
        self._stop_player("停止收流")
        self._stop_preview()
        try:
            self.cast_preview.set_placeholder(CAST_IDLE_TEXT)
        except AttributeError:
            pass
        if self.cast is None:
            return
        stats = self.cast.stats()
        self.cast.stop()
        self.cast = None
        self._cast_set_idle()
        self._arm_if_enabled()          # 停了继续盯下一节课
        self._log("已停止：收包 %d，帧 %d（关键帧 %d），丢 %d，坏包 %d"
                  % (stats.get("packets", 0), stats.get("frames", 0),
                     stats.get("keyframes", 0), stats.get("lost", 0),
                     stats.get("invalid", 0)), "head")
    def _cast_set_idle(self):
        try:
            self.btn_cast_start.configure(state="normal")
            self.btn_cast_stop.configure(state="disabled")
        except tk.TclError:
            pass
    def _cast_copy(self):
        if self.cast is None:
            self._log("先点「开始收流」才有地址可复制", "warn")
            return
        url = self.cast.url
        if not url:
            self._log("直连方案没有播放地址（帧直接进解码器）；要用外部播放器，"
                      "请把「收流方案」切到「现有方案」", "warn")
            return
        try:
            self.clipboard_clear()
            self.clipboard_append(url)
            self._log("已复制 %s" % url, "done")
        except tk.TclError as exc:
            self._log("复制失败：%s" % exc, "err")
    def _launch_player(self):
        """有画面时拉起播放器。主线程调用。"""
        if self.cast is None or self.player is not None and self.player.alive():
            return
        kind = self._cast_kind()
        exe, _source = self._resolve_player()
        if not exe:
            self._log("没找到 %s：请在「播放器」里指定，或用「复制地址」自己播"
                      % _exe_hint(kind), "err")
            self.lbl_cast_player.config(text="没找到 %s，可手工指定" % _exe_hint(kind))
            return
        direct = self._cast_scheme() == SCHEME_DIRECT
        if kind == PLAYER.KIND_WINDOW:
            self._open_cast_window(exe)
            return
        self.player = PLAYER.Player(exe, self.cast.url, kind=kind,
                                    window_size=self._cast_window_size(),
                                    feed=direct)
        ok, msg = self.player.start()
        if ok:
            self._log("检测到广播画面，已拉起播放器：%s（%s）"
                      % (os.path.basename(exe), PLAYER.label_of(kind)), "done")
        else:
            self._log(msg, "err")
            self.player = None
    def _open_cast_window(self, exe):
        """开自带窗口：画面自己画，等比居中，窗口随便拉。"""
        size = tuple(getattr(self.cast, "first_size", None) or ())
        if len(size) != 2:
            self._log("还没定下分辨率，等第一帧出来再开窗口", "warn")
            return
        direct = self._cast_scheme() == SCHEME_DIRECT
        try:
            self.player = CASTWIN.CastWindow(self, self.cast.url, exe,
                                            video_size=size, on_log=self._log,
                                            on_close=self._cast_window_closed,
                                            feed=direct)
        except tk.TclError as exc:
            self._log("打开自带窗口失败：%s" % exc, "err")
            self.player = None
            return
        self._log("已打开自带播放窗口：画面 %dx%d，窗口可自由拉伸（自动等比 + 黑边）"
                  % size, "done")
    def _stop_player(self, why):
        if self.player is None:
            return
        player, self.player = self.player, None
        if player.stop():
            self._log("已关闭播放器（%s）" % why, "info")
    def _player_alive(self):
        if self.player is not None and not self.player.alive():
            self.player = None
        return self.player is not None
    # ---------------------------------------------------- 整帧分发 / 底部预览
    def _on_cast_frame(self, data):
        """收流线程回调：把整帧分发给需要的人（播放器 feed / 底部预览）。

        只往队列里塞数据（play(feed) 和 FramePump.feed 都是线程安全的），不在
        这个线程里碰 Tk。
        """
        player = self.player
        if player is not None and getattr(player, "feed_mode", False):
            try:
                player.feed(data)
            except Exception:          # noqa: BLE001 - 一路失败不影响另一路
                pass
        preview = getattr(self, "cast_preview", None)
        if preview is not None and getattr(self, "_preview_active", False):
            try:
                preview.feed(data)
            except Exception:          # noqa: BLE001
                pass

    def _preview_visible(self):
        """屏幕广播子页是否真正显示在前台（主页面 + 子页签都要选中）。"""
        try:
            if not is_shown(self):
                return False
            page = getattr(self, "_cast_tab", None)
            return page is not None and self.sub.index("current") == self.sub.index(page)
        except Exception:              # noqa: BLE001 - 控件销毁/未装配
            return False

    def _stop_preview(self):
        self._preview_active = False
        preview = getattr(self, "cast_preview", None)
        if preview is not None:
            try:
                preview.stop()
            except Exception:          # noqa: BLE001
                pass

    def _sync_preview(self):
        """按「页面是否可见 + 是否收到帧」启停底部预览。"""
        preview = getattr(self, "cast_preview", None)
        if preview is None:
            return
        visible = self._preview_visible()
        cast = self.cast
        if not visible:
            if getattr(self, "_preview_active", False):
                self._stop_preview()
            return
        if cast is not None and cast.running and cast.frames > 0:
            size = tuple(getattr(cast, "first_size", None) or ())
            if len(size) != 2:
                size = tuple(CASTVIEW.FALLBACK_SIZE)
            if (not getattr(self, "_preview_active", False)
                    or getattr(self, "_preview_size", None) != size):
                self._stop_preview()
                exe = self._resolve_ffmpeg()
                if not exe:
                    preview.set_placeholder("已收到广播画面，但没有找到解码器（ffmpeg）")
                    return
                preview.start("", exe, video_size=size, feed=True)
                self._preview_active = True
                self._preview_size = size
            return
        if getattr(self, "_preview_active", False):
            self._stop_preview()
        preview.set_placeholder(CAST_IDLE_TEXT)

    def _preview_tick(self):
        self._preview_job = None
        try:
            if not self.winfo_exists():
                return
            self._sync_preview()
            self._preview_job = self.after(200, self._preview_tick)
        except tk.TclError:
            return

    def _auto_toggled(self):
        """勾上「自动监听」= 武装全局探测器；发现广播先弹窗问，不直接启动。"""
        if not self.v_cast_auto.get():
            self._auto_pending = False
            self.watchdog.stop()
            self._log("自动监听已关闭：要手动点「开始收流」", "info")
            return
        self._log("自动监听已开启（全局）：任何页面、窗口在后台都能发现广播，"
                  "发现后会弹窗问你", "info")
        self._arm_if_enabled()
    def _arm_if_enabled(self):
        """按勾选状态武装探测器；还没有教师机 IP 就先听 7777。"""
        if not self.v_cast_auto.get():
            return
        if self.cast is not None and self.cast.running:
            return                      # 已经在收流，不用再探测
        teacher = self.picker.get() or self.v_cast_teacher.get().strip()
        if not teacher:
            # 首页启动时已扫过一次 7777，结果在缓存里：先用它，别为同一件事再绑一次端口
            cached = HOME_STATUS.teacher_ip()
            if cached:
                self.picker.set_ip(cached)      # on_change 会顺带刷新配置快照
                self._log("沿用首页扫描到的教师机 %s" % cached, "info")
                teacher = cached
        if not teacher:
            self._auto_pending = True
            self._log("还没有教师机 IP：先在 7777 上听一下，听到就自动武装", "info")
            self.picker.find()
            return
        if self.picker.get():
            self._teacher_changed()     # 先把配置快照刷一遍
        self.watchdog.start()
        self._log("全局监听已武装：%s" % self.watchdog.describe(), "info")
    def _watch_config(self):
        """（watchdog 线程调用）配置快照；没有就返回 None。"""
        return self._watch_cfg_cache
    def _watch_found(self, info):
        """（主线程调用）发现广播：先问一句，确认才启动接收。"""
        if self.cast is not None and self.cast.running and self._player_alive():
            return
        if self._suppress_auto:
            self._log("刚关过窗口，本次广播不再打扰", "info")
            return
        self.watchdog.stop()            # 问完再决定要不要继续盯
        self._log("检测到屏幕广播：组播 %s:%d，来源 %s，首包 %d 字节"
                  % (info.get("group"), info.get("udp"), info.get("from"),
                     info.get("bytes", 0)), "done")
        if NOTICE.ask_start_broadcast(self.app, info):
            self._log("用户确认：现在启动接收", "info")
            self._cast_start()
            return
        self._log("用户选择先不看：继续监听，下次广播再问", "info")
        self._arm_if_enabled()
    def _start_watch(self):
        self._stop_watch()
        self._watch_stop = threading.Event()
        self._watch_thread = threading.Thread(target=self._watch_loop,
                                              name="cast-watch", daemon=True)
        self._watch_thread.start()
        self._log("收流监控已开启：出现画面就自动播放，画面停 %.0f 秒后自动关闭"
                  % STALL_SECONDS, "info")
    def _stop_watch(self):
        self._watch_stop.set()
        thread, self._watch_thread = self._watch_thread, None
        if thread is not None and thread.is_alive():
            thread.join(2.0)
    def _watch_loop(self):
        """后台轮询：帧数在涨就保活，停太久就关播放器。"""
        while not self._watch_stop.wait(_cast_timing("cast.watch_s", WATCH_INTERVAL)):
            cast = self.cast
            if cast is None:
                break
            frames = cast.frames
            now = time.time()
            if frames != self._last_frames:
                self._last_frames = frames
                self._last_progress = now
                if self.player is None and not self._suppress_auto:
                    self.app.bg.post(self._launch_player)
                continue
            if not self._last_progress:
                continue
            idle = now - self._last_progress
            if idle > _cast_timing("cast.stall_s", STALL_SECONDS):
                # 这一轮广播结束：解除「用户刚关窗」的抑制，下一节课还能自动开
                self._suppress_auto = False
                if self.player is not None:
                    self.app.bg.post(lambda: self._stop_player("画面已停 %.0f 秒" % idle))
    def _cast_event(self, kind, data):
        """收流线程回调：统一搬回主线程再碰 Tk。"""
        self.app.bg.post(lambda k=kind, d=data: self._cast_handle(k, d))
    def _cast_handle(self, kind, data):
        if kind == "log":
            text, tag = data
            self._log(text, tag)
            return
        if kind == "tick":
            playing = "播放中" if self._player_alive() else "未播放"
            self.v_cast_status.set(
                "状态：收流中 · 收包 %d，帧 %d（关键帧 %d，无关键帧 %d），丢 %d，%s"
                % (data.get("packets", 0), data.get("frames", 0),
                   data.get("keyframes", 0), data.get("keyless", 0),
                   data.get("lost", 0), playing))
            self._update_metrics(data, playing)
            return
        if kind == "done":
            self.v_cast_status.set(
                "状态：已停止 · 收包 %d，帧 %d，丢 %d"
                % (data.get("packets", 0), data.get("frames", 0), data.get("lost", 0)))
            self._cast_set_idle()
    def _update_metrics(self, data, playing):
        now = time.time()
        frames = data.get("frames", 0)
        if self._fps_t and now > self._fps_t:
            delta = frames - self._fps_frames
            dt = now - self._fps_t
            if dt >= 0.3:
                self._fps = delta / dt
                self._fps_t, self._fps_frames = now, frames
        else:
            self._fps_t, self._fps_frames = now, frames
        size = getattr(self.cast, "first_size", None) if self.cast else None
        if size:
            self.v_m_res.set("分辨率：%dx%d" % size)
        else:
            self.v_m_res.set("分辨率：—")
        self.v_m_fps.set("帧率：%.1f fps" % self._fps if self._fps else "帧率：—")
        self.v_m_count.set("累计：%d 帧 / %d 包，丢 %d"
                           % (frames, data.get("packets", 0), data.get("lost", 0)))
        self.v_m_player.set("播放器：%s" % playing)
    def _reset_metrics(self):
        self._fps = 0.0
        self._fps_t = 0.0
        self._fps_frames = 0
        for var in (self.v_m_res, self.v_m_fps, self.v_m_count, self.v_m_player):
            try:
                var.set("—")
            except tk.TclError:
                pass
        self.v_m_res.set("分辨率：—")
        self.v_m_fps.set("帧率：—")
        self.v_m_count.set("累计：0 帧 / 0 包")
        self.v_m_player.set("播放器：未启动")
