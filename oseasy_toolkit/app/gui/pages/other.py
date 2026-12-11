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
from oseasy_toolkit.features.patch import ffmpeg_sdl as FFPATCH
from oseasy_toolkit.app.gui.common import notice as NOTICE
from oseasy_toolkit.platform.win import netcfg as NETCFG

# 画面停多久算「广播结束」（秒）——兜底值，实际取「间隔设置」里的 cast.stall_s
STALL_SECONDS = 8.0

#: 三个画面方案各自的一句取舍说明（界面里显示在单选下面）
KIND_TIPS = {
    PLAYER.KIND_FFMPEG: "ffmpeg 原生窗口：窗口是 ffmpeg 自己开的，拉大会花屏，"
                        "启动时会问要不要顺手打「整窗刷」补丁（16 字节）",
    PLAYER.KIND_WINDOW: "自带窗口：黑底画布自己贴图，窗口拉成什么形状都等比居中、四周加黑边",
    PLAYER.KIND_VLC: "VLC 窗口：用学生端安装目录里那份 vlc.exe，真正的播放器，同样支持拉伸",
}

#: 「收流方案」下拉：两条管线二选一（画面样式仍由下面三个单选决定）
#:   direct —— 收流端重组出整帧 H.264 后**直接**喂给解码器（裸流走 stdin）
#:   ts     —— 整帧封成 MPEG-TS，经本地 HTTP 交给播放器（兼容外部播放器/PotPlayer）
SCHEME_DIRECT = "direct"
SCHEME_TS = "ts"
SCHEME_LABELS = {
    SCHEME_DIRECT: "新方案：直连 H.264（低延迟，推荐）",
    SCHEME_TS: "现有方案：TS + 本地 HTTP（兼容外部播放器）",
}

#: 选了「ffmpeg 原生窗口」但那份 ffmpeg 还没打补丁时，启动前的询问文案
PATCH_ASK = (
    "当前方案是「ffmpeg 原生窗口」，但学生端自带的那份 ffmpeg 还没打过「整窗刷」补丁。\n\n"
    "为什么建议修补：它的 SDL 输出设备每帧只把「画面矩形」推到屏幕，刷黑的四周上不去 —— "
    "一旦把播放窗口拉大，就会出现画面错位、旧帧残留（花屏）。\n\n"
    "修补只改 16 个字节，写前自动备份成 ffmpeg.exe.bak，随时可还原；"
    "补丁页里也能单独打/还原。\n\n"
    "点「是」= 现在修补（推荐）；点「否」= 先不修补，照样启动，只是拉大窗口会花屏。"
)


def _exe_hint(kind):
    """按播放方式给出「该填哪个可执行文件」的提示名。"""
    names = PLAYER.EXE_NAMES.get(kind) or ("ffmpeg.exe",)
    return names[0] if os.name == "nt" else names[-1]


def _brief(text, lines=2, width=110):
    """把多行说明压到前几行：界面只给结论，细节留在日志里。"""
    kept = []
    for line in str(text).splitlines():
        line = line.strip()
        if not line:
            continue
        kept.append(line if len(line) <= width else line[:width - 1] + "…")
        if len(kept) >= lines:
            break
    return "\n".join(kept) or "（无）"
# 自动监听轮询间隔（秒）——兜底值，实际取「间隔设置」里的 cast.watch_s
WATCH_INTERVAL = 1.0


def _cast_timing(key, fallback):
    """读「可调间隔」；配置坏了就用兜底常数，保证广播直连仍能跑。"""
    try:
        from oseasy_toolkit.features.preferences import timing
        return timing.get(key)
    except Exception:            # noqa: BLE001
        return fallback


class OtherTab(ttk.Frame):
    """其他工具集合：广播画面直连 + 本机 IP。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self._adapters = []
        self._loading = False
        self.cast = None
        self.player = None
        self._watch_thread = None
        self._watch_stop = threading.Event()
        self._last_frames = 0
        self._last_progress = 0.0
        self._fps = 0.0
        self._fps_t = 0.0
        self._fps_frames = 0
        self._auto_pending = False     # 等教师机 IP 到手后再武装探测器
        self._suppress_auto = False    # 用户刚关掉播放窗口：广播还在也别立刻再开
        self._watch_cfg_cache = None   # 给 watchdog 线程读的配置快照（线程里不碰 tk）
        self._build()
        # 全局探测：与页面是否可见无关，窗口不在前台也能发现广播
        self.watchdog = WATCHDOG.Watchdog(
            self._watch_config,
            lambda info: self.app.bg.post(lambda: self._watch_found(info)),
            on_log=lambda text, tag="info": self.app.bg.post(
                lambda: self._log(text, tag)))
        self.after(600, self._arm_if_enabled)

    # ------------------------------------------------------------ 构建
    def _build(self):
        self._build_cast(self)
        self._build_net(self)

        right = ttk.LabelFrame(self, text="日志", padding=4)
        right.grid(row=0, column=1, rowspan=2, sticky="nsew")
        self.log = LogPanel(right, height=20)
        self.log.pack(fill="both", expand=True)
        bar = ttk.Frame(right)
        bar.pack(fill="x")
        ttk.Button(bar, text="清空", command=self.log.clear).pack(side="right")
        ttk.Button(bar, text="保存", command=self._save_log).pack(side="right", padx=4)


        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)
        self._check_env()
        self._refresh_player_hint()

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
        for offset, text in enumerate(notes):
            # wraplength 兜底：窗口变窄时说明换行，而不是被右边缘切掉
            ttk.Label(cast, text=text, justify="left", foreground="#666666",
                      wraplength=660).grid(
                row=8 + offset, column=0, sticky="w",
                pady=(6, 0) if offset == 0 else (0, 0))
        # 剩余空间做成实时状态卡片（免得留一大片空白）
        live = ttk.LabelFrame(cast, text="运行状态", padding=8)
        live.grid(row=8 + len(notes), column=0, sticky="nsew", pady=(8, 0))
        self.v_m_res = tk.StringVar(value="分辨率：—")
        self.v_m_fps = tk.StringVar(value="帧率：—")
        self.v_m_count = tk.StringVar(value="累计：0 帧 / 0 包")
        self.v_m_player = tk.StringVar(value="播放器：未启动")
        for col, var in enumerate((self.v_m_res, self.v_m_fps)):
            ttk.Label(live, textvariable=var, font=("", 11)).grid(
                row=1, column=col, sticky="w", padx=(0, 24), pady=2)
        for col, var in enumerate((self.v_m_count, self.v_m_player)):
            ttk.Label(live, textvariable=var).grid(row=2, column=col, sticky="w",
                                                  padx=(0, 24), pady=2)
        # 上下各留一个可伸缩空行，让两组指标在卡片里垂直居中
        live.rowconfigure(0, weight=1)
        live.rowconfigure(3, weight=1)
        live.columnconfigure(0, weight=1)
        live.columnconfigure(1, weight=1)
        cast.rowconfigure(7 + len(notes), weight=1)
        return cast

    def _build_net(self, parent):
        net = ttk.LabelFrame(parent, text="本机 IP", padding=6)
        net.grid(row=1, column=0, sticky="we", pady=(6, 0), padx=(0, 6))

        r0 = ttk.Frame(net)
        r0.grid(row=0, column=0, sticky="we")
        ttk.Label(r0, text="网卡").pack(side="left")
        self.v_adapter = tk.StringVar(value="")
        self.cb_adapter = ttk.Combobox(r0, textvariable=self.v_adapter,
                                      state="readonly", width=26, values=[])
        self.cb_adapter.pack(side="left", padx=6)
        self.cb_adapter.bind("<<ComboboxSelected>>", lambda _e: self._load_config())
        ttk.Button(r0, text="刷新", command=self._refresh_adapters).pack(side="left")
        self.lbl_current = ttk.Label(r0, text="（未读取）", foreground="#333333")
        self.lbl_current.pack(side="left", padx=(12, 0))

        r1 = ttk.Frame(net)
        r1.grid(row=1, column=0, sticky="we", pady=(6, 0))
        ttk.Label(r1, text="座位号").pack(side="left")
        self.v_seat = tk.StringVar(value="")
        ttk.Entry(r1, textvariable=self.v_seat, width=5).pack(side="left", padx=4)
        ttk.Label(r1, text="网段").pack(side="left")
        self.v_base = tk.StringVar(value="192.168.1")
        ttk.Entry(r1, textvariable=self.v_base, width=13).pack(side="left", padx=4)
        ttk.Button(r1, text="算 IP", command=self._apply_seat).pack(side="left")
        ttk.Label(r1, text="   IP").pack(side="left")
        self.v_ip = tk.StringVar(value="")
        ttk.Entry(r1, textvariable=self.v_ip, width=15).pack(side="left", padx=4)
        ttk.Label(r1, text="掩码").pack(side="left")
        self.v_mask = tk.StringVar(value="255.255.255.0")
        ttk.Entry(r1, textvariable=self.v_mask, width=15).pack(side="left", padx=4)

        r2 = ttk.Frame(net)
        r2.grid(row=2, column=0, sticky="we", pady=(6, 0))
        ttk.Label(r2, text="网关").pack(side="left")
        self.v_gateway = tk.StringVar(value="")
        ttk.Entry(r2, textvariable=self.v_gateway, width=15).pack(side="left", padx=4)
        ttk.Label(r2, text="DNS").pack(side="left")
        self.v_dns = tk.StringVar(value="")
        ttk.Entry(r2, textvariable=self.v_dns, width=21).pack(side="left", padx=4)
        ttk.Button(r2, text="按 IP 推荐其余", command=self._suggest).pack(side="left", padx=(8, 0))

        r3 = ttk.Frame(net)
        r3.grid(row=3, column=0, sticky="we", pady=(6, 0))
        ttk.Button(r3, text="预览命令", command=self._preview).pack(side="left")
        self.btn_apply = ttk.Button(r3, text="应用（手动）", command=self._apply_static)
        self.btn_apply.pack(side="left", padx=4)
        self.btn_dhcp = ttk.Button(r3, text="恢复自动获取", command=self._apply_dhcp)
        self.btn_dhcp.pack(side="left")

        self.lbl_plan = ttk.Label(net, text="（填好 IP 后点「按 IP 推荐其余」）",
                                  justify="left", foreground="#666666",
                                  wraplength=900)
        self.lbl_plan.grid(row=4, column=0, sticky="w", pady=(4, 0))
        return net
    # ------------------------------------------------------------ 公共
    def _log(self, text, tag="info"):
        try:
            self.log.log(text, tag)
        except tk.TclError:
            pass

    def _save_log(self):
        path, err = save_text_dialog(self, self.log.dump(), "other.log",
                                     defaultextension=".log", title="保存日志")
        if err:
            self._log("保存失败：%s" % err, "err")
        elif path:
            self._log("日志已保存到 %s" % path, "done")

    def _check_env(self):
        if not NETCFG.IS_WINDOWS:
            self._log("当前不是 Windows：本页只能预览 IP 命令，不能真正设置 IP", "warn")
            return
        if not NETCFG.is_admin():
            self._log("当前不是管理员：可以预览，但「应用」会被系统拒绝"
                      "（请右键以管理员身份运行）", "warn")
        else:
            self._log("已以管理员身份运行，可以直接应用 IP 设置", "info")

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

    # ------------------------------------------------------------ 教师机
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

    # ------------------------------------------------------------ 网卡 / 当前配置
    def _refresh_adapters(self):
        self._log("读取网卡列表…", "info")
        self.app.bg.submit(NETCFG.list_adapters, on_done=self._adapters_done,
                           on_error=self._failed)

    def _adapters_done(self, rows):
        self._adapters = [r for r in rows if "Loopback" not in r["name"]]
        names = [r["name"] for r in self._adapters]
        self.cb_adapter.configure(values=names)
        if names and not self.v_adapter.get():
            self.v_adapter.set(names[0])
        for row in self._adapters:
            self._log("网卡 %-20s %s" % (row["name"],
                                         "已连接" if row["connected"] else "未连接"), "info")
        if not names:
            self._log("没有找到可用网卡", "warn")
        self._load_config()

    def _load_config(self):
        name = self.v_adapter.get().strip()
        if not name:
            return
        self.lbl_current.config(text="（读取中…）")
        self.app.bg.submit(lambda: NETCFG.show_config(name), on_done=self._config_done,
                           on_error=self._failed)

    def _config_done(self, conf):
        mode = {True: "DHCP", False: "手动", None: "未知"}[conf.get("dhcp")]
        # 一行摘要，详情进日志（原来五行会把这个分组撑得很高）
        brief = "%s · %s · 掩码 %s · 网关 %s" % (
            mode, conf.get("ip") or "无", conf.get("mask") or "无",
            conf.get("gateway") or "无")
        self.lbl_current.config(text=brief)
        self._log("当前配置：%s  DNS %s"
                  % (brief, ", ".join(conf.get("dns") or []) or "无"), "info")

    # ------------------------------------------------------------ 推荐
    def _apply_seat(self):
        try:
            ip = NETPLAN.ip_for_seat(self.v_seat.get(), self.v_base.get())
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        self.v_ip.set(ip)
        self._log("座位号 %s -> IP %s" % (self.v_seat.get(), ip), "info")
        self._suggest()

    def _suggest(self):
        try:
            plan = NETPLAN.plan(self.v_ip.get(), mask=self.v_mask.get() or None,
                                gateway=self.v_gateway.get() or None,
                                dns=self.v_dns.get() or None)
        except ValueError as exc:
            self.lbl_plan.config(text=str(exc), foreground="#b00020")
            return
        self.v_mask.set(plan["mask"])
        self.v_gateway.set(plan["gateway"])
        self.v_dns.set(", ".join(plan["dns"]))
        self.lbl_plan.config(text=_brief(NETPLAN.describe(plan)),
                             foreground="#b00020" if plan["problems"] else "#1e7b34")
        for note in plan["notes"]:
            self._log("说明：%s" % note, "info")
        for warn in plan["warnings"]:
            self._log("注意：%s" % warn, "warn")
        for prob in plan["problems"]:
            self._log("错误：%s" % prob, "err")

    # ------------------------------------------------------------ 预览 / 应用
    def _current_commands(self, dhcp=False):
        name = self.v_adapter.get().strip()
        if not name:
            raise ValueError("请先选择网卡")
        if dhcp:
            return NETCFG.dhcp_commands(name)
        return NETCFG.static_commands(name, self.v_ip.get().strip(),
                                      self.v_mask.get().strip(),
                                      gateway=self.v_gateway.get().strip() or None,
                                      dns=self.v_dns.get().strip() or None)

    def _preview(self):
        try:
            cmds = self._current_commands()
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        self._log("将要执行的命令：", "info")
        for line in NETCFG.format_commands(cmds):
            self._log("  " + line, "info")

    def _apply_static(self):
        try:
            plan = NETPLAN.plan(self.v_ip.get(), mask=self.v_mask.get(),
                                gateway=self.v_gateway.get() or None,
                                dns=self.v_dns.get() or None)
        except ValueError as exc:
            self._log(str(exc), "err")
            return
        if plan["problems"]:
            for prob in plan["problems"]:
                self._log("错误：%s" % prob, "err")
            return
        for warn in plan["warnings"]:
            self._log("注意：%s" % warn, "warn")
        if not self.app.confirm("将把「%s」设为手动 IP：\n\n%s\n\n"
                               "应用后网络会短暂中断，确定继续？"
                               % (self.v_adapter.get(), NETPLAN.describe(plan))):
            return
        # 远端：把表单里的真实值翻成 netcfg 参数（写死示例 IP 会让远端改错地址）
        argv = ["netcfg", "--adapter", self.v_adapter.get().strip(),
                "--set", self.v_ip.get().strip(),
                "--mask", self.v_mask.get().strip()]
        if self.v_gateway.get().strip():
            argv += ["--gateway", self.v_gateway.get().strip()]
        if self.v_dns.get().strip():
            argv += ["--dns", self.v_dns.get().strip()]
        argv.append("--yes")
        if self.app.remote_ask("改静态 IP（%s）" % self.v_adapter.get(),
                               " ".join(argv), self._log):
            return
        self._run_commands(self._current_commands())

    def _apply_dhcp(self):
        if not self.app.confirm("将把「%s」恢复为自动获取 IP (DHCP)？\n\n"
                               "机房机器如果要求固定 IP，恢复自动后可能上不了网。确定继续？"
                               % self.v_adapter.get()):
            return
        argv = ["netcfg", "--adapter", self.v_adapter.get().strip(), "--dhcp", "--yes"]
        if self.app.remote_ask("恢复 DHCP（%s）" % self.v_adapter.get(),
                               " ".join(argv), self._log):
            return
        self._run_commands(self._current_commands(dhcp=True))

    def _run_commands(self, cmds):
        self._set_busy(True)
        self._log("开始执行 %d 条命令…" % len(cmds), "info")
        self.app.bg.submit(lambda: NETCFG.apply_commands(cmds),
                           on_done=self._applied, on_error=self._failed)

    def _applied(self, results):
        self._set_busy(False)
        for item in results:
            ok = item.get("code") == 0
            self._log("%s %s" % ("成功" if ok else "失败", item.get("cmd")),
                      "done" if ok else "err")
            out = (item.get("out") or "").strip()
            if out and not ok:
                self._log("  " + out.splitlines()[0][:200], "err")
        if all(item.get("code") == 0 for item in results):
            self._log("配置已应用，正在重新读取当前配置…", "done")
            self._load_config()
        else:
            self._log("有命令失败：请确认以管理员身份运行，且网卡名正确", "err")

    def _failed(self, exc):
        self._set_busy(False)
        self._log("失败：%s" % exc, "err")

    def _set_busy(self, busy):
        state = "disabled" if busy else "normal"
        for btn in (self.btn_apply, self.btn_dhcp):
            try:
                btn.configure(state=state)
            except tk.TclError:
                pass
    # ------------------------------------------------------------ 广播画面直连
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

    # ------------------------------------------------------------ 收流起停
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
        if self.v_cast_auto.get():
            self._start_watch()
        else:
            self._log("未勾选自动监听：请点「复制地址」自己用播放器打开", "info")

    def _cast_stop(self):
        self._stop_watch()
        self._stop_player("停止收流")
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

    # ------------------------------------------------------------ 播放器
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
        if ok and direct:
            # 直连：从这里开始，每个整帧直接进解码器（不再走 TS/HTTP）
            self.cast.on_frame = self.player.feed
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
            if direct:
                self.cast.on_frame = self.player.feed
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

    # ------------------------------------------------------------ 自动监听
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
        self._log("自动监听已开启：出现画面就播放，画面停 %.0f 秒后自动关闭"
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

    # ------------------------------------------------------------ 事件回流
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

    # ------------------------------------------------------------ 状态卡片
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

    # ------------------------------------------------------------ 生命周期
    def shutdown(self):
        """退出钩子：停监听、关播放器、停收流、恢复按钮状态。"""
        try:
            self.watchdog.stop()
        except Exception:                 # noqa: BLE001 - 退出优先
            pass
        self._stop_watch()
        self._stop_player("程序退出")
        if self.cast is not None:
            try:
                self.cast.stop()
            except Exception:
                pass
            self.cast = None
        try:
            self.picker.shutdown()
        except Exception:
            pass
        self._cast_set_idle()
        self._set_busy(False)
