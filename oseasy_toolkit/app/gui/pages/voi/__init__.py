# -*- coding: utf-8 -*-
"""VOI 还原模式页。

    tab.py      容器：客户端目录 + 四个子页 + 共用日志
    state.py    概览：驱动/权限/OS 信息/逐盘表/导出 dump/退出编辑模式
    mode.py     还原模式：选盘、选方式、预览、写入、备份回滚
    policy.py   策略与补丁：serveraddr（只读）、DLL 补丁
    tools.py    组件与日志：服务状态、重启 VOI 客户端、日志查看
"""
from __future__ import annotations

from oseasy_toolkit.app.gui.pages.voi.tab import VoiTab

__all__ = ["VoiTab"]
