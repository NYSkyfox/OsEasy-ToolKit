# -*- coding: utf-8 -*-
"""图标式功能按钮与按钮行：彩色字牌 + 文字按钮，可复用。"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette

TILE_STYLE = "Theme.Tile.TButton"


def ensure_tile_style(widget):
    try:
        ttk.Style(widget).configure(TILE_STYLE, padding=(6, 2))
    except tk.TclError:
        pass


class IconTile(tk.Frame):
    """一个图标功能按钮：上方彩色字牌，下方按钮；command=None 时置灰。"""

    def __init__(self, parent, glyph, text, command=None,
                 color=palette.HEADER_MID,
                 disabled_color=palette.TILE_DISABLED,
                 bg=palette.CARD, border=palette.BORDER, family=None,
                 button_width=10):
        tk.Frame.__init__(self, parent, bg=bg, highlightbackground=border,
                          highlightthickness=1)
        self.enabled = command is not None
        self.command = command
        self.family = family or font_family(self) or "TkDefaultFont"
        self.bg = bg
        self.badge = tk.Label(
            self, text=glyph, width=2, height=1,
            bg=(color if self.enabled else disabled_color),
            fg="#ffffff", font=(self.family, 11, "bold"))
        self.badge.pack(side="top", pady=(4, 0))
        ensure_tile_style(self)
        self.button = ttk.Button(
            self, text=text, width=button_width, style=TILE_STYLE,
            command=(command if self.enabled else None),
            state=("normal" if self.enabled else "disabled"))
        self.button.pack(side="top", padx=4, pady=(2, 4))
        if self.enabled:
            self.configure(cursor="hand2")
            self.badge.configure(cursor="hand2")
            self.bind("<Button-1>", self._invoke)
            self.badge.bind("<Button-1>", self._invoke)

    def _invoke(self, _event=None):
        if self.enabled and self.command is not None:
            self.command()


class TileRow(tk.Frame):
    """一行 IconTile。items 每项为 (glyph, text, command|None, color)。"""

    def __init__(self, parent, items=(), bg=palette.SURFACE, family=None):
        tk.Frame.__init__(self, parent, bg=bg)
        self.bg = bg
        self.family = family
        self.tiles = []
        for item in items:
            self.add(*item)

    def add(self, glyph, text, command=None, color=None):
        tile = IconTile(
            self, glyph, text, command=command,
            color=(color or palette.HEADER_MID), bg=palette.CARD,
            border=palette.BORDER, family=self.family)
        tile.pack(side="left", padx=3, pady=1)
        self.tiles.append(tile)
        return tile


__all__ = ["TILE_STYLE", "ensure_tile_style", "IconTile", "TileRow"]
