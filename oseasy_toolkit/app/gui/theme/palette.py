# -*- coding: utf-8 -*-
"""自绘 UI 的基础配色。

以后整套 Tk UI 改自绘时，颜色统一从这里取；单个控件也可以在构造参数里覆盖。
"""
from __future__ import annotations

# 深色标题栏 / 功能区
HEADER_BG = "#174a8b"
HEADER_DARK = "#103a70"
HEADER_MID = "#2562a8"
HEADER_SUB = "#b9d2f2"
HEADER_LABEL = "#dbe9fb"
HEADER_STATE = "#c8d8ef"

# 浅色工作区
SURFACE = "#eaf1fb"
PANEL = "#e5ecf6"
CARD = "#ffffff"
BORDER = "#c4d4ea"
ACCENT = "#fb712d"
SELECT_BG = "#fff4ea"
TEXT = "#1f2d3d"
MUTED = "#6b7c93"
ONLINE = "#1e8e46"
WARN = "#b7791f"
TILE_DISABLED = "#b7c4d6"

__all__ = ["HEADER_BG", "HEADER_DARK", "HEADER_MID", "HEADER_SUB",
           "HEADER_LABEL", "HEADER_STATE", "SURFACE", "PANEL", "CARD",
           "BORDER", "ACCENT", "SELECT_BG", "TEXT", "MUTED", "ONLINE",
           "WARN", "TILE_DISABLED"]
