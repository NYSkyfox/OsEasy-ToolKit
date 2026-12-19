# -*- coding: utf-8 -*-
"""缩略图卡片：标题/座位、图像区、信息行与选中态；图像占位由画布自绘。"""
from __future__ import annotations

import tkinter as tk

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette

#: 卡片 / 预览区的默认固定尺寸（像素）
CARD_W = 210
CARD_H = 176
IMG_W = 190
IMG_H = 106


def draw_placeholder(canvas, text, family=None):
    """在画布上画一个显示器轮廓 + 文案，作为无图时的占位。"""
    canvas.delete("all")
    w = int(canvas.cget("width"))
    h = int(canvas.cget("height"))
    cx, cy = w // 2, h // 2
    canvas.create_rectangle(cx - 28, cy - 22, cx + 28, cy + 18,
                            outline="#3d5a80", width=2)
    canvas.create_line(cx - 10, cy + 18, cx + 10, cy + 18,
                       fill="#3d5a80", width=2)
    canvas.create_line(cx, cy + 18, cx, cy + 24, fill="#3d5a80", width=2)
    canvas.create_line(cx - 14, cy + 24, cx + 14, cy + 24,
                       fill="#3d5a80", width=2)
    canvas.create_text(cx, cy - 3, text=text, fill="#9db8d9",
                       font=(family or "TkDefaultFont", 8), justify="center")


class ThumbCard(tk.Frame):
    """可复用的缩略图卡片控件（不依赖 9003 业务数据）。"""

    def __init__(self, parent, width=CARD_W, height=CARD_H,
                 image_w=IMG_W, image_h=IMG_H, family=None,
                 bg=palette.CARD, border=palette.BORDER,
                 accent=palette.ACCENT, selected_bg=palette.SELECT_BG):
        tk.Frame.__init__(self, parent, bg=bg, width=width, height=height,
                          highlightthickness=2, highlightbackground=border, bd=0)
        self.grid_propagate(False)
        self.pack_propagate(False)
        self.family = family or font_family(self) or "TkDefaultFont"
        self.bg = bg
        self.border = border
        self.accent = accent
        self.selected_bg = selected_bg
        self._image_w = int(image_w)
        self._image_h = int(image_h)
        self._selected = False
        self.photo = None

        self.hdr = tk.Frame(self, bg=bg, height=24)
        self.hdr.pack(fill="x", padx=6, pady=(4, 0))
        self.hdr.pack_propagate(False)
        self.title_label = tk.Label(
            self.hdr, text="等待登录…", bg=bg, fg=palette.TEXT,
            font=(self.family, 10, "bold"), anchor="w")
        self.title_label.pack(side="left", fill="x", expand=True)
        self.seat_label = tk.Label(
            self.hdr, text="", bg=bg, fg=palette.MUTED,
            font=(self.family, 8))
        self.seat_label.pack(side="right")
        self.canvas = tk.Canvas(
            self, width=self._image_w, height=self._image_h,
            bg="#12233d", highlightthickness=0, bd=0)
        self.canvas.pack(padx=8, pady=(2, 2))
        draw_placeholder(self.canvas, "等待缩略图", family=self.family)
        self.info_label = tk.Label(
            self, text="", bg=bg, fg=palette.MUTED,
            font=(self.family, 8), anchor="w")
        self.info_label.pack(fill="x", padx=8)
        self.state_label = tk.Label(
            self, text="已连接", bg=bg, fg=palette.WARN,
            font=(self.family, 8), anchor="w")
        self.state_label.pack(fill="x", padx=8)
        self._click_widgets = (self, self.hdr, self.title_label,
                               self.seat_label, self.canvas,
                               self.info_label, self.state_label)

    def bind_click(self, callback):
        """整张卡片（含子控件）左键点击都触发 callback。"""
        for widget in self._click_widgets:
            widget.bind("<Button-1>", lambda _e, cb=callback: cb())

    def set_title(self, text):
        self.title_label.configure(text=text)

    def set_seat(self, text):
        self.seat_label.configure(text=text)

    def set_info(self, text):
        self.info_label.configure(text=text)

    def set_state(self, text, color=palette.WARN):
        self.state_label.configure(text=text, fg=color)

    def set_selected(self, selected):
        self._selected = bool(selected)
        bg = self.selected_bg if self._selected else self.bg
        self.configure(
            highlightbackground=(self.accent if self._selected else self.border),
            bg=bg)
        for widget in (self.hdr, self.title_label, self.seat_label,
                       self.info_label, self.state_label):
            widget.configure(bg=bg)

    def set_photo(self, photo):
        """设置预览图片（PhotoImage）；传 None 等同清除图片。"""
        self.photo = photo
        if photo is None:
            draw_placeholder(self.canvas, "等待缩略图", family=self.family)
            return
        self.canvas.delete("all")
        self.canvas.create_image(self._image_w // 2, self._image_h // 2,
                                 image=photo)

    def set_placeholder(self, text):
        """清除图片并显示自绘占位文案。"""
        self.photo = None
        draw_placeholder(self.canvas, text, family=self.family)


__all__ = ["CARD_W", "CARD_H", "IMG_W", "IMG_H", "draw_placeholder",
           "ThumbCard"]
