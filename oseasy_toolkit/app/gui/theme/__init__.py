# -*- coding: utf-8 -*-
"""自绘 UI 主题控件集合：配色、标题栏、功能按钮、缩略图卡片与页签条。

控件按子模块导入（``theme.header`` / ``theme.tiles`` / ``theme.cards`` /
``theme.tabs`` / ``theme.palette``），本文件不提前导入子模块，避免包级循环依赖。
"""
from __future__ import annotations

__all__ = ["palette", "header", "tiles", "cards", "tabs", "controls",
           "notebook", "panels", "scroll", "table", "icons"]
