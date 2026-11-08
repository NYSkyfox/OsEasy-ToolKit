#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MMPC UDP 9030 报文测试台（授权测试专用）

目标：Os-Easy 教学系统的 MMPC.exe（Windows 服务 / SYSTEM）在 UDP 9030 上暴露的
无认证命令总线。本工具用于对**自有资产**做授权验证。

特性
----
* tkinter + ttk，优先使用 Windows 的 vista 主题
* 19 条已知命令，逐条参数表单 + JSON 预览 + 长度校验（<=1023 字节）
* 支持批量目标：逗号/分号/空格分隔，或末段范围（如 192.168.1.10-20）
* 对 3 条信息查询命令自动监听回包（desktop-type / terminal-mac / idv-terminal-mac）
* 内置预设组合：安全探测 / 让学生端退出 / 恢复守护 / SYSTEM 验证（写 marker）
* 高危命令需勾选「已获授权」并二次确认
* 全部操作写入日志，可另存

兼容性
------
Python 3.8（无 3.9+ 语法/API），Windows 优先；Linux 下会自动回退主题。

用法
----
    python mmpc9030_gui.py            # 图形界面
    python mmpc9030_gui.py --selftest # 不开窗，自检报文构造与长度
"""

import json
import socket
import sys
import threading
import time
try:
    import tkinter as tk
    from tkinter import messagebox, scrolledtext, ttk
    TK_OK = True
    TK_ERR = ""
except Exception as _exc:          # 无图形环境（或未装 python3-tk）时仍可 --selftest
    tk = None
    messagebox = None
    scrolledtext = None
    ttk = None
    TK_OK = False
    TK_ERR = str(_exc)

APP_TITLE = "MMPC UDP 9030 报文测试台 — 授权测试专用"
DEFAULT_PORT = 9030
MAX_PAYLOAD = 1023          # 收包回调要求 0 < n < 0x400


# --------------------------------------------------------------------------- #
# 命令定义
# --------------------------------------------------------------------------- #
# fields: [(字段名, 默认值, 提示, 是否必填)]
COMMANDS = [
    {
        "type": "desktop-type",
        "desc": "查询本机桌面类型（回包 vdi / non-vdi）",
        "risk": "低",
        "fields": [],
        "replies": True,
    },
    {
        "type": "terminal-mac",
        "desc": "查询终端 MAC（回包）",
        "risk": "低",
        "fields": [],
        "replies": True,
    },
    {
        "type": "idv-terminal-mac",
        "desc": "查询 IDV 终端标识（回包）",
        "risk": "低",
        "fields": [],
        "replies": True,
    },
    {
        "type": "set-teaAndStu-ip",
        "desc": "写入 MMPC 内部 teaIp/stuIp（不改学生端连接目标）",
        "risk": "低",
        "fields": [
            ("teaIp", "10.0.0.1", "教师机 IP", True),
            ("stuIp", "10.0.0.2", "学生机 IP", True),
        ],
        "replies": False,
    },
    {
        "type": "daemon",
        "desc": "开启学生端守护（恢复项：重新拉起并保护 Student.exe）",
        "risk": "低",
        "fields": [],
        "replies": False,
    },
    {
        "type": "npd-auto",
        "desc": "启动并保护 DeviceControl（应出现 DeviceControl_x64.exe）",
        "risk": "中",
        "fields": [],
        "replies": False,
    },
    {
        "type": "start-lissNet",
        "desc": "启动 LISSNetInfoSniffer.exe（ip/mac/filepath 直接拼进命令行）",
        "warn": "实测：64 位系统会去找 x64\\LISSNetInfoSniffer.exe，但安装包只带 x86\\ 版本，"
                "MMPC 日志报 CreateProcess failed. error code = 2（文件不存在）。",
        "risk": "中",
        "fields": [
            ("ip", "10.0.0.2", "嗅探目标 IP", True),
            ("mac", "AA-BB-CC-DD-EE-FF", "MAC", False),
            ("filepath", "C:\\oe_lissnet.txt", "输出文件路径", False),
        ],
        "replies": False,
    },
    {
        "type": "start-multiclient",
        "desc": "按已存 teaIp/stuIp 启动 MultiClient（仅 winlogon 模式生效）",
        "risk": "中",
        "fields": [],
        "replies": False,
    },
    {
        "type": "kill-deviceControl",
        "desc": "终止 DeviceControl（先解内核驱动保护）",
        "risk": "中",
        "fields": [],
        "replies": False,
    },
    {
        "type": "quit-daemon",
        "desc": "关闭学生端守护（配合 kill-student 才能真正退出）",
        "risk": "中",
        "fields": [],
        "replies": False,
    },
    {
        "type": "vdi",
        "desc": "VDI/KVM 会话控制（需 assist + desktop 两个字段）",
        "risk": "中",
        "fields": [
            ("assist", "1", "assist 值", True),
            ("desktop", "1", "desktop 值", True),
        ],
        "replies": False,
    },
    {
        "type": "regedit-broadcast",
        "desc": "写 HKLM\\SOFTWARE\\OCloud\\Broadcasting（REG_DWORD）",
        "risk": "高",
        "fields": [("broadcast", "1", "数值（0/1）", True)],
        "replies": False,
    },
    {
        "type": "multi-config",
        "desc": "以登录用户身份启动任意程序（RCE，winsta0\\default）",
        "risk": "高",
        "fields": [("exePath", "C:\\Windows\\System32\\calc.exe", "可执行文件完整路径", True)],
        "replies": False,
    },
    {
        "type": "uninstall",
        "desc": "批量删除 MMC_ 前缀防火墙规则（破坏性，测后需还原）",
        "risk": "高",
        "fields": [],
        "replies": False,
    },
    {
        "type": "set-time",
        "desc": "修改系统时间（SetLocalTime，SYSTEM）",
        "warn": "实测无效：6 种格式（含 / 分隔 8 段）都没改变系统时间。静态推断该分支把 type 字符串"
                "当成 time 传入，或 SetLocalTime 因权限静默失败。不要依赖此命令。",
        "risk": "高",
        "fields": [("time",
                    time.strftime("%Y/%m/%d") + "/0/" + time.strftime("%H/%M/%S") + "/0",
                    "静态期望格式：年/月/日/星期/时/分/秒/毫秒（实测仍可能无效）", True)],
        "replies": False,
    },
    {
        "type": "kill-student",
        "desc": "终止 Student.exe（先解内核驱动保护；守护开启时会被拉回）",
        "risk": "高",
        "fields": [],
        "replies": False,
    },
    {
        "type": "start-teacher",
        "desc": "写 TeaSide.ini Flag=1 并启动 Teacher.exe（角色持久化）",
        "warn": "实测生效：Teacher.exe 被拉起，TeaSide.ini 变为 [TeaSide] Flag=1；重启 MMPC 后该机变教师端。",
        "risk": "高",
        "fields": [],
        "replies": False,
    },
    {
        "type": "quit",
        "desc": "停止 MMPC 自身 io_context（9030 全部命令失效，直到重启服务）",
        "warn": "实测生效：之后 9030 无回包，recvfrom 返回 WSAECONNRESET(10054)。恢复只能 Restart-Service MMPC。",
        "risk": "高",
        "fields": [],
        "replies": False,
    },
    {
        "type": "killallproc",
        "desc": "把 cmd3 写入 kill3.bat 并以 SYSTEM 执行（任意命令执行）",
        "warn": "实测生效：marker 内 whoami = nt authority\\system；kill3.bat 落在安装目录；Win10+ 上 cmd1/kill1.bat 无效。",
        "risk": "极高",
        "fields": [
            ("cmd3", "echo OK> C:\\oe_test_9030.txt & whoami>> C:\\oe_test_9030.txt", "cmd3（Win10+ 生效）", True),
            ("cmd1", "", "cmd1（仅 Win7/8 生效，可留空）", False),
        ],
        "replies": False,
    },
]

CMD_BY_TYPE = {}
for _c in COMMANDS:
    CMD_BY_TYPE[_c["type"]] = _c

RISK_ORDER = {"低": 0, "中": 1, "高": 2, "极高": 3}
HIGH_RISK = 2  # >= 高 需要授权勾选 + 二次确认


# --------------------------------------------------------------------------- #
# 报文构造与校验
# --------------------------------------------------------------------------- #
def build_payload(cmd, values):
    """按命令定义生成 dict（保持字段顺序：type 在首位）。"""
    obj = {"type": cmd["type"]}
    for name, _default, _hint, required in cmd["fields"]:
        raw = (values.get(name) or "").strip()
        if not raw:
            if required:
                raise ValueError("字段 %s 为必填" % name)
            continue
        obj[name] = coerce_field(name, raw)
    return obj


def coerce_field(name, raw):
    """broadcast 这类数值字段转成 int，其余保持字符串。"""
    if name in ("broadcast",):
        try:
            return int(raw, 0)
        except ValueError:
            raise ValueError("字段 %s 需要整数，得到 %r" % (name, raw))
    return raw


def serialize(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def payload_bytes(obj):
    return serialize(obj).encode("utf-8")


def check_payload(obj):
    """返回 (ok, bytes_len, message)。"""
    data = payload_bytes(obj)
    if not data:
        return False, 0, "空报文"
    if len(data) > MAX_PAYLOAD:
        return False, len(data), (
            "报文 %d 字节，超过上限 %d（会被服务端直接丢弃）"
            % (len(data), MAX_PAYLOAD))
    return True, len(data), "ok"


def parse_targets(text):
    """解析目标串：逗号/分号/空格分隔，支持末段范围 a-b。"""
    targets = []
    for chunk in text.replace(";", ",").replace("\n", ",").split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if " " in chunk:
            targets.extend(parse_targets(chunk))
            continue
        if "-" in chunk and chunk.count(".") == 3:
            head, _, tail = chunk.rpartition("-")
            try:
                start, end = int(head.rsplit(".", 1)[1]), int(tail)
            except ValueError:
                targets.append(chunk)
                continue
            prefix = head.rsplit(".", 1)[0]
            if start > end:
                start, end = end, start
            for i in range(start, end + 1):
                targets.append("%s.%d" % (prefix, i))
            continue
        targets.append(chunk)
    seen = set()
    out = []
    for t in targets:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def send_one(host, port, obj, timeout, want_reply):
    """发送一条报文；want_reply 时尝试收取回包。返回结果 dict。"""
    data = payload_bytes(obj)
    res = {
        "host": host, "port": port, "payload": serialize(obj),
        "bytes": len(data), "sent": False, "reply": None, "error": "",
    }
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.settimeout(timeout)
        sock.sendto(data, (host, port))
        res["sent"] = True
        if want_reply:
            replies = []
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    blob, src = sock.recvfrom(4096)
                except socket.timeout:
                    break
                except OSError as exc:
                    res["error"] = "recv: %s" % exc
                    break
                replies.append({
                    "from": "%s:%d" % (src[0], src[1]),
                    "text": blob.decode("utf-8", "replace")[:512],
                    "hex": blob[:64].hex(),
                })
                if len(replies) >= 8:
                    break
            res["reply"] = replies
    except OSError as exc:
        res["error"] = "send: %s" % exc
    finally:
        try:
            sock.close()
        except OSError:
            pass
    return res


# --------------------------------------------------------------------------- #
# GUI
# --------------------------------------------------------------------------- #
class App(object):
    def __init__(self, root, shot=""):
        self.root = root
        self.shot = shot or ""
        self.root.title(APP_TITLE)
        self.root.geometry("1120x760")
        self.root.minsize(980, 640)

        self.authorized = tk.BooleanVar(value=False)
        self.targets_var = tk.StringVar(value="127.0.0.1")
        self.port_var = tk.StringVar(value=str(DEFAULT_PORT))
        self.timeout_var = tk.StringVar(value="2.0")
        self.want_reply_var = tk.BooleanVar(value=True)
        self.selected = None
        self.field_vars = {}
        self._busy = False

        self._setup_style()
        self._build_ui()
        self._fill_command_tree()
        self._select_first()
        self.log("提示：本工具仅用于自有资产的授权测试。", "warn")
        self.log("先用「安全探测」确认连通性，再考虑高危命令。", "info")
        self._apply_shot()

    def _apply_shot(self):
        """截图工作流/演示用：按 --shot 预设界面状态。"""
        shot = (self.shot or "").lower()
        if not shot:
            return

        def pick(name):
            if name in self.tree.get_children():
                self.tree.selection_set(name)
                self.tree.focus(name)
                self.tree.see(name)
                self._on_select()

        def top():
            try:
                self.tree.yview_moveto(0.0)
            except Exception:                              # noqa: BLE001
                pass

        if shot in ("killallproc", "authorized"):
            self.authorized.set(True)
            pick("killallproc")
        elif shot in ("settime", "set-time"):
            self.authorized.set(True)
            pick("set-time")
        elif shot in ("probe", "log"):
            self.authorized.set(True)
            pick("desktop-type")
            self.root.after(600, self.preset_probe)
        elif shot in ("lissnet", "start-lissnet"):
            self.authorized.set(True)
            pick("start-lissNet")
        self.root.after(200, top)

    # ---------------- style ---------------- #
    def _setup_style(self):
        try:
            self.style = ttk.Style()
            names = self.style.theme_names()
            for name in ("vista", "winnative", "xpnative", "clam", "default"):
                if name in names:
                    self.style.theme_use(name)
                    break
            if sys.platform.startswith("win"):
                base = ("Segoe UI", 9)
            else:
                base = ("DejaVu Sans", 10)
            self.style.configure(".", font=base)
            self.style.configure("Treeview", rowheight=20)
            self.style.configure("RiskHigh.TLabel", foreground="#b00020")
        except Exception:                       # pragma: no cover
            self.style = ttk.Style()

    # ---------------- layout ---------------- #
    def _build_ui(self):
        self._build_top_bar()

        # 垂直分栏：上=主区（左命令/右参数），下=日志区。两条分隔线都可拖动，
        # 且比固定高度更能适配不同窗口大小（避免底部按钮被挤出窗口）。
        vpaned = tk.PanedWindow(self.root, orient=tk.VERTICAL,
                                sashwidth=6, sashrelief=tk.RAISED, bd=1,
                                background="#d9d9d9")
        vpaned.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))
        self.vpaned = vpaned

        # 用经典 tk.PanedWindow：sash 更宽（8px）、有凸起边，肉眼能看出可拖动
        paned = tk.PanedWindow(vpaned, orient=tk.HORIZONTAL,
                               sashwidth=8, sashrelief=tk.RAISED, bd=1,
                               background="#d9d9d9")
        vpaned.add(paned, minsize=360, stretch="always")
        self.paned = paned

        left = ttk.Frame(paned)
        paned.add(left, minsize=360, stretch="always")
        self._build_command_list(left)

        right = ttk.Frame(paned)
        paned.add(right, minsize=420, stretch="always")
        self._build_detail(right)

        # 初始位置：左 56%，上下 72%
        def _init_sash(_evt=None):
            try:
                w = paned.winfo_width()
                if w > 100:
                    paned.sash_place(0, int(w * 0.56), 0)
            except Exception:                              # noqa: BLE001
                pass
            try:
                h = vpaned.winfo_height()
                if h > 150:
                    vpaned.sash_place(0, 0, int(h * 0.88))
            except Exception:                              # noqa: BLE001
                pass
        self.root.after(150, _init_sash)

        bottom = ttk.Frame(self.vpaned)
        self._build_log(bottom)
        self.vpaned.add(bottom, minsize=100, stretch="always")

        self.status = ttk.Label(self.root, text="就绪", anchor=tk.W)
        self.status.pack(fill=tk.X, side=tk.BOTTOM, padx=10, pady=(0, 4))

    def _build_top_bar(self):
        f = ttk.LabelFrame(self.root, text="目标")
        f.pack(fill=tk.X, padx=8, pady=8)

        ttk.Label(f, text="IP/范围：").grid(row=0, column=0, sticky=tk.W, padx=(8, 2), pady=6)
        ttk.Entry(f, textvariable=self.targets_var, width=40).grid(
            row=0, column=1, sticky=tk.W, pady=6)
        ttk.Label(f, text="（如 192.168.1.10-20 或 10.0.0.5,10.0.0.6）",
                  foreground="#666").grid(row=0, column=2, sticky=tk.W, padx=4)

        ttk.Label(f, text="端口：").grid(row=0, column=3, sticky=tk.E, padx=(12, 2), pady=6)
        ttk.Entry(f, textvariable=self.port_var, width=7).grid(row=0, column=4, sticky=tk.W, pady=6)

        ttk.Label(f, text="超时(s)：").grid(row=0, column=5, sticky=tk.E, padx=(12, 2), pady=6)
        ttk.Entry(f, textvariable=self.timeout_var, width=6).grid(row=0, column=6, sticky=tk.W, pady=6)

        ttk.Checkbutton(f, text="监听回包", variable=self.want_reply_var).grid(
            row=0, column=7, sticky=tk.W, padx=(12, 4), pady=6)

        ttk.Button(f, text="本机", width=6,
                   command=lambda: self.targets_var.set("127.0.0.1")).grid(
            row=0, column=8, padx=4)

        auth = ttk.Checkbutton(
            f, text="我确认已获授权，允许发送高危命令", variable=self.authorized)
        auth.grid(row=1, column=0, columnspan=4, sticky=tk.W, padx=8, pady=(0, 6))

    def _build_command_list(self, parent):
        box = ttk.LabelFrame(parent, text="命令（19 条）")
        box.pack(fill=tk.BOTH, expand=True)

        cols = ("type", "risk", "desc")
        # height 只是"请求高度"；pack(expand=True) 会随窗口拉伸。给 12 行即可，
        # 其余用右侧滚动条查看。
        self.tree = ttk.Treeview(box, columns=cols, show="headings", height=12)
        self.tree.heading("type", text="type")
        self.tree.heading("risk", text="危险")
        self.tree.heading("desc", text="说明")
        self.tree.column("type", width=150, anchor=tk.W)
        self.tree.column("risk", width=52, anchor=tk.CENTER)
        self.tree.column("desc", width=430, anchor=tk.W)

        ysb = ttk.Scrollbar(box, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=ysb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        ysb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.tag_configure("risk_high", foreground="#b00020")
        self.tree.tag_configure("risk_mid", foreground="#8a5a00")
        ttk.Label(box, text="选中一行 → 右侧填参数；拖动中间分隔条可调整左右宽度",
                  foreground="#666").pack(side=tk.BOTTOM, anchor=tk.W, padx=6, pady=3)

    def _build_detail(self, parent):
        box = ttk.LabelFrame(parent, text="参数与报文")
        box.pack(fill=tk.BOTH, expand=True)

        # ---- 顶部：发送操作区（右侧上方空白较多，放这里不拥挤） ----
        actions = ttk.Frame(box)
        actions.pack(side=tk.TOP, fill=tk.X, padx=8, pady=(6, 2))
        btns = [
            (0, 0, "发送选中（F5）", self.send_selected),
            (0, 1, "安全探测组合", self.preset_probe),
            (1, 0, "让学生端退出", self.preset_exit_student),
            (1, 1, "恢复守护", self.preset_restore),
            (1, 2, "SYSTEM 验证(marker)", self.preset_killallproc),
        ]
        for r, c, text, cmd in btns:
            ttk.Button(actions, text=text, command=cmd).grid(
                row=r, column=c, sticky="ew", padx=3, pady=2)
        for c in range(3):
            actions.columnconfigure(c, weight=1)

        ttk.Separator(box, orient=tk.HORIZONTAL).pack(side=tk.TOP, fill=tk.X, padx=8, pady=2)

        # ---- 底部：判据提示 + 字节数（先 pack，避免被 expand 的预览区挤掉） ----
        tips = ttk.LabelFrame(box, text="判据提示")
        tips.pack(side=tk.BOTTOM, fill=tk.X, padx=8, pady=(0, 8))
        ttk.Label(
            tips,
            text=("信息类 3 条会回包；killallproc 看目标机上的 marker 文件；\n"
                  "退出学生端 = quit-daemon + kill-student。"),
            justify=tk.LEFT, foreground="#444").pack(anchor=tk.W, padx=8, pady=4)

        # 字节数标签随后放进预览标题行（不再独占一行）

        # ---- 参数表单 ----
        self.param_frame = ttk.Frame(box)
        self.param_frame.pack(side=tk.TOP, fill=tk.X, padx=8, pady=6)

        # ---- JSON 预览（占用剩余高度） ----
        hdr = ttk.Frame(box)
        hdr.pack(side=tk.TOP, fill=tk.X, padx=8)
        ttk.Label(hdr, text="JSON 预览（实际发送内容）").pack(side=tk.LEFT)
        self.len_label = ttk.Label(hdr, text="")
        self.len_label.pack(side=tk.RIGHT)
        self.preview = scrolledtext.ScrolledText(box, height=5, wrap=tk.WORD)
        self.preview.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))
        self.preview.configure(state=tk.DISABLED)

    def _build_log(self, parent):
        box = ttk.LabelFrame(parent, text="日志")
        box.pack(fill=tk.BOTH, expand=True)
        # 同样先 pack 底部按钮条，再 pack 会 expand 的文本框
        bar = ttk.Frame(box)
        bar.pack(side=tk.BOTTOM, fill=tk.X, padx=4, pady=(0, 4))
        ttk.Button(bar, text="清空日志", command=self.clear_log).pack(side=tk.LEFT, padx=4)
        ttk.Button(bar, text="另存日志…", command=self.save_log).pack(side=tk.LEFT, padx=4)

        self.logbox = scrolledtext.ScrolledText(box, height=4, wrap=tk.WORD)
        self.logbox.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        self.logbox.configure(state=tk.DISABLED)
        self.logbox.tag_configure("err", foreground="#b00020")
        self.logbox.tag_configure("ok", foreground="#0a6b28")
        self.logbox.tag_configure("warn", foreground="#8a5a00")
        self.logbox.tag_configure("info", foreground="#333333")

    # ---------------- command list ---------------- #
    def _fill_command_tree(self):
        for cmd in COMMANDS:
            tag = ""
            if RISK_ORDER.get(cmd["risk"], 0) >= HIGH_RISK:
                tag = "risk_high"
            elif RISK_ORDER.get(cmd["risk"], 0) == 1:
                tag = "risk_mid"
            self.tree.insert("", tk.END, iid=cmd["type"],
                             values=(cmd["type"], cmd["risk"], cmd["desc"]),
                             tags=(tag,) if tag else ())

    def _select_first(self):
        if self.tree.get_children():
            first = self.tree.get_children()[0]
            self.tree.selection_set(first)
            self.tree.focus(first)

    def _on_select(self, _event=None):
        sel = self.tree.selection()
        if not sel:
            return
        cmd = CMD_BY_TYPE.get(sel[0])
        if cmd is None:
            return
        self.selected = cmd
        self._build_form(cmd)
        self._refresh_preview()

    def _build_form(self, cmd):
        for child in self.param_frame.winfo_children():
            child.destroy()
        self.field_vars = {}

        head = ttk.Frame(self.param_frame)
        head.grid(row=0, column=0, columnspan=3, sticky=tk.W, pady=(0, 3))
        ttk.Label(head, text=cmd["type"],
                  font=("Consolas", 10, "bold")).pack(side=tk.LEFT)
        ttk.Label(head, text="  " + cmd["desc"], foreground="#444").pack(side=tk.LEFT)

        r0 = 2
        if cmd.get("warn"):
            ttk.Label(self.param_frame, text="⚠ " + cmd["warn"],
                      foreground="#b00020", wraplength=430,
                      justify=tk.LEFT).grid(row=r0, column=0, columnspan=3,
                                            sticky=tk.W, pady=(0, 4))
            r0 += 1
        if not cmd["fields"]:
            ttk.Label(self.param_frame, text="（该命令无参数）",
                      foreground="#666").grid(row=r0, column=0, sticky=tk.W)
            return

        for i, (name, default, hint, required) in enumerate(cmd["fields"]):
            r = r0 + i
            label = name + ("*" if required else "")
            ttk.Label(self.param_frame, text=label + "：").grid(
                row=r, column=0, sticky=tk.E, pady=2)
            var = tk.StringVar(value=default)
            entry = ttk.Entry(self.param_frame, textvariable=var, width=44)
            entry.grid(row=r, column=1, sticky=tk.W, pady=2)
            var.trace_add("write", lambda *_a: self._refresh_preview())
            self.field_vars[name] = var
            ttk.Label(self.param_frame, text=hint, foreground="#888").grid(
                row=r, column=2, sticky=tk.W, padx=6)

    # ---------------- preview ---------------- #
    def _current_values(self):
        return dict((k, v.get()) for k, v in self.field_vars.items())

    def _refresh_preview(self):
        cmd = self.selected
        if cmd is None:
            return
        try:
            obj = build_payload(cmd, self._current_values())
        except ValueError as exc:
            self._set_preview("（参数不完整：%s）" % exc)
            self.len_label.configure(text="")
            return
        text = serialize(obj)
        self._set_preview(json.dumps(obj, indent=2, ensure_ascii=False))
        ok, size, msg = check_payload(obj)
        color = "#0a6b28" if ok else "#b00020"
        self.len_label.configure(
            text="%d 字节 / 上限 %d  %s" % (size, MAX_PAYLOAD, "" if ok else msg),
            foreground=color)

    def _set_preview(self, text):
        self.preview.configure(state=tk.NORMAL)
        self.preview.delete("1.0", tk.END)
        self.preview.insert("1.0", text)
        self.preview.configure(state=tk.DISABLED)

    # ---------------- send ---------------- #
    def send_selected(self):
        cmd = self.selected
        if cmd is None:
            return
        if RISK_ORDER.get(cmd["risk"], 0) >= HIGH_RISK and not self.authorized.get():
            messagebox.showwarning(
                "需要授权确认",
                "「%s」属于高危命令。\n请先勾选顶部「我确认已获授权」。"
                % cmd["type"])
            return
        try:
            obj = build_payload(cmd, self._current_values())
        except ValueError as exc:
            messagebox.showerror("参数错误", str(exc))
            return
        ok, size, msg = check_payload(obj)
        if not ok:
            messagebox.showerror("报文不合法", msg)
            return
        if RISK_ORDER.get(cmd["risk"], 0) >= HIGH_RISK:
            if not messagebox.askyesno(
                    "确认发送高危命令",
                    "命令：%s\n危险等级：%s\n\n%s\n\n确定发送？"
                    % (cmd["type"], cmd["risk"], cmd["desc"])):
                return
        self._dispatch([(cmd, obj)])

    def preset_probe(self):
        objs = []
        for t in ("desktop-type", "terminal-mac", "idv-terminal-mac"):
            objs.append((CMD_BY_TYPE[t], {"type": t}))
        self._dispatch(objs)

    def preset_exit_student(self):
        if not self.authorized.get():
            messagebox.showwarning(
                "需要授权确认",
                "该组合会终止目标机的 Student.exe。\n请先勾选顶部「我确认已获授权」。")
            return
        if not messagebox.askyesno(
                "确认组合",
                "将依次发送：\n  1) quit-daemon（关闭守护）\n  2) kill-student（终止 Student.exe）\n\n"
                "恢复方式：发送 daemon，或重启目标机 MMPC 服务。\n确定执行？"):
            return
        objs = [(CMD_BY_TYPE["quit-daemon"], {"type": "quit-daemon"}),
                (CMD_BY_TYPE["kill-student"], {"type": "kill-student"})]
        self._dispatch(objs, gap=0.6)

    def preset_restore(self):
        obj = {"type": "daemon"}
        self._dispatch([(CMD_BY_TYPE["daemon"], obj)])

    def preset_killallproc(self):
        if not self.authorized.get():
            messagebox.showwarning(
                "需要授权确认",
                "killallproc 会以 SYSTEM 身份执行你给的命令文本。\n"
                "请先勾选顶部「我确认已获授权」。")
            return
        marker = "C:\\oe_test_9030.txt"
        cmd3 = "echo OK> %s & whoami>> %s & ver>> %s" % (marker, marker, marker)
        if not messagebox.askyesno(
                "确认 SYSTEM 执行验证",
                "将把下列命令写入目标机安装目录的 kill3.bat 并以 SYSTEM 执行：\n\n%s\n\n"
                "验证方法：在目标机查看 %s\n\n确定发送？" % (cmd3, marker)):
            return
        self._dispatch([(CMD_BY_TYPE["killallproc"],
                         {"type": "killallproc", "cmd3": cmd3})])

    def _dispatch(self, items, gap=0.25):
        if self._busy:
            messagebox.showinfo("请稍候", "上一批报文还在发送中。")
            return
        raw = self.targets_var.get()
        targets = parse_targets(raw)
        if not targets:
            messagebox.showerror("目标为空", "请填写目标 IP。")
            return
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showerror("端口错误", "端口必须是整数。")
            return
        try:
            timeout = float(self.timeout_var.get().strip())
        except ValueError:
            messagebox.showerror("超时错误", "超时必须是数字（秒）。")
            return
        want_reply = bool(self.want_reply_var.get())

        self._busy = True
        self.status.configure(text="发送中…")
        worker = threading.Thread(
            target=self._send_worker,
            args=(items, targets, port, timeout, want_reply, gap),
            daemon=True)
        worker.start()

    def _send_worker(self, items, targets, port, timeout, want_reply, gap):
        try:
            for cmd, obj in items:
                text = serialize(obj)
                self._log_async("[%s] %s:%d  %s" % (cmd["type"], ",".join(targets), port, text),
                                "info")
                for host in targets:
                    res = send_one(host, port, obj, timeout,
                                   want_reply and cmd.get("replies"))
                    if not res["sent"]:
                        self._log_async("    %s -> 发送失败：%s" % (host, res["error"]), "err")
                        continue
                    head = "    %s -> 已发送 %d 字节" % (host, res["bytes"])
                    if res["reply"]:
                        self._log_async(head, "ok")
                        for r in res["reply"]:
                            self._log_async("        回包 from %s: %r  hex=%s"
                                            % (r["from"], r["text"], r["hex"]), "ok")
                    elif cmd.get("replies"):
                        self._log_async(head + "（等待回包超时，可能被防火墙拦截）", "warn")
                    else:
                        self._log_async(head + "（该命令无回包，请按副作用判断）", "info")
                    time.sleep(gap)
        finally:
            self._busy = False
            self._log_async("—— 发送结束 ——", "info")
            self._status_async("就绪")

    # ---------------- log ---------------- #
    def _log_async(self, text, tag="info"):
        self.root.after(0, lambda: self.log(text, tag))

    def _status_async(self, text):
        self.root.after(0, lambda: self.status.configure(text=text))

    def log(self, text, tag="info"):
        stamp = time.strftime("%H:%M:%S")
        self.logbox.configure(state=tk.NORMAL)
        self.logbox.insert(tk.END, "[%s] %s\n" % (stamp, text), tag)
        self.logbox.see(tk.END)
        self.logbox.configure(state=tk.DISABLED)

    def clear_log(self):
        self.logbox.configure(state=tk.NORMAL)
        self.logbox.delete("1.0", tk.END)
        self.logbox.configure(state=tk.DISABLED)

    def save_log(self):
        from tkinter import filedialog
        path = filedialog.asksaveasfilename(
            title="保存日志", defaultextension=".log",
            filetypes=[("日志", "*.log"), ("文本", "*.txt"), ("全部", "*.*")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(self.logbox.get("1.0", tk.END))
            self.log("日志已保存：%s" % path, "ok")
        except OSError as exc:
            messagebox.showerror("保存失败", str(exc))


# --------------------------------------------------------------------------- #
# 自检（不开窗）：校验 19 条报文构造与长度
# --------------------------------------------------------------------------- #
def selftest():
    print("mmpc9030_gui selftest")
    print("python: %s" % sys.version.replace("\n", " "))
    defaults = {
        "teaIp": "10.0.0.1", "stuIp": "10.0.0.2",
        "ip": "10.0.0.2", "mac": "AA-BB", "filepath": "C:\\x.txt",
        "assist": "1", "desktop": "1", "broadcast": "1",
        "exePath": "C:\\Windows\\System32\\calc.exe",
        "time": "2026-01-01 00:00:00",
        "cmd3": "echo OK> C:\\x.txt", "cmd1": "",
    }
    bad = 0
    for cmd in COMMANDS:
        try:
            obj = build_payload(cmd, defaults)
        except ValueError as exc:
            print("  [FAIL] %-22s %s" % (cmd["type"], exc))
            bad += 1
            continue
        ok, size, msg = check_payload(obj)
        flag = "ok  " if ok else "FAIL"
        print("  [%s] %-22s %4d B  %s" % (flag, cmd["type"], size, serialize(obj)))
        if not ok:
            bad += 1
    targets = parse_targets("127.0.0.1, 10.0.0.5-8;10.0.0.9")
    print("  targets parsed: %s" % targets)
    if len(targets) != 6:
        print("  [FAIL] target parsing")
        bad += 1
    print("RESULT: %s" % ("OK" if bad == 0 else "%d failure(s)" % bad))
    return 0 if bad == 0 else 1


def parse_argv(argv):
    """极简参数解析：--selftest / --max / --shot <state> / --shot=<state>。"""
    opts = {"selftest": False, "maximize": False, "shot": ""}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--selftest":
            opts["selftest"] = True
        elif a == "--max":
            opts["maximize"] = True
        elif a == "--shot":
            if i + 1 < len(argv):
                opts["shot"] = argv[i + 1]
                i += 1
        elif a.startswith("--shot="):
            opts["shot"] = a.split("=", 1)[1]
        i += 1
    return opts


def main():
    opts = parse_argv(sys.argv[1:])
    if opts["selftest"]:
        return selftest()
    if not TK_OK:
        sys.stderr.write(
            "无法初始化 tkinter（%s）。\n"
            "Windows 下请确认安装的 Python 勾选了 tcl/tk；\n"
            "Linux 下可安装 python3-tk。\n" % TK_ERR)
        return 2
    root = tk.Tk()
    app = App(root, shot=opts["shot"])
    if opts["maximize"]:
        # 不用 zoomed：在部分 runner 上它会把窗口撑得比可用工作区还大，
        # 导致底部按钮（清空/另存日志）被挤出屏幕。改为按屏幕留边距。
        try:
            sw = root.winfo_screenwidth()
            sh = root.winfo_screenheight()
            w = max(980, min(1180, sw - 60))
            h = max(640, min(760, sh - 100))
            root.geometry("%dx%d+%d+%d" % (w, h, 20, 20))
        except Exception:                                  # noqa: BLE001
            pass
    root.bind("<F5>", lambda _e: app.send_selected())
    try:
        root.mainloop()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())