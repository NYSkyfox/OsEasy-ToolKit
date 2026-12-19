# -*- coding: utf-8 -*-
"""图标式功能按钮与按钮行：彩色字牌 + 文字按钮，统一主题风格。"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.app.gui.theme.controls import ThemeButton
from oseasy_toolkit.app.gui.theme.icons import load_icon

#: 兼容旧引用：旧版本里 IconTile 用 ttk.Button 样式名，现在按钮为自绘
TILE_STYLE = "Theme.Tile.TButton"


def ensure_tile_style(_widget=None):
    """保留旧接口；自绘按钮不依赖 ttk.Style。"""
    return None


class IconTile(tk.Frame):
    """一个图标功能按钮：上方图标字牌，下方文字按钮；command=None 时置灰。

    glyph 参数现在传主题图标名（theme/icons.py）；找不到图标文件时退回
    原来的汉字字牌（单字符 glyph 或功能名首字），方便外部继续按旧方式使用。
    """

    def __init__(self, parent, glyph, text, command=None,
                 color=PAL.PRIMARY,
                 disabled_color=PAL.TILE_DISABLED,
                 bg=PAL.CARD, border=PAL.BORDER, family=None,
                 button_width=10):
        tk.Frame.__init__(self, parent, bg=bg, highlightbackground=border,
                          highlightthickness=1, bd=0)
        self.enabled = command is not None
        self.command = command
        self.family = family or font_family(parent) or "TkDefaultFont"
        self.bg = bg
        self.border = border
        if not self.enabled:
            self.configure(bg="#f7fafd", highlightbackground="#e0e8f3")
        badge_bg = color if self.enabled else disabled_color
        self.photo = load_icon(glyph, self) if glyph else None
        if self.photo is not None:
            self.badge = tk.Label(
                self, image=self.photo, bg=badge_bg, bd=0, padx=3, pady=3)
        else:
            fallback = glyph if len(str(glyph)) <= 2 else text[:1]
            self.badge = tk.Label(
                self, text=fallback, width=2, height=1, bg=badge_bg,
                fg="#ffffff", font=(self.family, 11, "bold"), padx=4, pady=1)
        self.badge.pack(side="top", pady=(7, 2))
        self.button = ThemeButton(
            self, text=text, command=(command if self.enabled else None),
            variant="quiet", width=button_width, padx=4, pady=3,
            family=self.family,
            state=("normal" if self.enabled else "disabled"))
        if not self.enabled:
            self.button.configure(bg="#f7fafd")
        self.button.pack(side="top", padx=4, pady=(0, 5))
        if self.enabled:
            self.configure(cursor="hand2")
            self.badge.configure(cursor="hand2")
            self.bind("<Button-1>", self._invoke)
            self.badge.bind("<Button-1>", self._invoke)
            self.bind("<Enter>", self._on_enter)
            self.bind("<Leave>", self._on_leave)
        else:
            self.button.configure(cursor="")

    def _invoke(self, _event=None):
        if self.enabled and self.command is not None:
            self.command()

    def _on_enter(self, _event=None):
        self.configure(highlightbackground=PAL.BORDER_STRONG)

    def _on_leave(self, _event=None):
        self.configure(highlightbackground=self.border)


class TileRow(tk.Frame):
    """一行 IconTile。items 每项为 (glyph, text, command|None, color)。"""

    def __init__(self, parent, items=(), bg=PAL.SURFACE, family=None):
        tk.Frame.__init__(self, parent, bg=bg)
        self.bg = bg
        self.family = family
        self.tiles = []
        for item in items:
            self.add(*item)

    def add(self, glyph, text, command=None, color=None):
        tile = IconTile(
            self, glyph, text, command=command,
            color=(color or PAL.PRIMARY), bg=PAL.CARD,
            border=PAL.BORDER, family=self.family)
        tile.pack(side="left", padx=3, pady=1)
        self.tiles.append(tile)
        return tile


__all__ = ["TILE_STYLE", "ensure_tile_style", "IconTile", "TileRow"]
