# -*- coding: utf-8 -*-
"""ARP 二层页（容器）：装配四个区块 + 投毒循环 + 收尾。

这一版相对上一版的改变，都是「怎么让用户会用」的问题：

* 上一版把参数叫「教师机 IP」，机制其实是通用的「冒充某个 IP」 —— 用户根本想不到
  填网关就能断外网。现在改成五种场景，效果写在每行旁边；
* 上一版要用户先 ping 目标才有 MAC。现在有「扫描网段」，列表里直接勾；
* 上一版只能毒一个方向、只能毒一台。现在可多选，双向场景一次发两个方向；
* 上一版忘了点「恢复」就留个烂摊子。现在默认「停止后自动恢复」，关窗也会兜底恢复。
"""
from __future__ import annotations

import sys
import threading
import time
import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.common.widgets import LogPanel
from oseasy_toolkit.app.gui.pages.arp.env import EnvSection
from oseasy_toolkit.app.gui.pages.arp.run import RunSection
from oseasy_toolkit.app.gui.pages.arp.target import ScenarioSection, TargetSection
from oseasy_toolkit.domain import arp_plan as PLAN
from oseasy_toolkit.features.discovery import arp as ARP
from oseasy_toolkit.features.preferences import timing


class ArpTab(ttk.Frame):
    """ARP 页：① 环境 → ② 要做什么 → ③ 选目标 → ④ 执行 → 日志。"""

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self._stop = threading.Event()
        self._poisoning = False
        self._dirs = []
        self._plan = {}
        self._backend_ok = False
        self._forward_prev = None
        self.v_interval = tk.StringVar(value=str(timing.get("arp.send_s")))
        self.v_count = tk.StringVar(value="0")
        self.v_adv = tk.BooleanVar(value=False)
        self.v_lab = tk.BooleanVar(value=False)
        self.v_out = tk.StringVar(value="/tmp/arp_lab.json")
        self.v_keep = tk.BooleanVar(value=False)
        self._build()
        self._refresh_all()
        self.log("用法：① 看环境 → ② 选「要做什么」（会告诉你要填什么）→ ③ 勾一台或多台机器"
                 " → ④ 先「试运行」看帧，再「开始投毒」，结束点「恢复」（默认会自动恢复）。",
                 "info")

    # ---- 装配 ----------------------------------------------------------
    def _build(self):
        self.columnconfigure(0, weight=1)
        self._build_log()
        self.env = EnvSection(self, self.app, self.log, self._on_env)
        self.scene = ScenarioSection(self, self.app, self._on_scene)
        self.target = TargetSection(self, self.app, self.log, self._recompute)
        self.run = RunSection(self, self.app, self.dry, self.start, self.stop,
                              self.restore)
        self._build_advanced()
        self._build_lab()
        # 双栏：左「要做什么 + 选目标」，右「执行 + 日志」。
        # 单栏时 1500px 宽的窗口右侧全是空白，而竖向又被压到只剩一条 —— 空间用反了。
        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.env.grid(row=0, column=0, columnspan=2, sticky="we")
        self.scene.grid(row=1, column=0, sticky="nsew", pady=(6, 0), padx=(0, 6))
        self.run.grid(row=1, column=1, sticky="nsew", pady=(6, 0))
        self.target.grid(row=2, column=0, sticky="nsew", pady=(6, 0), padx=(0, 6))
        self.log_frame.grid(row=2, column=1, sticky="nsew", pady=(6, 0))
        self.chk_adv.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 0))
        self.chk_lab.grid(row=5, column=0, columnspan=2, sticky="w", pady=(6, 0))
        # adv / lab_frame 初始不 grid：由 _toggle_* 负责显示，折叠时行号自然收缩
        self.rowconfigure(2, weight=1)      # 左右两栏的「下半截」一起长高：列表与日志
        self.target.set_scene_key(self.scene.key())
        self.target.sync_rows()

    def _build_log(self):
        self.log_frame = ttk.LabelFrame(self, text="日志", padding=4)
        self.panel = LogPanel(self.log_frame, height=8)
        self.panel.pack(fill="both", expand=True)
        ttk.Button(self.log_frame, text="清空", command=self.panel.clear).pack(anchor="e")
        # 便捷别名：其余代码一律 self.log(文本, 级别)；面板本身只在清空/排版时用到
        self.log = self.panel.log

    def _build_advanced(self):
        self.chk_adv = ttk.Checkbutton(self, text="高级参数（手工 MAC / 间隔 / 次数）",
                                       variable=self.v_adv, command=self._toggle_adv)
        self.adv = ttk.LabelFrame(self, text="高级参数", padding=6)
        self.adv.columnconfigure(1, weight=1)
        rows = (
            ("网关 MAC", self.target.v_gmac, "双向 / 中间人需要；留空 = 从邻居表查"),
            ("教师机 MAC", self.target.v_tmac, "恢复时要用；留空 = 从邻居表查"),
            ("自定 IP 的 MAC", self.target.v_cmac, "恢复时要用；留空 = 从邻居表查"),
            ("间隔秒", self.v_interval, "每轮之间的等待；越小越能压住对方缓存刷新"),
            ("次数", self.v_count, "0 = 一直发到点「停止」（断网要靠持续发）"),
        )
        for index, (label, var, note) in enumerate(rows):
            ttk.Label(self.adv, text=label).grid(row=index, column=0, sticky="e",
                                                 padx=(0, 6), pady=2)
            ttk.Entry(self.adv, textvariable=var, width=22).grid(
                row=index, column=1, sticky="w", pady=2)
            ttk.Label(self.adv, text=note, foreground="#888888").grid(
                row=index, column=2, sticky="w", padx=(8, 0), pady=2)
        self.adv.grid_remove()

    def _build_lab(self):
        self.chk_lab = ttk.Checkbutton(self, text="实验：netns 链路复现（可选，Linux root）",
                                       variable=self.v_lab, command=self._toggle_lab)
        self.lab_frame = ttk.LabelFrame(self, text="netns 实验", padding=6)
        self.lab_frame.columnconfigure(1, weight=1)
        ttk.Label(self.lab_frame, text="结果 JSON").grid(row=0, column=0, sticky="e",
                                                          padx=(0, 6))
        ttk.Entry(self.lab_frame, textvariable=self.v_out, width=26).grid(
            row=0, column=1, sticky="w")
        ttk.Checkbutton(self.lab_frame, text="保留 netns（调试用）",
                        variable=self.v_keep).grid(row=1, column=1, sticky="w",
                                                   pady=(4, 0))
        ttk.Button(self.lab_frame, text="运行实验", command=self.lab).grid(
            row=2, column=1, sticky="w", pady=(6, 0))
        ttk.Label(self.lab_frame, justify="left", wraplength=1000, foreground="#888888",
                  text=("在独立网络命名空间里搭一套「教师 + 学生」链路，跑 baseline → poison → "
                        "restore 三段并判 PASS/FAIL，用来验证投毒逻辑本身正确。"
                        "不影响本机真实网卡，也不需要先选目标。")).grid(
            row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.lab_frame.grid_remove()

    def _toggle_adv(self):
        if self.v_adv.get():
            self.adv.grid(row=4, column=0, columnspan=2, sticky="we")
        else:
            self.adv.grid_remove()

    def _toggle_lab(self):
        if self.v_lab.get():
            self.lab_frame.grid(row=6, column=0, columnspan=2, sticky="we")
        else:
            self.lab_frame.grid_remove()

    # ---- 刷新 ----------------------------------------------------------
    def _refresh_all(self):
        self.env.refresh()
        self.target.reload_ifaces()
        self._recompute()

    def _on_env(self, ok, _diag):
        self._backend_ok = bool(ok)
        if getattr(self, "run", None) is not None:
            self._recompute()

    def _on_scene(self):
        self.target.set_scene_key(self.scene.key())
        self.target.sync_rows()
        self._recompute()
        # 换了场景就意味着可能要用到新的 MAC（双向要网关、断教学要教师机）：
        # 自动去解析，别让用户自己去 ping —— 那一步从来没人会做。
        need = PLAN.needs(self.scene.key())
        which = [key for key in ("gateway", "teacher", "custom") if key in need]
        if which:
            self.target.autofill_macs(which)

    def _recompute(self):
        """任何输入变化都重算一次计划：按钮能不能点、预览说什么，全由它决定。"""
        if getattr(self, "run", None) is None:
            return
        try:
            plan = PLAN.build(self.scene.key(), self.target.context())
        except Exception as exc:
            self.run.show_plan({"ok": False, "problems": ["计算计划失败：%s" % exc]},
                               self._backend_ok)
            return
        self._plan = plan
        self.run.show_plan(plan, self._backend_ok)
        if self._poisoning:
            self.run.set_running(True)

    # ---- 动作 ----------------------------------------------------------
    def dry(self):
        plan = self._plan or {}
        if not plan.get("ok"):
            self.log("还不能试运行：" + "；".join(plan.get("problems") or ["计划无效"]),
                     "warn")
            return
        argv = self._remote_poison_argv(plan, ["--dry-run"])
        if argv and self.app.run_remote(argv, on_log=self.log,
                                        label="ARP 试运行（远端）"):
            return
        row = self.target.iface() or {}
        try:
            frames = ARP.dry_run(plan["dirs"], row.get("mac", ""))
        except Exception as exc:
            self.log("构造失败：%s" % exc, "err")
            return
        for victim, spoof, hexed in frames[:4]:
            self.log("对 %s 说 %s 在本机：%s" % (victim, spoof, hexed), "info")
        if len(frames) > 4:
            self.log("…共 %d 个方向（其余略）" % len(frames), "dim")
        self.log("只是构造，没发出去。确认无误再点「开始投毒」。", "dim")

    def start(self):
        if self._poisoning:
            self.log("已经在投毒中，先点「停止」", "warn")
            return
        plan = self._plan or {}
        if not plan.get("ok") and self._missing_macs():
            # 计划就差 MAC：现场解析一次再重算，而不是把「先 ping 一次网关」甩给用户
            self.log("计划缺 MAC，先自动解析一遍…", "info")
            self.target.autofill_macs(quiet=False)
            return
        if not plan.get("ok"):
            self.log("还不能开始：" + "；".join(plan.get("problems") or ["计划无效"]),
                     "err")
            return
        row = self.target.iface()
        if row is None or not row.get("device"):
            self.log("没有可用网卡", "err")
            return
        if not self.app.confirm(self._confirm_text(plan)):
            return
        argv = self._remote_poison_argv(plan)
        if argv and self.app.run_remote(argv, on_log=self.log,
                                        label="ARP 投毒（远端）"):
            return
        interval = self._number(self.v_interval.get(), 2.0)
        count = int(self._number(self.v_count.get(), 0))
        timing.set_value("arp.send_s", interval)
        if plan.get("forward"):
            self._forward_prev = ARP.forward_get()
            ok, note = ARP.forward_set(True)
            self.log(note, "done" if ok else "warn")
        self._dirs = list(plan["dirs"])
        self._stop.clear()
        self._poisoning = True
        self.run.set_running(True)
        self.run.set_progress("开始发送…", "#1f4e79")
        started = time.time()

        def tick(rounds, sent):
            if rounds % 5 and rounds != 1:
                return
            elapsed = time.time() - started
            self.app.bg.post(lambda: self.run.set_progress(
                "已发 %d 帧 / 第 %d 轮 / %.0f 秒" % (sent, rounds, elapsed), "#1f4e79"))

        self.app.bg.submit(
            lambda: ARP.poison(plan["dirs"], row["device"], row["mac"],
                               interval=interval, count=count,
                               stop_event=self._stop, on_tick=tick),
            on_done=self._poison_done, on_error=self._poison_error)

    def _missing_macs(self):
        """计划是否只差 MAC（是的话值得先自动解析再重算）。"""
        problems = (self._plan or {}).get("problems") or []
        return any("MAC" in one for one in problems)

    # ---- 远端等价命令（1.33.0） ------------------------------------------
    def _remote_poison_argv(self, plan, extra=()):
        """把**已经算好的计划**翻成 arp poison 参数：目标/场景/网卡/节奏全取自页面。

        写死示例 IP 的时代过去了：勾了 100 台就必须带 100 台，场景与网卡也得一致，
        否则远端与本地跑的根本不是同一件事。
        """
        victims = []
        for one in plan.get("dirs") or []:
            ip = (one.get("victim_ip") or "").strip()
            if ip and ip not in victims:
                victims.append(ip)
        if not victims:
            return []
        ctx = self.target.context()
        row = self.target.iface() or {}
        argv = ["arp", "poison", "--scene", self.scene.key(),
                "--victim", ",".join(victims)]
        if row.get("device"):
            argv += ["--iface", row["device"]]
        if ctx.get("gateway_ip"):
            argv += ["--gateway", ctx["gateway_ip"]]
        if ctx.get("gateway_mac"):
            argv += ["--gateway-mac", ctx["gateway_mac"]]
        if ctx.get("teacher_ip"):
            argv += ["--teacher", ctx["teacher_ip"]]
        if ctx.get("teacher_mac"):
            argv += ["--teacher-mac", ctx["teacher_mac"]]
        if ctx.get("custom_ip"):
            argv += ["--spoof", ctx["custom_ip"]]
        if ctx.get("custom_mac"):
            argv += ["--spoof-mac", ctx["custom_mac"]]
        argv += ["--interval", str(self._number(self.v_interval.get(), 2.0))]
        count = int(self._number(self.v_count.get(), 0))
        if count:
            argv += ["--count", str(count)]
        argv += list(extra)
        argv.append("--yes")
        return argv

    def _restore_remote(self, dirs, row):
        """远端恢复：每个被冒充的 IP 发一条 arp restore，受害机列表取自计划。"""
        victims, spoofs = [], {}
        for one in dirs:
            ip = (one.get("victim_ip") or "").strip()
            if ip and ip not in victims:
                victims.append(ip)
            spoof = (one.get("spoof_ip") or "").strip()
            if spoof:
                spoofs.setdefault(spoof, one.get("real_mac") or "")
        if not victims or not spoofs:
            self.log("计划里没有可恢复的方向", "warn")
            return
        self.log("远端恢复 %d 个方向（%d 个被冒充的地址）…"
                 % (len(dirs), len(spoofs)), "info")
        for spoof, real in sorted(spoofs.items()):
            argv = ["arp", "restore", "--victim", ",".join(victims),
                    "--spoof", spoof]
            if real:
                argv += ["--spoof-mac", real]
            if row.get("device"):
                argv += ["--iface", row["device"]]
            argv += ["--repeat", "3"]
            self.app.run_remote(argv, on_log=self.log,
                                label="恢复 ARP 缓存 %s" % spoof)
        self.run.set_progress("远端恢复已下发", "#1e7b34")

    def _confirm_text(self, plan):
        lines = [plan.get("summary", ""), ""]
        # 一次选 100+ 台时把每一步都列出来会把确认框顶出屏幕（现场反馈）。
        # 只列前 8 步 + 总数，完整清单留在页面的计划表里。
        steps = list(plan.get("steps") or [])
        lines.extend(steps[:8])
        if len(steps) > 8:
            lines.append("…共 %d 步（完整清单见左侧计划表）" % len(steps))
        lines.append("")
        lines.append(plan.get("restore_hint", ""))
        if plan.get("forward"):
            lines.append("中间人模式会打开本机内核转发（做完自动关回）。")
        lines.append("")
        lines.append("以下情况会让它无效：")
        for one in PLAN.LIMITS:
            lines.append("  · " + one)
        lines.append("")
        lines.append("继续？")
        return "\n".join(lines)

    @staticmethod
    def _number(text, default):
        try:
            return float(text)
        except (TypeError, ValueError):
            return default

    def _poison_done(self, sent):
        self._poisoning = False
        self.run.set_running(False)
        if self._stop.is_set():
            self.log("已停止，共发送 %s 帧。" % sent, "warn")
        else:
            self.log("投毒结束，共发送 %s 帧。" % sent, "done")
        if self.run.v_auto.get():
            self.restore()
        else:
            self.log("没开「停止后自动恢复」：请手动点「恢复」，否则对方要等缓存过期。",
                     "warn")
            self._restore_forward()
        self._recompute()

    def _poison_error(self, exc):
        self._poisoning = False
        self.run.set_running(False)
        self.log("投毒失败：%s" % exc, "err")
        self.run.set_progress("失败：%s" % exc, "#b00020")
        self._restore_forward()
        self._recompute()

    def stop(self):
        if not self._poisoning:
            return
        self._stop.set()
        self.run.set_progress("正在停止…", "#b26a00")

    def restore(self):
        dirs = self._dirs or (self._plan or {}).get("dirs") or []
        row = self.target.iface()
        if not dirs:
            self.log("没有需要恢复的方向（还没投过毒）", "warn")
            return
        if row is None:
            self.log("没有可用网卡，无法恢复", "err")
            return
        if self.app.executor.remote:
            self._restore_remote(dirs, row)
            return
        self.log("正在恢复 %d 个方向…" % len(dirs), "info")

        def work():
            return ARP.restore(dirs, row["device"],
                               on_log=lambda text: self.app.bg.post(
                                   lambda: self.log(text, "dim")))

        self.app.bg.submit(work, on_done=self._restore_done,
                           on_error=lambda exc: self.log("恢复失败：%s" % exc, "err"))

    def _restore_done(self, res):
        done, skipped = res
        self.log("恢复完成：%d 个方向已发回正确 MAC" % done, "done")
        if skipped:
            self.log("不知道 %s 的真实 MAC，这些方向只能等对方缓存过期"
                     % "、".join(skipped), "warn")
        self.run.set_progress("已恢复" if done else "没有可恢复的方向", "#1e7b34")
        self._restore_forward()

    def _restore_forward(self):
        if self._forward_prev is None:
            return
        want = bool(self._forward_prev)
        ok, note = ARP.forward_set(want)
        self.log("内核转发已还原：%s" % note if ok else "还原转发失败：%s" % note,
                 "dim" if ok else "warn")
        self._forward_prev = None

    def lab(self):
        out_path = self.v_out.get().strip() or "/tmp/arp_lab.json"
        keep = bool(self.v_keep.get())
        self.app.bg.submit(lambda: ARP.run_lab(out_path=out_path, keep=keep),
                           on_done=lambda code: self.log(
                               "实验结束 rc=%s（结果见 %s）" % (code, out_path),
                               "done" if code == 0 else "warn"),
                           on_error=lambda exc: self.log("实验失败：%s" % exc, "err"))

    def shutdown(self):
        """关窗兜底：停循环 + 尽力恢复。宁可多花几十毫秒，也不能把中毒的网络留下。"""
        self._stop.set()
        was_running = self._poisoning
        self._poisoning = False
        self._restore_forward()
        if not (was_running or self._dirs):
            return
        try:
            row = self.target.iface()
            if self._dirs and row and row.get("device"):
                ARP.restore(self._dirs, row["device"], repeat=2)
        except Exception as exc:
            sys.stderr.write("退出时恢复 ARP 失败: %s: %s\n" % (type(exc).__name__, exc))


__all__ = ["ArpTab"]
