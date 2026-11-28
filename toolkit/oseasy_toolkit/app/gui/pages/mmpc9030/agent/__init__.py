# -*- coding: utf-8 -*-
"""SYSTEM Agent 页包：外壳（tab）+ 命令终端 / 文件浏览 / 会话日志三个子页。

三层结构对应界面三层：
    Mmpc9030Tab        9030 页（Notebook：命令页 + Agent 页）
      AgentPanel       ← 本包的 tab.py
        命令终端 / 文件浏览 / 会话日志  ← 本包的三个子页类
"""
from oseasy_toolkit.app.gui.pages.mmpc9030.agent.tab import AgentPanel

__all__ = ["AgentPanel"]
