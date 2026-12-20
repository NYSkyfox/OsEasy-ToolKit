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

    icon 为主题图标名（theme/icons.py 从 OsEasy skin 读取）；读不到时回退到
    glyph 给的汉字字牌（例如「会」「屏」「控」），再没有就取功能名首字。
    """

    def __init__(self, parent, icon, text, command=None,
                 color=PAL.PRIMARY,
                 disabled_color=PAL.TILE_DISABLED,
                 bg=PAL.CARD, border=PAL.BORDER, family=None,
                 button_width=10, glyph=None, bare_icon=False,
                 tint_by_color=False):
        tk.Frame.__init__(self, parent, bg=bg, highlightbackground=border,
                          highlightthickness=1, bd=0)
        self.enabled = command is not None
        self.command = command
        self.family = family or font_family(parent) or "TkDefaultFont"
        self.bg = bg
        self.border = border
        if not self.enabled:
            self.configure(bg="#f7fafd", highlightbackground="#e0e8f3")
        tint = (color if self.enabled else disabled_color) \
            if tint_by_color else None
        self.photo = load_icon(icon, self, tint_color=tint) if icon else None
        if bare_icon and self.photo is not None:
            # 原始皮肤图标自带颜色：直接展示，不再叠彩色方块底
            badge_bg = bg if self.enabled else "#f7fafd"
        else:
            badge_bg = color if self.enabled else disabled_color
        self.badge = tk.Frame(self, width=30, height=30, bg=badge_bg, bd=0,
                              highlightthickness=0)
        self.badge.pack_propagate(False)
        self.badge.pack(side="top", pady=(7, 2))
        if self.photo is not None:
            self.badge_content = tk.Label(
                self.badge, image=self.photo, bg=badge_bg, bd=0)
        else:
            fallback = glyph or (icon if len(str(icon)) <= 2 else text[:1])
            self.badge_content = tk.Label(
                self.badge, text=fallback, bg=badge_bg, fg="#ffffff",
                font=(self.family, 11, "bold"))
        self.badge_content.place(relx=0.5, rely=0.5, anchor="center")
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
            self.badge_content.configure(cursor="hand2")
            self.bind("<Button-1>", self._invoke)
            self.badge.bind("<Button-1>", self._invoke)
            self.badge_content.bind("<Button-1>", self._invoke)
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
    """一行 IconTile。items 每项为 (icon, glyph, text, command|None, color)。

    兼容旧的 4 元组 (icon_or_glyph, text, command|None, color)。
    """

    def __init__(self, parent, items=(), bg=PAL.SURFACE, family=None,
                 bare_icon=False, tint_by_color=False):
        tk.Frame.__init__(self, parent, bg=bg)
        self.bg = bg
        self.family = family
        self.bare_icon = bare_icon
        self.tint_by_color = tint_by_color
        self.tiles = []
        for item in items:
            if len(item) == 5:
                icon, glyph, text, command, color = item
            else:
                icon, text, command, color = item
                glyph = icon if len(str(icon)) <= 2 else None
            self.add(icon, glyph, text, command, color)

    def add(self, icon, glyph, text, command=None, color=None):
        tile = IconTile(
            self, icon, text, command=command,
            color=(color or PAL.PRIMARY), bg=PAL.CARD,
            border=PAL.BORDER, family=self.family, glyph=glyph,
            bare_icon=self.bare_icon, tint_by_color=self.tint_by_color)
        tile.pack(side="left", padx=3, pady=1)
        self.tiles.append(tile)
        return tile


__all__ = ["TILE_STYLE", "ensure_tile_style", "IconTile", "TileRow"]
