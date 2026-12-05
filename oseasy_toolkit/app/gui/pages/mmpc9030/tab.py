# -*- coding: utf-8 -*-
"""9030 页装配容器：命令子页 + SYSTEM Agent 子页。"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.app.gui.pages.mmpc9030.agent import AgentPanel
from oseasy_toolkit.app.gui.pages.mmpc9030.pane import _Mmpc9030Pane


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
    # 1.28.3：工作区页签栏（自绘）。page_tabs 是本名，agent_nb 是兼容名
    page_tabs = property(lambda self: self.agent_panel.page_tabs)
    overview_page = property(lambda self: self.agent_panel.overview_page)
    lbl_pages = property(lambda self: self.agent_panel.lbl_pages)
    v_ahost = property(lambda self: self.agent_panel.v_ahost)
    v_mode = property(lambda self: self.agent_panel.v_mode)
    cb_mode = property(lambda self: self.agent_panel.cb_mode)
    v_interp = property(lambda self: self.agent_panel.v_interp)
    cb_interp = property(lambda self: self.agent_panel.cb_interp)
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
    # 1.26.0：端口信息改成折叠区的摘要行（不再单独占一个 label）
    lbl_summary = property(lambda self: self.agent_panel.lbl_summary)
    chk_adv = property(lambda self: self.agent_panel.chk_adv)
    adv = property(lambda self: self.agent_panel.adv)
    v_adv = property(lambda self: self.agent_panel.v_adv)
    split = property(lambda self: self.agent_panel.split)
    e_ahost = property(lambda self: self.agent_panel.e_ahost)
    btn_deploy = property(lambda self: self.agent_panel.btn_deploy)
    btn_cancel = property(lambda self: self.agent_panel.btn_cancel)
    btn_bye = property(lambda self: self.agent_panel.btn_bye)
    lbl_state = property(lambda self: self.agent_panel.lbl_state)
    out_text = property(lambda self: self.agent_panel.ensure_page("cmd").out_text)
    tree_files = property(lambda self: self.agent_panel.ensure_page("files").tree)
    e_path = property(lambda self: self.agent_panel.ensure_page("files").e_path)
    v_remote_path = property(lambda self: self.agent_panel.ensure_page("files").v_remote_path)
    lbl_files = property(lambda self: self.agent_panel.ensure_page("files").lbl)
    alog = property(lambda self: self.agent_panel.alog)
    prog = property(lambda self: self.agent_panel.prog)
    lbl_xfer = property(lambda self: self.agent_panel.lbl_xfer)
    v_preset = property(lambda self: self.agent_panel.ensure_page("cmd").v_preset)
    cb_preset = property(lambda self: self.agent_panel.ensure_page("cmd").cb_preset)
    v_cmd = property(lambda self: self.agent_panel.ensure_page("cmd").v_cmd)
    e_cmd = property(lambda self: self.agent_panel.ensure_page("cmd").e_cmd)
    e_http = property(lambda self: self.agent_panel.e_http)
    e_rev = property(lambda self: self.agent_panel.e_rev)
    e_wait = property(lambda self: self.agent_panel.e_wait)
    # ---- 多目标（1.28.0）：左侧目标列表与当前目标的工作区 ----
    tree_targets = property(lambda self: self.agent_panel.tree_targets)
    btn_all_bye = property(lambda self: self.agent_panel.btn_all_bye)
    btn_close_target = property(lambda self: self.agent_panel.btn_close_target)
    outer = property(lambda self: self.agent_panel.outer)
    log_page = property(lambda self: self.agent_panel.log_page)
    targets = property(lambda self: self.agent_panel._targets)
    agent_files_tab = property(lambda self: self.agent_panel.files_page)
    _hist = property(lambda self: self.agent_panel.ensure_page("cmd")._hist)
    _entries = property(lambda self: self.agent_panel.ensure_page("files")._entries)
    _cur_path = property(lambda self: self.agent_panel.ensure_page("files")._cur_path)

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
        """输入框对话框（外部脚本会整体替换它，所以必须可写）。

        实际实现是 AgentPanel.ask()；赋值时整体换掉那个方法，
        子页通过 host.ask(...) 调用，因此替换对所有子页同时生效。
        """
        return self.agent_panel.ask

    @_ask.setter
    def _ask(self, value):
        self.agent_panel.ask = value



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

    # ---- 多目标（1.28.0）----
    @property
    def current_target(self):
        """左侧选中的目标（TargetView）；没有目标时返回 None。"""
        return self.agent_panel._view

    def disconnect_all(self, *args, **kwargs):
        """断开全部目标，但保留列表条目。"""
        return self.agent_panel.disconnect_all(*args, **kwargs)

    def close_current(self, *args, **kwargs):
        """断开并移除当前目标（页签/日志/服务一并收掉）。"""
        return self.agent_panel.close_current(*args, **kwargs)

    def _new_target(self, *args, **kwargs):
        """新建一个目标条目并切过去。"""
        return self.agent_panel._new_target(*args, **kwargs)

    def _select_target(self, *args, **kwargs):
        """切换右侧显示的目标。"""
        return self.agent_panel._select_target(*args, **kwargs)

    # ---- 文件浏览（实现在 AgentPanel.files_page）----
    # 拆分后文件操作搬到了 files_page，AgentPanel 上不再有这些方法。
    # 这一层是兼容门面：旧调用点（外部脚本、回归测试）按 9030 页取名字，
    # 必须继续可用，所以逐条转发到真正持有实现的子页。
    def _refresh(self, *args, **kwargs):
        """刷新远端文件列表。"""
        return self.agent_panel.ensure_page("files").refresh(*args, **kwargs)

    def _up_dir(self, *args, **kwargs):
        """返回上级目录。"""
        return self.agent_panel.ensure_page("files").up_dir(*args, **kwargs)

    def _open_selected(self, *args, **kwargs):
        """打开/下载选中的远端条目。"""
        return self.agent_panel.ensure_page("files")._open_selected(*args, **kwargs)

    def _download(self, *args, **kwargs):
        """下载选中的远端条目。"""
        return self.agent_panel.ensure_page("files").download(*args, **kwargs)

    def _upload(self, *args, **kwargs):
        """上传本地文件到当前远端目录。"""
        return self.agent_panel.ensure_page("files").upload(*args, **kwargs)

    def _mkdir(self, *args, **kwargs):
        """在远端新建目录。"""
        return self.agent_panel.ensure_page("files").mkdir(*args, **kwargs)

    def _rename(self, *args, **kwargs):
        """重命名选中的远端条目。"""
        return self.agent_panel.ensure_page("files").rename(*args, **kwargs)

    def _copy_to(self, *args, **kwargs):
        """复制选中的远端条目到目标目录。"""
        return self.agent_panel.ensure_page("files").copy_to(*args, **kwargs)

    def _delete(self, *args, **kwargs):
        """删除选中的远端条目。"""
        return self.agent_panel.ensure_page("files").delete(*args, **kwargs)

    def _shot(self, *args, **kwargs):
        """远端截图并保存。"""
        return self.agent_panel.ensure_page("files").shot(*args, **kwargs)

    def _copy_remote(self, *args, **kwargs):
        """复制选中条目的远端路径到剪贴板。"""
        return self.agent_panel.ensure_page("files").copy_remote(*args, **kwargs)

    # ---- 命令终端（实现在 AgentPanel.cmd_page）----
    def _exec(self, *args, **kwargs):
        """执行命令终端里的命令。"""
        return self.agent_panel.ensure_page("cmd")._exec(*args, **kwargs)

    def _hist_up(self, *args, **kwargs):
        """命令历史：上一条。"""
        return self.agent_panel.ensure_page("cmd")._hist_up(*args, **kwargs)

    def _hist_down(self, *args, **kwargs):
        """命令历史：下一条。"""
        return self.agent_panel.ensure_page("cmd")._hist_down(*args, **kwargs)

    def _preset_pick(self, *args, **kwargs):
        """选中预设命令后填入输入框。"""
        return self.agent_panel.ensure_page("cmd")._preset_pick(*args, **kwargs)
