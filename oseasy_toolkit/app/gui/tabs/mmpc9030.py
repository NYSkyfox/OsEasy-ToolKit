# -*- coding: utf-8 -*-
"""9030 网络页签：命令页（UdpBatchTab 子类）与 SYSTEM Agent 页的装配容器。"""
from __future__ import annotations

import threading
import time
from tkinter import ttk

from oseasy_toolkit.domain.commands import mmpc9030 as M
from oseasy_toolkit.features import mmpc9030 as S
from oseasy_toolkit.app.gui.tabs.agent import AgentPanel
from oseasy_toolkit.app.gui.tabs.base_udp import UdpBatchTab


class _Mmpc9030Pane(UdpBatchTab):
    """9030 命令页：共用三栏 + 「预设组合」区域（R54 之前是 Mmpc9030Tab 的一部分）。"""

    PRESET_LABELS = (("probe", "安全探测"), ("exit-student", "学生端退出"),
                     ("restore", "恢复守护"), ("verify-system", "SYSTEM 验证"),
                     ("stop-net-control", "停止网络管控"))

    def __init__(self, parent, app):
        # 预设运行状态要先于基类 _build（子类钩子会被基类构造过程调用）
        self._preset_busy = False
        self._preset_stop = threading.Event()
        self._preset_t0 = None
        # 端口来自服务层（catalog 只有命令目录，没有 UDP_PORT）；
        # 预设执行走 S.run_preset_many(port=S.UDP_PORT)，仍与旧行为一致。
        UdpBatchTab.__init__(self, parent, app, port=S.UDP_PORT,
                             catalog=M, payload_api=S, kind_label="9030")
        self.timeout = 1.5

    def _build_center_extra(self, mid, row):
        """预设组合置顶：一键组合优先于单条参数。返回占用的行数。"""
        preset_box = ttk.LabelFrame(mid, text="预设组合", padding=4)
        preset_box.grid(row=row, column=0, sticky="we")
        self.preset_buttons = {}
        for i, (key, label) in enumerate(self.PRESET_LABELS):
            btn = ttk.Button(preset_box, text=label,
                             command=lambda k=key: self.run_preset(k))
            btn.grid(row=i // 3, column=i % 3, sticky="we", padx=2, pady=1)
            self.preset_buttons[key] = btn
        self.btn_preset_stop = ttk.Button(preset_box, text="停止预设",
                                          command=self.stop_preset, state="disabled")
        self.btn_preset_stop.grid(row=1, column=2, sticky="we", padx=2, pady=1)
        for col in range(3):
            preset_box.columnconfigure(col, weight=1)
        return 1

    def shutdown(self):
        """退出钩子（R36）：通知预设组合的循环停下。"""
        self._preset_stop.set()
        UdpBatchTab.shutdown(self)

    # ---- 预设组合 ------------------------------------------------------
    def run_preset(self, key):
        preset = M.preset(key)
        if preset is None:
            self.log.log("未知预设: %s" % key, "err")
            return
        if self._preset_busy:
            self.log.log("上一组预设仍在执行，请先等待或点“停止预设”", "warn")
            return
        if not self._guard(preset.get("risk", "中")):
            return
        if preset.get("confirm") and not self.app.confirm(preset["confirm"]):
            return
        targets = self._batch_targets()
        if not targets:
            self.log.log("没有目标（填写上方目标或批量）", "err")
            return
        self._preset_busy = True
        self._preset_stop.clear()
        for b in self.preset_buttons.values():
            b.state(["disabled"])
        self.btn_preset_stop.state(["!disabled"])
        self.log.log("预设「%s」开始：%d 个目标，%d 个步骤" % (
            preset["name"], len(targets), len(preset["steps"])), "head")

        workers = self._batch_workers()
        nsteps = len(preset["steps"])
        self._preset_t0 = time.time()
        self.log.log("并发 %d（同机步骤仍严格按序）" % workers, "info")

        def work():
            return S.run_preset_many(
                preset, targets, port=S.UDP_PORT, timeout=1.5, workers=workers,
                stop_event=self._preset_stop,
                on_step=lambda host, idx, step, res:
                self._preset_step(host, idx, nsteps, step, res),
                on_progress=lambda d, t: self._preset_progress(preset, d, t))
        self.app.bg.submit(work, on_done=lambda out: self._preset_done(preset, out),
                           on_error=lambda exc: self._preset_error(exc))

    def _preset_progress(self, preset, done, total):
        def show():
            try:
                self.lbl_batch.config(text="预设「%s」已完成 %d/%d 台" % (
                    preset["name"], done, total))
            except Exception:
                pass
        self.app.bg.post(show)

    def _preset_step(self, host, idx, n, step, res):
        head = "  → %s [%d/%d] %s" % (host, idx + 1, n, step["type"])
        if res["error"]:
            self.app.bg.post(lambda: self.log.log(head + "  失败: " + res["error"], "err"))
            return
        self.app.bg.post(lambda: self.log.log(head, "info"))
        for rep in res["replies"]:
            text = "     ← %s %r" % (rep["from"], rep["text"])
            self.app.bg.post(lambda t=text: self.log.log(t, "done"))

    def _preset_done(self, preset, out):
        stopped = self._preset_stop.is_set()
        self._preset_busy = False
        self._preset_stop.clear()
        for b in self.preset_buttons.values():
            b.state(["!disabled"])
        self.btn_preset_stop.state(["disabled"])
        hosts = len(out)
        steps = sum(len(rows) for _h, rows in out)
        fails = sum(1 for _h, rows in out for _s, r in rows if r["error"])
        cost = ""
        if getattr(self, "_preset_t0", None):
            cost = "，耗时 %.1f s" % (time.time() - self._preset_t0)
            self._preset_t0 = None
        self.log.log("预设「%s」完成：%d 台，%d 条报文，失败 %d%s%s" % (
            preset["name"], hosts, steps, fails, cost,
            "（已停止）" if stopped else ""),
            "done" if not fails else "warn")

    def _preset_error(self, exc):
        self._preset_busy = False
        for b in self.preset_buttons.values():
            b.state(["!disabled"])
        self.btn_preset_stop.state(["disabled"])
        self.log.log("预设执行失败: %s" % exc, "err")

    def stop_preset(self):
        self._preset_stop.set()
        self.log.log("已请求停止预设…", "warn")



class Mmpc9030Tab(ttk.Frame):
    """9030 页：命令页（_Mmpc9030Pane）+ SYSTEM Agent 页（AgentPanel）的装配容器。

    本类只做三件事：装 Notebook、把两个子页挂进去、把子页的公开属性/方法按旧路径在这一层
    保留（gui_smoke 与外部脚本都直接用 app.mmpc.v_target / app.mmpc._select_cmd 这种路径
    访问）。状态全部留在子页里：本层只做显式转发，不保存第二份，也不会出现两处不同步。
    """

    # 命令终端的预设命令（gui_smoke 直接读 atab.AGENT_PRESETS）
    AGENT_PRESETS = AgentPanel.AGENT_PRESETS

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=4)
        self.app = app
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        # 命令页的 padding 由 UdpBatchTab 自己给，这里不再叠加
        self.cmd_tab = ttk.Frame(self.nb)
        self.agent_tab = ttk.Frame(self.nb, padding=4)
        self.nb.add(self.cmd_tab, text="9030 命令")
        self.nb.add(self.agent_tab, text="SYSTEM Agent")
        self.pane = _Mmpc9030Pane(self.cmd_tab, app)
        self.pane.pack(fill="both", expand=True)
        # Agent 面板与命令页共享三样东西：命令页日志、授权勾选、目标初值
        self.agent_panel = AgentPanel(self.agent_tab, app, self.pane.log,
                                      auth_var=self.pane.v_auth,
                                      initial_host=self._initial_host())
        self.agent_panel.pack(fill="both", expand=True)

    def _initial_host(self):
        """Agent 页「目标」初值：命令页「目标/批量」里的第一个。"""
        try:
            return (self.pane._targets() or [""])[0]
        except Exception:
            return ""

    def shutdown(self):
        """退出钩子（R36）：先停 Agent 面板（连接/会话/心跳），再停命令页的预设组合。"""
        self.agent_panel.shutdown()
        self.pane.shutdown()

    # ================= 命令页属性（转发到 pane） =================
    # 显式 property 取代原来的别名表与 setattr 复制：静态可查、IDE 可跳转、可单点修改。
    v_target = property(lambda self: self.pane.v_target)          # 目标/批量（同一变量）
    v_batch = property(lambda self: self.pane.v_batch)            # 旧名：批量目标
    v_host = property(lambda self: self.pane.v_host)              # 旧名：单发目标
    v_workers = property(lambda self: self.pane.v_workers)        # 批量并发
    v_auth = property(lambda self: self.pane.v_auth)              # 「已获授权」
    v_want = property(lambda self: self.pane.v_want)              # 「等待回包」
    e_target = property(lambda self: self.pane.e_target)
    e_workers = property(lambda self: self.pane.e_workers)
    lbl_batch = property(lambda self: self.pane.lbl_batch)
    table = property(lambda self: self.pane.table)
    form_holder = property(lambda self: self.pane.form_holder)
    preview = property(lambda self: self.pane.preview)
    v_preview = property(lambda self: self.pane.v_preview)
    lbl_size = property(lambda self: self.pane.lbl_size)
    log = property(lambda self: self.pane.log)
    preset_buttons = property(lambda self: self.pane.preset_buttons)
    btn_preset_stop = property(lambda self: self.pane.btn_preset_stop)

    @property
    def form(self):
        """当前命令的表单容器（每次选命令都会重建，所以用属性代理）。"""
        return self.pane.form

    @property
    def current(self):
        """当前命令（同上，随选择变化）。"""
        return self.pane.current

    # ================= Agent 面板属性（转发到 AgentPanel） =================
    agent_nb = property(lambda self: self.agent_panel.agent_nb)
    v_ahost = property(lambda self: self.agent_panel.v_ahost)
    v_mode = property(lambda self: self.agent_panel.v_mode)
    cb_mode = property(lambda self: self.agent_panel.cb_mode)
    v_interp = property(lambda self: self.agent_panel.v_interp)
    cb_interp = property(lambda self: self.agent_panel.cb_interp)
    lbl_mode_hint = property(lambda self: self.agent_panel.lbl_mode_hint)
    # 目标机 python 的绝对路径与探测（PY 模式在 SYSTEM 里常找不到 PATH 上的 python）
    v_py_exe = property(lambda self: self.agent_panel.v_py_exe)
    e_py_exe = property(lambda self: self.agent_panel.e_py_exe)
    btn_probe = property(lambda self: self.agent_panel.btn_probe)
    lbl_exe_hint = property(lambda self: self.agent_panel.lbl_exe_hint)
    v_ps_fallback = property(lambda self: self.agent_panel.v_ps_fallback)
    chk_ps_fallback = property(lambda self: self.agent_panel.chk_ps_fallback)
    v_auto_port = property(lambda self: self.agent_panel.v_auto_port)
    v_http = property(lambda self: self.agent_panel.v_http)
    v_rev = property(lambda self: self.agent_panel.v_rev)
    v_wait = property(lambda self: self.agent_panel.v_wait)
    lbl_ports = property(lambda self: self.agent_panel.lbl_ports)
    btn_deploy = property(lambda self: self.agent_panel.btn_deploy)
    btn_cancel = property(lambda self: self.agent_panel.btn_cancel)
    btn_bye = property(lambda self: self.agent_panel.btn_bye)
    lbl_state = property(lambda self: self.agent_panel.lbl_state)
    out_text = property(lambda self: self.agent_panel.out_text)
    tree_files = property(lambda self: self.agent_panel.tree_files)
    e_path = property(lambda self: self.agent_panel.e_path)
    v_remote_path = property(lambda self: self.agent_panel.v_remote_path)
    lbl_files = property(lambda self: self.agent_panel.lbl_files)
    alog = property(lambda self: self.agent_panel.alog)
    prog = property(lambda self: self.agent_panel.prog)
    lbl_xfer = property(lambda self: self.agent_panel.lbl_xfer)
    v_preset = property(lambda self: self.agent_panel.v_preset)
    cb_preset = property(lambda self: self.agent_panel.cb_preset)
    v_cmd = property(lambda self: self.agent_panel.v_cmd)
    e_cmd = property(lambda self: self.agent_panel.e_cmd)
    e_http = property(lambda self: self.agent_panel.e_http)
    e_rev = property(lambda self: self.agent_panel.e_rev)
    e_wait = property(lambda self: self.agent_panel.e_wait)
    agent_files_tab = property(lambda self: self.agent_panel.agent_files_tab)
    _hist = property(lambda self: self.agent_panel._hist)
    _entries = property(lambda self: self.agent_panel._entries)
    _cur_path = property(lambda self: self.agent_panel._cur_path)

    @property
    def agent(self):
        """当前在线的 Agent 连接（由 Agent 面板持有）。"""
        return self.agent_panel.agent

    @agent.setter
    def agent(self, value):
        self.agent_panel.agent = value

    @property
    def session(self):
        """投放用的 AgentSession（由 Agent 面板持有）。"""
        return self.agent_panel.session

    @session.setter
    def session(self, value):
        self.agent_panel.session = value

    @property
    def _ask(self):
        """输入框对话框：gui_smoke 会整体替换它（atab._ask = lambda ...），所以必须可写。"""
        return self.agent_panel._ask

    @_ask.setter
    def _ask(self, value):
        self.agent_panel._ask = value

    # ================= 命令页方法（转发到 pane） =================
    def _select_cmd(self, *args, **kwargs):
        """按命令目录重建参数表单与预览。"""
        return self.pane._select_cmd(*args, **kwargs)

    def _select(self, *args, **kwargs):
        """旧名保留：8045 页与外部脚本曾用 _select。"""
        return self.pane._select(*args, **kwargs)

    def _refresh_preview(self, *args, **kwargs):
        """重算报文预览与大小校验。"""
        return self.pane._refresh_preview(*args, **kwargs)

    def _preview(self, *args, **kwargs):
        """旧名保留：8045 页外部引用。"""
        return self.pane._preview(*args, **kwargs)

    def _targets(self, *args, **kwargs):
        """解析「目标/批量」输入框里的全部目标。"""
        return self.pane._targets(*args, **kwargs)

    def _batch_targets(self, *args, **kwargs):
        """批量发送的目标列表。"""
        return self.pane._batch_targets(*args, **kwargs)

    def _batch_workers(self, *args, **kwargs):
        """批量并发数（含取值钳制）。"""
        return self.pane._batch_workers(*args, **kwargs)

    def _guard(self, *args, **kwargs):
        """高危命令的授权校验。"""
        return self.pane._guard(*args, **kwargs)

    def _update_batch_hint(self, *args, **kwargs):
        """刷新「目标/批量」下方的提示文案。"""
        return self.pane._update_batch_hint(*args, **kwargs)

    def _first_target(self, *args, **kwargs):
        """单发/探针取第一个目标。"""
        return self.pane._first_target(*args, **kwargs)

    def _current_obj(self, *args, **kwargs):
        """按当前表单构建报文对象。"""
        return self.pane._current_obj(*args, **kwargs)

    def send_current(self, *args, **kwargs):
        """发送到第一个目标。"""
        return self.pane.send_current(*args, **kwargs)

    def send(self, *args, **kwargs):
        """旧名保留：8045 页用「发送」。"""
        return self.pane.send(*args, **kwargs)

    def send_batch(self, *args, **kwargs):
        """批量发送到全部目标。"""
        return self.pane.send_batch(*args, **kwargs)

    def scan_lan(self, *args, **kwargs):
        """扫描局域网并回填目标。"""
        return self.pane.scan_lan(*args, **kwargs)

    def run_preset(self, *args, **kwargs):
        """执行一组预设组合。"""
        return self.pane.run_preset(*args, **kwargs)

    def stop_preset(self, *args, **kwargs):
        """请求停止正在执行的预设组合。"""
        return self.pane.stop_preset(*args, **kwargs)

    # ================= Agent 面板方法（转发到 AgentPanel） =================
    def deploy(self, *args, **kwargs):
        """投放 Agent。"""
        return self.agent_panel.deploy(*args, **kwargs)

    def cancel_deploy(self, *args, **kwargs):
        """取消投放并关闭本地服务。"""
        return self.agent_panel.cancel_deploy(*args, **kwargs)

    def disconnect(self, *args, **kwargs):
        """断开 Agent 连接。"""
        return self.agent_panel.disconnect(*args, **kwargs)

    def _mode(self, *args, **kwargs):
        """目标端模式（python / powershell）。"""
        return self.agent_panel._mode(*args, **kwargs)

    def _mode_changed(self, *args, **kwargs):
        """目标端模式切换后的界面联动。"""
        return self.agent_panel._mode_changed(*args, **kwargs)

    def _py_exe(self, *args, **kwargs):
        """目标机 python 的绝对路径（空 = 按解释器名走 PATH）。"""
        return self.agent_panel._py_exe(*args, **kwargs)

    def probe_python(self, *args, **kwargs):
        """下发「探测目标机 python」把结果写到目标机文本文件。"""
        return self.agent_panel.probe_python(*args, **kwargs)

    def _agent_ready(self, *args, **kwargs):
        """Agent 反连成功（投放线程回调，转主线程）。"""
        return self.agent_panel._agent_ready(*args, **kwargs)

    def _refresh(self, *args, **kwargs):
        """刷新远端文件列表。"""
        return self.agent_panel._refresh(*args, **kwargs)

    def _up_dir(self, *args, **kwargs):
        """返回上级目录。"""
        return self.agent_panel._up_dir(*args, **kwargs)

    def _open_selected(self, *args, **kwargs):
        """打开/下载选中的远端条目。"""
        return self.agent_panel._open_selected(*args, **kwargs)

    def _upload(self, *args, **kwargs):
        """上传本地文件到当前远端目录。"""
        return self.agent_panel._upload(*args, **kwargs)

    def _mkdir(self, *args, **kwargs):
        """在远端新建目录。"""
        return self.agent_panel._mkdir(*args, **kwargs)

    def _delete(self, *args, **kwargs):
        """删除选中的远端条目。"""
        return self.agent_panel._delete(*args, **kwargs)

    def _shot(self, *args, **kwargs):
        """远端截图并保存。"""
        return self.agent_panel._shot(*args, **kwargs)

    def _exec(self, *args, **kwargs):
        """执行命令终端里的命令。"""
        return self.agent_panel._exec(*args, **kwargs)

    def _hist_up(self, *args, **kwargs):
        """命令历史：上一条。"""
        return self.agent_panel._hist_up(*args, **kwargs)

    def _hist_down(self, *args, **kwargs):
        """命令历史：下一条。"""
        return self.agent_panel._hist_down(*args, **kwargs)

    def _preset_pick(self, *args, **kwargs):
        """选中预设命令后填入输入框。"""
        return self.agent_panel._preset_pick(*args, **kwargs)
