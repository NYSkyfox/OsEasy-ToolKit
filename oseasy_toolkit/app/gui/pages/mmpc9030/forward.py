# -*- coding: utf-8 -*-
"""9030 页：只剩命令页（1.29.1 起 SYSTEM Agent 拆到独立的「远程控制」页）。

为什么拆：Agent 已经不是「9030 命令的附属功能」了 —— 它有自己的共享通道、多目标
编排、断线恢复，后续还要给工具箱**所有**功能提供「在远端执行」的能力。挂在 9030
的子页签里既不好找，也让两条互不相干的链路互相拖累（拆开后 9030 页不再 import
整个 agent 包，启动更快）。

本类保留全部旧名字做转发：gui_smoke 与 tools/dev/ 的截图脚本按 app.mmpc.agent_panel
这类路径取控件，所以 nb 指向**顶层** notebook、agent_tab 指向「远程控制」页 ——
老写法 tab.nb.select(tab.agent_tab) 仍然表示「切到 Agent 页」。
"""
from __future__ import annotations

from tkinter import ttk

from oseasy_toolkit.app.gui.pages.mmpc9030.pane import _Mmpc9030Pane


class ForwardMixin(object):
    """
    对外转发层：方法名保持旧接口，实现在 pane / agent 页里。

    58 个别名方法以前全堆在 Mmpc9030Tab 里，看上去这个类有 58 项能力，
    实际 44 项只是转发；装配逻辑因此很难看清（1.34.0 拆出来）。
    """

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
