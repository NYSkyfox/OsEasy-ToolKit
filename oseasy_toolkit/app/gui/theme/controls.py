# -*- coding: utf-8 -*-
"""统一主题的基础交互控件：按钮、输入框、下拉框、复选框与分段选择。

这些控件都由 tk 画布/标签自绘，不使用 ttk 原生外观：Linux(X11) 与 Windows
上看起来一致，不会出现系统灰色控件混进自绘界面的割裂感。接口尽量向 ttk 对齐
（get/set/cget/configure），页面业务代码换用时不改调用方式。
"""
from __future__ import annotations

import tkinter as tk
import re

from oseasy_toolkit.app.gui.common.widgets import font_family
from oseasy_toolkit.app.gui.theme import palette as PAL


def _resolve_family(widget, family=None):
    return family or font_family(widget) or "TkDefaultFont"


# ====================================================================== 按钮
_BUTTON_VARIANTS = {
    # primary：主操作（品牌蓝，白字高对比；橙色只作页签/标题点缀）
    "primary": dict(bg=PAL.ACTION_BG, fg="#ffffff", hover=PAL.ACTION_HOVER,
                    press=PAL.ACTION_PRESS, border=PAL.ACTION_BORDER,
                    disabled_bg=PAL.ACTION_DISABLED_BG,
                    disabled_fg=PAL.ACTION_DISABLED_FG,
                    hover_border="#5b9ae6"),
    # secondary：常规操作（白底描边）
    "secondary": dict(bg=PAL.CARD, fg=PAL.TEXT, hover=PAL.HOVER,
                      press=PAL.PRIMARY_SOFT, border=PAL.BORDER,
                      disabled_bg="#f1f5fb", disabled_fg=PAL.TEXT_DISABLED,
                      hover_border=PAL.BORDER_STRONG),
    # header：深色标题栏里的次要按钮（同栏底描边，把实心 primary 衬托为主操作）
    "header": dict(bg=PAL.HEADER_BG, fg="#ffffff", hover="#2c6cb8",
                   press=PAL.HEADER_DARK, border=PAL.HEADER_FIELD_BORDER,
                   disabled_bg="#1b4c88", disabled_fg="#6f93bd",
                   hover_border="#8ab8f2"),
    # danger：警示操作（红字白底）
    "danger": dict(bg=PAL.CARD, fg=PAL.DANGER, hover=PAL.DANGER_SOFT,
                   press="#f8d7d7", border="#e6b8b8",
                   disabled_bg="#f1f5fb", disabled_fg=PAL.TEXT_DISABLED,
                   hover_border="#d99a9a"),
    # quiet：图标卡片里的文字按钮，无边框
    "quiet": dict(bg=PAL.CARD, fg=PAL.TEXT, hover=PAL.PRIMARY_SOFT,
                  press=PAL.PRIMARY_SOFT, border=PAL.CARD,
                  disabled_bg=PAL.CARD, disabled_fg=PAL.TEXT_DISABLED,
                  hover_border=PAL.PRIMARY_SOFT),
}


class ThemeButton(tk.Label):
    """扁平现代按钮（tk.Label 自绘）。支持悬停/按下反馈与禁用态。"""

    def __init__(self, parent, text="", command=None, variant="secondary",
                 width=None, padx=12, pady=4, family=None, font_size=9,
                 bold=False, state="normal", hint_key=None, takefocus=False,
                 **kw):
        style = _BUTTON_VARIANTS.get(variant, _BUTTON_VARIANTS["secondary"])
        self.enabled = (state != "disabled")
        self.command = command
        self.variant = variant
        self._style = style
        self._state = "normal" if self.enabled else "disabled"
        self._events_bound = False
        self._takefocus = bool(takefocus)
        bg = style["bg"] if self.enabled else style["disabled_bg"]
        fg = style["fg"] if self.enabled else style["disabled_fg"]
        border = style["border"] if self.enabled else style["disabled_bg"]
        options = dict(
            text=text, bg=bg, fg=fg, padx=padx, pady=pady, bd=0,
            highlightthickness=1, highlightbackground=border,
            font=(_resolve_family(parent, family), font_size,
                  "bold" if bold else "normal"),
            cursor=("hand2" if self.enabled and command is not None else ""),
            takefocus=takefocus,
        )
        if width is not None:
            options["width"] = width
        options.update(kw)
        tk.Label.__init__(self, parent, **options)
        self._base_bg = bg
        self._base_fg = fg
        self._base_border = border
        if hint_key:
            self.hint_key = hint_key
        if command is not None:
            self._bind_events()

    def _bind_events(self):
        """命令存在就绑定交互事件（初始禁用也绑定；处理函数内部再判断 enabled）。

        曾经的坑：初始 state="disabled" 的按钮不绑定事件，之后
        configure(state="normal") 只改颜色，按钮永远点不动（伪学生端「断开」）。
        """
        if self._events_bound:
            return
        self._events_bound = True
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        if self._takefocus:
            self.bind("<Return>", lambda _e: self.invoke())
            self.bind("<space>", lambda _e: self.invoke())

    def _on_enter(self, _event=None):
        if not self.enabled:
            return
        self.configure(bg=self._style["hover"],
                       highlightbackground=self._style["hover_border"])

    def _on_leave(self, _event=None):
        if not self.enabled:
            return
        self.configure(bg=self._base_bg,
                       highlightbackground=self._base_border)

    def _on_press(self, _event=None):
        if not self.enabled:
            return
        self.configure(bg=self._style["press"])

    def _on_release(self, event=None):
        if not self.enabled:
            return
        self._on_enter()
        self.invoke()

    def invoke(self):
        if self.enabled and self.command is not None:
            return self.command()
        return None

    def set_enabled(self, enabled):
        self.enabled = bool(enabled)
        self._state = "normal" if self.enabled else "disabled"
        style = self._style
        if self.enabled:
            self._base_bg = style["bg"]
            self._base_fg = style["fg"]
            self._base_border = style["border"]
        else:
            self._base_bg = style["disabled_bg"]
            self._base_fg = style["disabled_fg"]
            self._base_border = style["disabled_bg"]
        self.configure(bg=self._base_bg, fg=self._base_fg,
                       highlightbackground=self._base_border,
                       cursor=("hand2" if self.enabled and self.command
                               else ""))

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
            cnf = None
        if "state" in kw:
            state = kw.pop("state")
            self.set_enabled(state != "disabled")
            if "text" not in kw and cnf is None and not kw:
                return None
        if "command" in kw:
            self.command = kw.pop("command")
            if self.command is not None:
                self._bind_events()
                self.configure(cursor=("hand2" if self.enabled else ""))
        return tk.Label.configure(self, cnf, **kw)

    config = configure

    def cget(self, key):
        if key == "state":
            return self._state
        return tk.Label.cget(self, key)

    def state(self):
        """兼容 ttk.Widget.state()：返回状态元组。"""
        return (str(self._state),)


# ====================================================================== 输入框
class ThemeEntry(tk.Entry):
    """扁平输入框：白底 + 1px 描边，聚焦时描边变蓝。"""

    def __init__(self, parent, textvariable=None, width=20, family=None,
                 font_size=9, hint_key=None, dark=False, **kw):
        f = _resolve_family(parent, family)
        bg = kw.pop("bg", PAL.HEADER_FIELD_BG if dark else PAL.INPUT_BG)
        fg = kw.pop("fg", PAL.TEXT)
        border = kw.pop("border", PAL.HEADER_FIELD_BORDER if dark
                        else PAL.INPUT_BORDER)
        kw.setdefault("relief", "flat")
        kw.setdefault("bd", 0)
        kw.setdefault("highlightthickness", 1)
        kw.setdefault("highlightbackground", border)
        kw.setdefault("highlightcolor", PAL.INPUT_FOCUS)
        kw.setdefault("selectbackground", PAL.SELECT_INPUT_BG)
        kw.setdefault("selectforeground", PAL.TEXT)
        kw.setdefault("insertbackground", fg)
        kw.setdefault("disabledbackground", PAL.INPUT_DISABLED_BG)
        kw.setdefault("disabledforeground", PAL.TEXT_DISABLED)
        kw.setdefault("readonlybackground", PAL.INPUT_DISABLED_BG)
        kw.setdefault("font", (f, font_size))
        tk.Entry.__init__(self, parent, textvariable=textvariable, width=width,
                          bg=bg, fg=fg, **kw)
        if hint_key:
            self.hint_key = hint_key

    def state(self):
        try:
            return (str(self.cget("state")),)
        except tk.TclError:
            return ("normal",)


# ====================================================================== 数值框
class ThemeSpinbox(tk.Frame):
    """主题数值框：输入框 + 上下步进按钮（替代 ttk.Spinbox）。"""

    def __init__(self, parent, textvariable=None, from_=0, to=10, increment=1,
                 width=6, command=None, state="normal", family=None,
                 font_size=9, hint_key=None, **kw):
        self.variable = textvariable or tk.StringVar(master=parent)
        self._from = from_
        self._to = to
        self._increment = increment
        self._command = command
        self._state = state
        self._family = _resolve_family(parent, family)
        self._bg = kw.pop("bg", PAL.INPUT_BG)
        self._enabled = state != "disabled"
        tk.Frame.__init__(self, parent, bg=self._bg, highlightthickness=1,
                          highlightbackground=PAL.INPUT_BORDER, bd=0, **kw)
        self.entry = ThemeEntry(self, textvariable=self.variable, width=width,
                                family=family, font_size=font_size,
                                hint_key=hint_key)
        self.entry.configure(highlightthickness=0, bd=0)
        self.entry.pack(side="left", fill="both", expand=True)
        arrows = tk.Frame(self, bg=self._bg)
        arrows.pack(side="right", fill="y")
        af = (self._family, max(5, font_size - 4))
        self.up = tk.Label(arrows, text="▲", bg=self._bg, fg=PAL.MUTED,
                           padx=3, pady=0, font=af, bd=0)
        self.up.pack(side="top", fill="x")
        self.down = tk.Label(arrows, text="▼", bg=self._bg, fg=PAL.MUTED,
                             padx=3, pady=0, font=af, bd=0)
        self.down.pack(side="bottom", fill="x")
        self._arrows = arrows
        if hint_key:
            self.hint_key = hint_key
            self.entry.hint_key = hint_key
            self.up.hint_key = hint_key
            self.down.hint_key = hint_key
        self.up.bind("<Button-1>", lambda _e: self._step(1))
        self.down.bind("<Button-1>", lambda _e: self._step(-1))
        for arrow in (self.up, self.down):
            arrow.bind("<Enter>", lambda e: self._hover(e, True))
            arrow.bind("<Leave>", lambda e: self._hover(e, False))
        self._apply_state()

    def _apply_state(self):
        self._enabled = self._state != "disabled"
        bg = self._bg if self._enabled else PAL.INPUT_DISABLED_BG
        border = PAL.INPUT_BORDER if self._enabled else PAL.BORDER
        self.configure(bg=bg, highlightbackground=border)
        self._arrows.configure(bg=bg)
        self.entry.configure(state=self._state)
        fg = PAL.MUTED if self._enabled else PAL.TEXT_DISABLED
        for arrow in (self.up, self.down):
            arrow.configure(bg=bg, fg=fg,
                            cursor=("hand2" if self._enabled else ""))

    def _hover(self, event, inside):
        if not self._enabled:
            return
        event.widget.configure(fg=PAL.PRIMARY if inside else PAL.MUTED)

    def _step(self, direction):
        if not self._enabled:
            return "break"
        raw = (self.variable.get() or "").strip()
        try:
            value = int(float(raw))
        except (TypeError, ValueError):
            value = self._from
        value = max(self._from, min(self._to,
                                    value + self._increment * direction))
        self.variable.set(str(value))
        if self._command is not None:
            self._command()
        return "break"

    def get(self):
        return self.variable.get()

    def set(self, value):
        self.variable.set("" if value is None else str(value))

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
            cnf = None
        if "state" in kw:
            self._state = kw.pop("state")
            self._apply_state()
        if "textvariable" in kw:
            var = kw.pop("textvariable")
            if var is not None:
                self.variable = var
                self.entry.configure(textvariable=var)
        if cnf is None and not kw:
            return None
        return tk.Frame.configure(self, cnf, **kw)

    config = configure

    def cget(self, key):
        if key == "state":
            return self._state
        if key == "textvariable":
            return str(self.variable)
        if key == "from":
            return self._from
        if key == "to":
            return self._to
        if key == "increment":
            return self._increment
        return tk.Frame.cget(self, key)

    def state(self):
        return (str(self._state),)


# ====================================================================== 下拉框
class ThemeSelect(tk.Frame):
    """自绘只读下拉框：白底描边 + 右侧箭头 + 弹出菜单。"""

    def __init__(self, parent, textvariable=None, values=(), width=12,
                 state="readonly", family=None, font_size=9, hint_key=None,
                 bg=None, border=PAL.INPUT_BORDER, **kw):
        self._family = _resolve_family(parent, family)
        self._font_size = font_size
        self._values = tuple(str(v) for v in (values or ()))
        self._state = state
        self.variable = textvariable or tk.StringVar(master=parent)
        self._bg = bg if bg is not None else PAL.INPUT_BG
        self._border = border
        tk.Frame.__init__(self, parent, bg=self._bg, highlightthickness=1,
                          highlightbackground=border, bd=0, **kw)
        self.value_label = tk.Label(
            self, textvariable=self.variable, width=width, anchor="w",
            bg=self._bg, fg=PAL.TEXT, padx=8, pady=3,
            font=(self._family, font_size))
        self.value_label.pack(side="left", fill="both", expand=True)
        self.arrow_label = tk.Label(
            self, text="▾", bg=self._bg, fg=PAL.MUTED, padx=6, pady=3,
            font=(self._family, font_size))
        self.arrow_label.pack(side="right")
        if hint_key:
            self.hint_key = hint_key
            self.value_label.hint_key = hint_key
            self.arrow_label.hint_key = hint_key
        self._apply_state()
        for widget in (self, self.value_label, self.arrow_label):
            widget.bind("<Button-1>", self._open_menu)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
        self._trace = self.variable.trace_add("write", self._on_var)
        self.bind("<Destroy>", self._on_destroy)

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self:
            return
        try:
            self.variable.trace_remove("write", self._trace)
        except Exception:
            pass

    def _on_var(self, *_args):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return

    def _apply_state(self):
        enabled = self._state != "disabled"
        bg = self._bg if enabled else PAL.INPUT_DISABLED_BG
        fg = PAL.TEXT if enabled else PAL.TEXT_DISABLED
        arrow = PAL.MUTED if enabled else PAL.TEXT_DISABLED
        self.configure(bg=bg, highlightbackground=(
            self._border if enabled else PAL.BORDER))
        self.value_label.configure(bg=bg, fg=fg,
                                   cursor=("hand2" if enabled else ""))
        self.arrow_label.configure(bg=bg, fg=arrow,
                                   cursor=("hand2" if enabled else ""))

    def _on_enter(self, _event=None):
        if self._state == "disabled":
            return
        self.configure(highlightbackground=PAL.INPUT_FOCUS)

    def _on_leave(self, _event=None):
        if self._state == "disabled":
            return
        self.configure(highlightbackground=self._border)

    def _open_menu(self, _event=None):
        if self._state == "disabled":
            return
        if not self._values:
            return
        menu = tk.Menu(
            self, tearoff=False, bg=PAL.CARD, fg=PAL.TEXT,
            activebackground=PAL.SELECT_BG, activeforeground=PAL.PRIMARY_PRESS,
            relief="solid", bd=1, activeborderwidth=0,
            font=(self._family, self._font_size))
        for value in self._values:
            menu.add_command(label=value,
                             command=lambda v=value: self._choose(v))
        try:
            menu.tk_popup(self.winfo_rootx(),
                          self.winfo_rooty() + self.winfo_height())
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def _choose(self, value):
        self.variable.set(value)
        self.event_generate("<<ComboboxSelected>>")

    # ---- ttk.Combobox 兼容接口 ----
    def get(self):
        return self.variable.get()

    def set(self, value):
        self.variable.set("" if value is None else str(value))

    def current(self, index=None):
        if index is None:
            value = self.get()
            try:
                return self._values.index(value)
            except ValueError:
                return -1
        if 0 <= int(index) < len(self._values):
            self.set(self._values[int(index)])

    def set_values(self, values):
        self._values = tuple(str(v) for v in (values or ()))

    def set_state(self, state):
        self._state = state
        self._apply_state()

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
            cnf = None
        if "values" in kw:
            self.set_values(kw.pop("values"))
        if "state" in kw:
            self._state = kw.pop("state")
            self._apply_state()
        if "textvariable" in kw:
            new_var = kw.pop("textvariable")
            if new_var is not None:
                try:
                    self.variable.trace_remove("write", self._trace)
                except Exception:
                    pass
                self.variable = new_var
                self.value_label.configure(textvariable=new_var)
                self._trace = self.variable.trace_add("write", self._on_var)
        if cnf is None and not kw:
            return None
        return tk.Frame.configure(self, cnf, **kw)

    config = configure

    def cget(self, key):
        if key == "values":
            return self._values
        if key == "state":
            return self._state
        if key == "textvariable":
            return str(self.variable)
        return tk.Frame.cget(self, key)

    def state(self):
        return (str(self._state),)


# ====================================================================== 复选框
class ThemeCheckbox(tk.Frame):
    """自绘复选框：16px 方框 + 勾选标记，整行可点。"""

    def __init__(self, parent, text="", variable=None, command=None,
                 bg=None, fg=PAL.TEXT, box_bg=PAL.CARD,
                 border=PAL.INPUT_BORDER, accent=PAL.ACCENT, family=None,
                 font_size=9, hint_key=None, **kw):
        self._bg = bg if bg is not None else PAL.CARD
        self._fg = fg
        self._box_bg = box_bg
        self._border = border
        self._accent = accent
        self._command = command
        self.variable = variable or tk.BooleanVar(master=parent, value=False)
        self._family = _resolve_family(parent, family)
        tk.Frame.__init__(self, parent, bg=self._bg, bd=0,
                          highlightthickness=0, **kw)
        self.box = tk.Canvas(self, width=16, height=16, bg=self._bg,
                             highlightthickness=0, bd=0, cursor="hand2")
        self.box.pack(side="left")
        self.label = tk.Label(self, text=text, bg=self._bg, fg=self._fg,
                              font=(self._family, font_size), padx=6,
                              cursor="hand2")
        self.label.pack(side="left")
        self._key = hint_key or text
        if self._key:
            self.hint_key = self._key
            self.box.hint_key = self._key
            self.label.hint_key = self._key
        for widget in (self, self.box, self.label):
            widget.bind("<Button-1>", self._on_click)
        self._trace = self.variable.trace_add("write", self._redraw)
        self.bind("<Destroy>", self._on_destroy)
        self._redraw()

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self:
            return
        try:
            self.variable.trace_remove("write", self._trace)
        except Exception:
            pass

    def _on_click(self, _event=None):
        self.variable.set(not bool(self.variable.get()))
        if self._command is not None:
            self._command()

    def _redraw(self, *_args):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        checked = bool(self.variable.get())
        self.box.delete("all")
        if checked:
            self.box.create_rectangle(1, 1, 15, 15, fill=self._accent,
                                      outline=self._accent, width=1)
            self.box.create_line(4, 8, 7, 11, 12, 5, fill="#ffffff", width=2,
                                 capstyle=tk.ROUND, joinstyle=tk.ROUND)
        else:
            self.box.create_rectangle(1, 1, 15, 15, fill=self._box_bg,
                                      outline=self._border, width=1)

    def select(self):
        self.variable.set(True)

    def deselect(self):
        self.variable.set(False)

    def invoke(self):
        self._on_click()

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
            cnf = None
        if "text" in kw:
            self.label.configure(text=kw.pop("text"))
        if "state" in kw:
            kw.pop("state")
        if cnf is None and not kw:
            return None
        return tk.Frame.configure(self, cnf, **kw)

    config = configure

    def cget(self, key):
        if key == "text":
            return self.label.cget("text")
        return tk.Frame.cget(self, key)


# ====================================================================== 分段选择
class ThemeMultiSelect(tk.Frame):
    """自绘多选下拉：显示已选摘要，点击弹出复选列表（官方频道菜单样式）。"""

    def __init__(self, parent, textvariable=None, values=(), width=12,
                 family=None, font_size=9, hint_key=None, bg=None,
                 border=PAL.INPUT_BORDER, item_format="%s", **kw):
        self._family = _resolve_family(parent, family)
        self._font_size = font_size
        self._values = tuple(str(v) for v in (values or ()))
        self._allowed = set(self._values)
        self._selected = set()
        self._state = "normal"
        self._popup = None
        self._bg = bg if bg is not None else PAL.INPUT_BG
        self._border = border
        self._item_format = item_format
        self._hint_key = hint_key
        self.variable = textvariable or tk.StringVar(master=parent)
        self._display = tk.StringVar(master=parent, value="请选择")
        self._vars = {n: tk.BooleanVar(master=parent, value=False)
                      for n in self._values}
        tk.Frame.__init__(self, parent, bg=self._bg, highlightthickness=1,
                          highlightbackground=border, bd=0, **kw)
        self.value_label = tk.Label(
            self, textvariable=self._display, width=width, anchor="w",
            bg=self._bg, fg=PAL.TEXT, padx=8, pady=3,
            font=(self._family, font_size))
        self.value_label.pack(side="left", fill="both", expand=True)
        self.arrow_label = tk.Label(
            self, text="▾", bg=self._bg, fg=PAL.MUTED, padx=6, pady=3,
            font=(self._family, font_size))
        self.arrow_label.pack(side="right")
        if hint_key:
            self.hint_key = hint_key
            self.value_label.hint_key = hint_key
            self.arrow_label.hint_key = hint_key
        self._apply_state()
        for widget in (self, self.value_label, self.arrow_label):
            widget.bind("<Button-1>", self._toggle_popup)
            widget.bind("<Enter>", self._on_enter)
            widget.bind("<Leave>", self._on_leave)
        self._trace = self.variable.trace_add("write", self._on_var)
        self.bind("<Destroy>", self._on_destroy)
        self._read_var()

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self:
            return
        self._close_popup()
        try:
            self.variable.trace_remove("write", self._trace)
        except Exception:
            pass

    def _on_var(self, *_args):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        self._read_var()

    def _read_var(self):
        text = str(self.variable.get() or "")
        found = set()
        for token in re.split(r"[,，、\s]+", text.strip()):
            if token in self._allowed:
                found.add(token)
        if found != self._selected:
            self._selected = found
            for key, var in self._vars.items():
                var.set(key in found)
        self._refresh_display()

    def _summary(self):
        picked = sorted(self._selected, key=self._sort_key)
        if not picked:
            return "请选择"
        head = "、".join(picked[:3])
        return head if len(picked) <= 3 else "%s 等%d个" % (head, len(picked))

    @staticmethod
    def _sort_key(value):
        try:
            return (0, int(value))
        except (TypeError, ValueError):
            return (1, str(value))

    def _refresh_display(self):
        try:
            self._display.set(self._summary())
        except tk.TclError:
            pass

    def _apply_state(self):
        enabled = self._state != "disabled"
        bg = self._bg if enabled else PAL.INPUT_DISABLED_BG
        fg = PAL.TEXT if enabled else PAL.TEXT_DISABLED
        arrow = PAL.MUTED if enabled else PAL.TEXT_DISABLED
        self.configure(bg=bg, highlightbackground=(
            self._border if enabled else PAL.BORDER))
        self.value_label.configure(bg=bg, fg=fg,
                                   cursor=("hand2" if enabled else ""))
        self.arrow_label.configure(bg=bg, fg=arrow,
                                   cursor=("hand2" if enabled else ""))

    def _on_enter(self, _event=None):
        if self._state == "disabled":
            return
        self.configure(highlightbackground=PAL.INPUT_FOCUS)

    def _on_leave(self, _event=None):
        if self._state == "disabled":
            return
        self.configure(highlightbackground=self._border)

    def _toggle_popup(self, _event=None):
        if self._state == "disabled":
            return
        if self._popup is not None and self._popup.winfo_exists():
            self._close_popup()
            return
        popup = tk.Toplevel(self)
        popup.overrideredirect(True)
        try:
            popup.transient(self.winfo_toplevel())
        except tk.TclError:
            pass
        outer = tk.Frame(popup, bg=PAL.BORDER_STRONG)
        outer.pack(fill="both", expand=True)
        inner = tk.Frame(outer, bg=PAL.CARD, padx=6, pady=6)
        inner.pack(fill="both", expand=True, padx=1, pady=1)
        for idx, key in enumerate(self._values):
            box = ThemeCheckbox(
                inner, text=self._item_format % key, variable=self._vars[key],
                command=lambda k=key: self._toggle(k), bg=PAL.CARD,
                family=self._family, hint_key=self._hint_key or None)
            box.grid(row=idx // 2, column=idx % 2, sticky="w",
                     padx=(0, 10), pady=1)
        popup.update_idletasks()
        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height() + 2
        w, h = popup.winfo_reqwidth(), popup.winfo_reqheight()
        if x + w > popup.winfo_screenwidth() - 4:
            x = max(4, popup.winfo_screenwidth() - w - 4)
        if y + h > popup.winfo_screenheight() - 4:
            y = max(4, self.winfo_rooty() - h - 2)
        popup.geometry("+%d+%d" % (x, y))
        popup.bind("<Button-1>", self._on_popup_click)
        popup.bind("<Escape>", lambda _e: self._close_popup())
        self._popup = popup
        try:
            popup.grab_set()
        except tk.TclError:
            pass
        popup.lift()

    def _on_popup_click(self, event):
        popup = self._popup
        if popup is None or not popup.winfo_exists():
            return
        if not (popup.winfo_rootx() <= event.x_root < popup.winfo_rootx() +
                popup.winfo_width() and popup.winfo_rooty() <= event.y_root <
                popup.winfo_rooty() + popup.winfo_height()):
            self._close_popup()

    def _close_popup(self):
        popup, self._popup = self._popup, None
        if popup is None:
            return
        try:
            popup.grab_release()
        except tk.TclError:
            pass
        try:
            popup.destroy()
        except tk.TclError:
            pass

    def _toggle(self, key):
        if self._state == "disabled":
            return
        if self._vars[key].get():
            self._selected.add(key)
        else:
            self._selected.discard(key)
        self._write_var()

    def _write_var(self):
        text = ",".join(sorted(self._selected, key=self._sort_key))
        self.variable.set(text)
        self._refresh_display()

    def set_values(self, values):
        self._values = tuple(str(v) for v in (values or ()))
        self._allowed = set(self._values)
        for key in self._values:
            if key not in self._vars:
                self._vars[key] = tk.BooleanVar(master=self, value=False)
        for key in list(self._vars):
            if key not in self._allowed:
                self._vars.pop(key, None)
        self._selected &= self._allowed
        for key, var in self._vars.items():
            var.set(key in self._selected)
        self._refresh_display()

    def set_selected(self, channels):
        picked = set()
        for value in channels or ():
            key = str(value)
            if key in self._allowed:
                picked.add(key)
        self._selected = picked
        for key, var in self._vars.items():
            var.set(key in picked)
        self._write_var()

    def get_selected(self):
        return sorted(self._selected, key=self._sort_key)

    def set_state(self, state):
        self._state = state
        if state == "disabled":
            self._close_popup()
        self._apply_state()

    def configure(self, cnf=None, **kw):
        if isinstance(cnf, dict):
            kw = dict(cnf, **kw)
            cnf = None
        if "values" in kw:
            self.set_values(kw.pop("values"))
        if "state" in kw:
            self.set_state(kw.pop("state"))
        if cnf is None and not kw:
            return None
        return tk.Frame.configure(self, cnf, **kw)

    config = configure

    def cget(self, key):
        if key == "values":
            return self._values
        if key == "state":
            return self._state
        return tk.Frame.cget(self, key)

    def state(self):
        return (str(self._state),)


class SegmentedControl(tk.Frame):
    """分段选择控件：一个边框内并排多个选项，选中项白底强调。"""

    def __init__(self, parent, variable, options, command=None,
                 bg=PAL.PANEL, active_bg=PAL.CARD, active_fg=PAL.PRIMARY,
                 fg=PAL.MUTED, border=PAL.BORDER, family=None,
                 font_size=9, **kw):
        self.variable = variable
        self._command = command
        self._items = list(options)
        self._bg = bg if bg is not None else PAL.PANEL
        self._active_bg = active_bg
        self._active_fg = active_fg
        self._fg = fg
        self._border = border
        self._family = _resolve_family(parent, family)
        self._font_size = font_size
        tk.Frame.__init__(self, parent, bg=self._bg, highlightthickness=1,
                          highlightbackground=border, bd=0, **kw)
        self._labels = {}
        for value, text in self._items:
            label = tk.Label(
                self, text=text, bg=self._bg, fg=fg, padx=10, pady=3,
                cursor="hand2", font=(self._family, font_size))
            label.pack(side="left")
            label.bind("<Button-1>",
                       lambda _e, v=value: self._choose(v))
            self._labels[value] = label
        self._trace = self.variable.trace_add("write", self._refresh)
        self.bind("<Destroy>", self._on_destroy)
        self._refresh()

    def _on_destroy(self, event=None):
        if event is not None and event.widget is not self:
            return
        try:
            self.variable.trace_remove("write", self._trace)
        except Exception:
            pass

    def _choose(self, value):
        self.variable.set(value)
        if self._command is not None:
            self._command()

    def _refresh(self, *_args):
        try:
            if not self.winfo_exists():
                return
        except tk.TclError:
            return
        current = self.variable.get()
        for value, label in self._labels.items():
            active = (value == current)
            label.configure(
                bg=(self._active_bg if active else self._bg),
                fg=(self._active_fg if active else self._fg),
                font=(self._family, self._font_size,
                      "bold" if active else "normal"))


__all__ = ["ThemeButton", "ThemeEntry", "ThemeSpinbox", "ThemeSelect",
           "ThemeMultiSelect", "ThemeCheckbox",
           "SegmentedControl"]
