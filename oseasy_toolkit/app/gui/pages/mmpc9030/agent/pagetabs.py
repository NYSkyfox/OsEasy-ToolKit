# -*- coding: utf-8 -*-
"""工作区页签条：自绘的页签行 + 页面栈，替代 ttk.Notebook。

为什么不用 ttk.Notebook（1.28.3）：

  1. 需求要「页签文字右边一个 ✕」。ttk 的页签由主题绘制，拿不到子控件，只能把
     "标题 ✕" 塞进页签文字、再按像素坐标猜点在哪一半；中英文混排 + DPI 缩放
     下必然偏；
  2. 需求要「在最后一个页签右侧一个 ＋，点开是 新建终端 / 新建文件窗格」。
     ttk 页签条末尾没有可放控件的槽位，唯一办法是在 Notebook 上 place 一个浮层
     并跟着最后一个页签的 bbox 漂移，窗口一动就得重算；
  3. 于是自绘：一条 tk 行，每个页签是一个小 tk.Frame（标题 + ✕ + 选中时的强调
     线），＋ 排在页签行之后（新增页签插在它前面，位置天然正确），页面本体放在
     下面的栈里用 grid / tkraise 切换。

对外接口照 ttk.Notebook 的叫法取名（tabs / tab / index / select / add / forget），
9030 页外壳、回归测试与截图脚本按老名字取控件的地方不用改。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from oseasy_toolkit.config import ui

#: 页签条背景与三种页签底色（选中 / 未选中 / 悬停）
BG_BAR = "#e7ecf2"
BG_ON = "#ffffff"
BG_OFF = "#d9e1ea"
BG_HOVER = "#eef3f9"
FG_ON = ui.COLOR_STRONG
FG_OFF = "#4a5560"
FG_CLOSE = "#8a949e"
FG_CLOSE_HOVER = "#b00020"
#: 选中页签底部的强调线
ACCENT = "#2f6fb5"

#: 关闭标记 / 新建标记（全角字符，与界面上其它中文符号一致）
CLOSE_TEXT = "✕"
PLUS_TEXT = "＋"

#: ＋ 下拉菜单的两项（顺序即建页顺序；测试按这两句断言）
MENU_NEW = (("cmd", "新建终端"), ("files", "新建文件窗格"))


class PageTabs(ttk.Frame):
    """页签行 + 页面栈。页面必须建在 stack 下（add 时校验并给出明确报错）。

    对外（与 ttk.Notebook 同名）：
      add(page, text, closable=True, select=True)  挂一个页签
      forget(page)                                  摘下页签（不销毁页面）
      select(which) / current_page() / index(which) 选中与查询
      tabs() / tab(i, option) / count()             枚举
      page_of(which) / entry_of(which)              按控件 | 名字 | 序号取
      menu_labels()                                 ＋ 菜单里的文字（测试用）

回调（由外壳注入）：on_new(kind) / on_close(page) / on_select(page)。
是否可关由每个页签的 closable 决定；不可关的页签连 ✕ 都不画，右键菜单里
「关闭此页」也是灰的。
    """

    def __init__(self, parent, on_new=None, on_close=None, on_select=None):
        ttk.Frame.__init__(self, parent)
        self.on_new = on_new
        self.on_close = on_close
        self.on_select = on_select
        self._tabs = []         # [dict(page/text/closable/box/row/lbl/close/accent)]
        self._current = None
        self._build()

    # ================================================================ 构建
    def _build(self):
        bar = tk.Frame(self, bg=BG_BAR)
        bar.pack(side="top", fill="x")
        self.bar = bar
        # 页签都放在 _holder 里：新增页签 pack 在 _holder 末尾，而 ＋ 是 _holder
        # 之后的独立控件，于是「＋ 永远在最后一个页签右侧」不需要任何重排。
        self._holder = tk.Frame(bar, bg=BG_BAR)
        self._holder.pack(side="left")
        self.plus = tk.Label(bar, text=PLUS_TEXT, bg=BG_BAR, fg=FG_OFF,
                             padx=9, pady=3, bd=0, cursor="hand2")
        self.plus.pack(side="left", pady=(3, 0))
        self.plus.bind("<Button-1>", self._open_new_menu)
        self.plus.bind("<Enter>", lambda _e: self.plus.configure(bg=BG_HOVER))
        self.plus.bind("<Leave>", lambda _e: self.plus.configure(bg=BG_BAR))
        # 右侧留白区：外壳把计数（终端 N · 文件浏览 N）等次要信息 pack 进来
        self.trailing = tk.Frame(bar, bg=BG_BAR)
        self.trailing.pack(side="right")
        self.menu = tk.Menu(self, tearoff=False)
        for kind, label in MENU_NEW:
            self.menu.add_command(label=label,
                                  command=lambda k=kind: self._new(k))
        self.stack = ttk.Frame(self)
        self.stack.pack(side="top", fill="both", expand=True)
        self.stack.rowconfigure(0, weight=1)
        self.stack.columnconfigure(0, weight=1)
        # 选中页签的底色取主题里 TFrame 的背景：这样页签和下面的页面连成一片，
        # 而不是白块浮在灰底上（vista / clam 给的底色不同，所以必须现查）。
        try:
            self._bg_on = ttk.Style(self).lookup("TFrame", "background") or BG_ON
        except tk.TclError:
            self._bg_on = BG_ON

    # ================================================================ 页签
    def add(self, page, text, closable=True, select=True):
        """挂一个页签。page 必须是 self.stack 的子控件（否则报错，别猜）。"""
        if page.master is not self.stack:
            raise ValueError("页签页面必须建在 PageTabs.stack 下：%r" % (page,))
        box = tk.Frame(self._holder, bg=BG_OFF)
        box.pack(side="left", padx=(0, 1), pady=(3, 0))
        accent = tk.Frame(box, height=2, bg=BG_OFF)
        accent.pack(side="bottom", fill="x")
        row = tk.Frame(box, bg=BG_OFF)
        row.pack(side="top", fill="both", expand=True)
        lbl = tk.Label(row, text=text, bg=BG_OFF, fg=FG_OFF, padx=10, pady=3,
                       bd=0, cursor="hand2")
        lbl.pack(side="left")
        close = None
        if closable:
            close = tk.Label(row, text=CLOSE_TEXT, bg=BG_OFF, fg=FG_CLOSE,
                             padx=6, pady=3, bd=0, cursor="hand2")
            close.pack(side="left")
            close.bind("<Button-1>", lambda _e, p=page: self._ask_close(p))
            close.bind("<Enter>", lambda _e, c=close: c.configure(fg=FG_CLOSE_HOVER))
            close.bind("<Leave>", lambda _e, c=close: c.configure(fg=FG_CLOSE))
        for widget in (box, row, lbl):
            widget.bind("<Button-1>", lambda _e, p=page: self.select(p))
            widget.bind("<Button-3>", lambda e, p=page: self._tab_menu(e, p))
        lbl.bind("<Button-2>", lambda _e, p=page: self._ask_close(p))
        entry = {"page": page, "text": text, "closable": bool(closable),
                 "box": box, "row": row, "lbl": lbl, "close": close,
                 "accent": accent}
        self._tabs.append(entry)
        if select:
            self.select(page)
        else:
            self._show(page, False)
        return entry

    def forget(self, which):
        """摘下页签并从栈里收起（不销毁页面，调用方自己 destroy）。"""
        entry = self.entry_of(which)
        if entry is None:
            return False
        try:
            entry["box"].destroy()
        except tk.TclError:
            pass
        try:
            entry["page"].grid_remove()
        except tk.TclError:
            pass
        self._tabs.remove(entry)
        if self._current is entry["page"]:
            self._current = None
        return True

    def select(self, which):
        """选中一个页签（数字 / 控件 / 控件路径名 / "current"）。"""
        page = self.page_of(which)
        if page is None:
            return False
        self._current = page
        for entry in self._tabs:
            self._show(entry["page"], entry["page"] is page)
        if self.on_select is not None:
            self.on_select(page)
        return True

    def _show(self, page, flag):
        """按选中与否切换底色、强调线与页面可见性。"""
        entry = self.entry_of(page)
        if entry is None:
            return
        bg = self._bg_on if flag else BG_OFF
        for widget in (entry["box"], entry["row"], entry["lbl"]):
            try:
                widget.configure(bg=bg)
            except tk.TclError:
                return
        if entry["close"] is not None:
            try:
                entry["close"].configure(bg=bg)
            except tk.TclError:
                return
        try:
            entry["lbl"].configure(fg=FG_ON if flag else FG_OFF)
            entry["accent"].configure(bg=ACCENT if flag else bg)
            if flag:
                # 必须带 row/column/sticky：只写 grid() 会用默认单元格且不拉伸，
                # 页面会缩成自然尺寸浮在中间（1.28.3 首次截图就是这么暴露的）。
                page.grid(row=0, column=0, sticky="nsew")
                page.tkraise()
            else:
                page.grid_remove()
        except tk.TclError:
            pass

    def set_text(self, which, text):
        """改页签标题（文件名之类会变的信息不要塞进标题，这里只留给静态标题）。"""
        entry = self.entry_of(which)
        if entry is None:
            return False
        try:
            entry["lbl"].configure(text=text)
        except tk.TclError:
            return False
        entry["text"] = text
        return True

    # ================================================================ 查询
    def tabs(self):
        """页签的控件路径名，顺序即显示顺序（与 ttk.Notebook.tabs() 同形）。"""
        return tuple(str(entry["page"]) for entry in self._tabs)

    def pages(self):
        return tuple(entry["page"] for entry in self._tabs)

    def count(self):
        return len(self._tabs)

    def tab(self, index, option="text"):
        """取第 index 个页签的属性：text（默认）/ closable / page / kind-free 其它。"""
        entry = self.entry_of(index)
        if entry is None:
            raise IndexError("没有第 %r 个页签" % (index,))
        if option in ("text", "closable", "page"):
            return entry[option]
        raise ValueError("不认识的页签属性：%r" % (option,))

    def index(self, which="current"):
        """页签序号；找不到返回 -1（Notebook 会抛异常，这里按「没有」处理）。"""
        if which == "current" and self._current is None:
            return -1 if not self._tabs else 0
        page = self.page_of(which)
        for idx, entry in enumerate(self._tabs):
            if entry["page"] is page:
                return idx
        return -1

    def current_page(self):
        return self._current

    def page_of(self, which):
        """把 int / 控件 / 控件路径名 / "current" 统一换算成页面控件。"""
        if which is None:
            return None
        if isinstance(which, bool):
            return None
        if isinstance(which, int):
            if 0 <= which < len(self._tabs):
                return self._tabs[which]["page"]
            return None
        if isinstance(which, str) and which == "current":
            return self._current
        for entry in self._tabs:
            if entry["page"] is which or str(entry["page"]) == str(which):
                return entry["page"]
        return None

    def entry_of(self, which):
        page = self.page_of(which)
        for entry in self._tabs:
            if entry["page"] is page:
                return entry
        return None

    def menu_labels(self):
        """＋ 菜单里的文字（顺序固定，回归测试按它断言）。"""
        last = self.menu.index("end")
        if last is None:
            return ()
        return tuple(self.menu.entrycget(i, "label") for i in range(last + 1))

    # ================================================================ 交互
    def _new(self, kind):
        if self.on_new is not None:
            self.on_new(kind)

    def _ask_close(self, page):
        entry = self.entry_of(page)
        if entry is None:
            return False
        if not entry["closable"]:
            return False            # 固定页：外壳会（或不必）自己解释
        if self.on_close is not None:
            self.on_close(page)
        else:
            self.forget(page)
        return True

    def _open_new_menu(self, event=None):
        try:
            self.menu.tk_popup(self.plus.winfo_rootx(),
                               self.plus.winfo_rooty()
                               + self.plus.winfo_height())
        finally:
            try:
                self.menu.grab_release()
            except tk.TclError:
                pass

    def _tab_menu(self, event, page):
        entry = self.entry_of(page)
        menu = tk.Menu(self, tearoff=False)
        menu.add_command(label="关闭此页",
                         command=lambda p=page: self._ask_close(p),
                         state="normal" if entry and entry["closable"]
                               else "disabled")
        menu.add_separator()
        for kind, label in MENU_NEW:
            menu.add_command(label=label, command=lambda k=kind: self._new(k))
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass


__all__ = ["PageTabs", "MENU_NEW", "CLOSE_TEXT", "PLUS_TEXT", "BG_BAR",
           "BG_ON", "BG_OFF", "ACCENT", "FG_ON", "FG_OFF"]
