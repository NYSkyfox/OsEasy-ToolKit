# -*- coding: utf-8 -*-
"""ttk 主题引擎：自绘主题（oseasy）与原生主题切换。

1.49.2 起整个 GUI 的 ttk 控件（Button/Entry/Combobox/Checkbutton/
Radiobutton/Notebook/Treeview/Scrollbar/Spinbox/Progressbar/...）统一由
``oseasy`` 主题接管，页面代码不需要改控件类；顶栏可实时切回系统原生主题。

设计要点：
  * 以 clam 为父主题创建 ``oseasy``，只覆盖配色/边框/字体/状态映射；
  * 主题配置按 ttk 主题隔离保存，切回原生主题不会残留自绘颜色；
  * 纯 tk 控件（Text/Listbox/Entry/Menu/Toplevel）没有 ttk 主题，通过
    option database + 控件树重刷来跟随当前主题；显式深色终端与自绘控件保留。
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.config import ui

#: 这些是 Tk 的「命名字体」对象名，不是字体族名，不能直接放进 font=(...)
NAMED_FONTS = ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont")

CUSTOM_THEME = "oseasy"
#: 主题模式：OE 是自绘主题（内部仍叫 oseasy）；VISTA / CLAM 是系统 ttk 原生主题。
MODE_OE = "oe"
MODE_VISTA = "vista"
MODE_CLAM = "clam"
# 兼容旧代码/旧偏好的名字：custom 指向 OE，native 表示「平台默认原生主题」。
MODE_CUSTOM = MODE_OE
MODE_NATIVE = "native"
MODE_LABELS = ((MODE_OE, "OE"), (MODE_VISTA, "VISTA"), (MODE_CLAM, "CLAM"))

_DARK_TEXT_BG = ("#0c0c0c", "#1e1e1e", "#000000", "black")
_CUSTOM_PALETTE_BG = None


def normalize_mode(mode, style=None):
    """把界面文案/配置值归一成 oe / vista / clam；未知值回退 OE。

    旧偏好里的 custom/自绘 = OE，native/原生/系统 = 平台默认原生（Windows 用
    vista，其它平台退 clam）。style 给出时可用的原生主题名，用于选默认原生。
    """
    text = str(mode or "").strip().lower()
    if text in ("vista",):
        return MODE_VISTA
    if text in ("clam",):
        return MODE_CLAM
    if text in ("native", "system", "原生", "系统"):
        return _native_theme_name(style) if style is not None else MODE_VISTA
    if text in ("oe", "custom", "oseasy", "自绘"):
        return MODE_OE
    return MODE_OE


def available_modes(style=None):
    """当前平台可用的主题列表（顺序固定：OE，然后 VISTA，最后 CLAM）。"""
    out = [(MODE_OE, "OE")]
    names = set()
    if style is not None:
        try:
            names = set(style.theme_names())
        except tk.TclError:
            names = set()
    if "vista" in names:
        out.append((MODE_VISTA, "VISTA"))
    if "clam" in names:
        out.append((MODE_CLAM, "CLAM"))
    return tuple(out)


def mode_label(mode):
    mode = normalize_mode(mode)
    return {MODE_OE: "OE", MODE_VISTA: "VISTA",
            MODE_CLAM: "CLAM"}.get(mode, "OE")


def mode_from_label(label):
    text = str(label or "").strip().upper()
    if text == "VISTA" or text in ("原生", "系统"):
        return MODE_VISTA
    if text == "CLAM":
        return MODE_CLAM
    return MODE_OE


def _family_for(root, chosen="custom"):
    """挑一个真实存在的族名；Windows 下优先雅黑。"""
    default = None
    try:
        default = tkfont.nametofont("TkDefaultFont", root).actual("family")
    except Exception:
        default = None
    try:
        families = tkfont.families(root)
        if ui.UI_FAMILY_WINDOWS in families:
            return ui.UI_FAMILY_WINDOWS
    except Exception:
        pass
    return default or "TkDefaultFont"


def _configure_named_fonts(root, family):
    for name in NAMED_FONTS:
        try:
            tkfont.nametofont(name, root).configure(family=family,
                                                     size=ui.BASE_FONT_SIZE)
        except Exception:
            continue


def _native_theme_name(style):
    names = style.theme_names()
    for name in ui.THEME_PRIORITY:
        if name in names:
            return name
    return "default"


def _capture_native_defaults(root):
    """启动时抓一份系统原生颜色/边框，供切回「原生」主题时恢复纯 tk 控件。"""
    out = {"window_bg": str(root.cget("background")),
           "text": {}, "listbox": {}, "entry": {}, "menu": {}}
    probes = (
        (tk.Text, "text", ("background", "foreground", "insertbackground",
                           "selectbackground", "selectforeground", "relief",
                           "borderwidth", "highlightthickness",
                           "highlightbackground", "highlightcolor")),
        (tk.Listbox, "listbox", ("background", "foreground",
                                 "selectbackground", "selectforeground",
                                 "relief", "borderwidth",
                                 "highlightthickness", "highlightbackground",
                                 "highlightcolor")),
        (tk.Entry, "entry", ("background", "foreground",
                             "insertbackground", "selectbackground",
                             "selectforeground", "disabledbackground",
                             "disabledforeground", "readonlybackground",
                             "relief", "borderwidth", "highlightthickness",
                             "highlightbackground", "highlightcolor")),
        (tk.Menu, "menu", ("background", "foreground",
                           "activebackground", "activeforeground",
                           "disabledforeground", "selectcolor", "relief",
                           "borderwidth")),
    )
    for cls, key, opts in probes:
        try:
            probe = cls(root)
            out[key] = {opt: str(probe.cget(opt)) for opt in opts}
            probe.destroy()
        except Exception:
            out[key] = {}
    return out


def _custom_plain_colors():
    return {
        "window_bg": PAL.SURFACE,
        "text": {
            "background": PAL.INPUT_BG, "foreground": PAL.TEXT,
            "insertbackground": PAL.TEXT,
            "selectbackground": PAL.SELECT_INPUT_BG,
            "selectforeground": PAL.TEXT, "relief": "flat",
            "borderwidth": 0, "highlightthickness": 1,
            "highlightbackground": PAL.BORDER,
            "highlightcolor": PAL.INPUT_FOCUS,
        },
        "listbox": {
            "background": PAL.INPUT_BG, "foreground": PAL.TEXT,
            "selectbackground": PAL.SELECT_INPUT_BG,
            "selectforeground": PAL.TEXT, "relief": "flat",
            "borderwidth": 0, "highlightthickness": 1,
            "highlightbackground": PAL.BORDER,
            "highlightcolor": PAL.INPUT_FOCUS,
        },
        "entry": {
            "background": PAL.INPUT_BG, "foreground": PAL.TEXT,
            "insertbackground": PAL.TEXT,
            "selectbackground": PAL.SELECT_INPUT_BG,
            "selectforeground": PAL.TEXT,
            "disabledbackground": PAL.INPUT_DISABLED_BG,
            "disabledforeground": PAL.TEXT_DISABLED,
            "readonlybackground": PAL.INPUT_DISABLED_BG,
            "relief": "flat", "borderwidth": 0, "highlightthickness": 1,
            "highlightbackground": PAL.BORDER,
            "highlightcolor": PAL.INPUT_FOCUS,
        },
        "menu": {
            "background": PAL.CARD, "foreground": PAL.TEXT,
            "activebackground": PAL.SELECT_BG,
            "activeforeground": PAL.PRIMARY_PRESS,
            "disabledforeground": PAL.TEXT_DISABLED,
            "selectcolor": PAL.ACCENT, "relief": "solid",
            "borderwidth": 1,
        },
    }


def _native_plain_colors(state):
    defaults = state.get("defaults") or {}
    return {
        "window_bg": defaults.get("window_bg") or "#d9d9d9",
        "text": dict(defaults.get("text") or {}),
        "listbox": dict(defaults.get("listbox") or {}),
        "entry": dict(defaults.get("entry") or {}),
        "menu": dict(defaults.get("menu") or {}),
    }


def _set_option_defaults(root, colors):
    patterns = []
    for opt, value in colors.get("text", {}).items():
        patterns.append(("*Text." + opt, value))
    for opt, value in colors.get("listbox", {}).items():
        patterns.append(("*Listbox." + opt, value))
        patterns.append(("*TCombobox*Listbox." + opt, value))
    for opt, value in colors.get("entry", {}).items():
        patterns.append(("*Entry." + opt, value))
    for opt, value in colors.get("menu", {}).items():
        patterns.append(("*Menu." + opt, value))
    patterns.append(("*Toplevel.background", colors.get("window_bg")))
    for pattern, value in patterns:
        if value is None:
            continue
        try:
            root.option_add(pattern, value)
        except tk.TclError:
            pass


def _install_tab_underline(style):
    """在页签底部预留 3px 空白元素；实际下划线由 tab_anim 动画层绘制。

    ttk 自身只能画静态选中条，做不到「切换时滑动 / 悬停伸缩 / 未选中灰条」；
    这里保留 Oseasy.TabAccent 元素占位（保证页签高度与底边对齐），图片用透明图，
    动画条由覆盖在 Notebook 上的兄弟 Frame 绘制。
    """
    if getattr(style, "_oseasy_tab_accent", False):
        return
    try:
        root = style.master
        blank = tk.PhotoImage(master=root, width=1, height=3)
        style.element_create("Oseasy.TabAccent", "image", blank, sticky="we")
        style.layout("TNotebook.Tab", [
            ("Notebook.tab", {"sticky": "nswe", "children": [
                ("Notebook.padding", {"side": "top", "sticky": "nswe",
                                      "children": [
                    ("Notebook.focus", {"side": "top", "sticky": "nswe",
                                        "children": [
                        ("Notebook.label", {"side": "top",
                                            "sticky": ""})]})]}),
                ("Oseasy.TabAccent", {"side": "bottom", "sticky": "we"})]})])
        style._oseasy_tab_accent = True
        style._oseasy_images = (blank,)
    except tk.TclError:
        pass


def _check_image(root, size, box, fill, border, check, bg):
    """画一个复选框状态图：border 描边 + fill 底 + check 时的对勾。"""
    img = tk.PhotoImage(master=root, width=size, height=size)
    img.put(bg, to=(0, 0, size, size))
    img.put(border, to=(1, 1, size - 1, size - 1))
    img.put(fill, to=(2, 2, size - 2, size - 2))
    if check:
        # 14px 方格里的对勾：右上到左下的折线，宽 2px
        cells = [(3, 7), (3, 8), (4, 8), (4, 9), (5, 9), (5, 10),
                 (6, 9), (6, 8), (7, 8), (7, 7), (8, 7), (8, 6),
                 (9, 6), (9, 5), (10, 5), (10, 4), (11, 4), (11, 3)]
        for x, y in cells:
            if 2 <= x < size - 2 and 2 <= y < size - 2:
                img.put("#ffffff", to=(x, y, x + 1, y + 1))
    return img


def _install_check_indicator(style):
    """把自绘主题的复选框标记从 clam 的「叉」换成对勾。

    为什么原来画出来是叉：oseasy 主题以 clam 为父主题，选中态直接沿用
    clam 的 Checkbutton.indicator 元素，而 clam 那个元素画的就是 X。ttk 的
    颜色映射改不了图元，只能换成自己的 image 元素。
    """
    if getattr(style, "_oseasy_check_done", False):
        return
    try:
        root = style.master
        size = 14
        images = (
            _check_image(root, size, PAL.INPUT_BG, PAL.INPUT_BG, PAL.INPUT_BORDER,
                         False, PAL.CARD),
            _check_image(root, size, PAL.ACCENT, PAL.ACCENT, PAL.ACCENT,
                         True, PAL.CARD),
            _check_image(root, size, PAL.INPUT_DISABLED_BG, PAL.INPUT_DISABLED_BG,
                         PAL.BORDER, False, PAL.CARD),
            _check_image(root, size, PAL.BORDER_STRONG, PAL.BORDER_STRONG,
                         PAL.BORDER_STRONG, True, PAL.CARD),
        )
        style.element_create("Oseasy.Checkbutton.indicator", "image", images[0],
                             ("selected", images[1]), ("disabled", images[2]),
                             ("selected", "disabled", images[3]), sticky="w")
        style.layout("TCheckbutton", [
            ("Checkbutton.padding", {"sticky": "nswe", "children": [
                ("Oseasy.Checkbutton.indicator", {"side": "left", "sticky": ""}),
                ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
                    ("Checkbutton.label", {"sticky": "nswe"})]})]})])
        style._oseasy_check_images = images
        style._oseasy_check_done = True
    except tk.TclError:
        pass


def _configure_custom(style, family):
    _install_tab_underline(style)
    _install_check_indicator(style)
    font = (family, ui.BASE_FONT_SIZE)
    # 全局默认（所有未单独覆盖的 ttk 样式都从这里继承）
    style.configure(".", background=PAL.CARD, foreground=PAL.TEXT,
                    font=font, bordercolor=PAL.BORDER, lightcolor=PAL.CARD,
                    darkcolor=PAL.BORDER, focuscolor=PAL.ACCENT,
                    troughcolor=PAL.PANEL, fieldbackground=PAL.INPUT_BG,
                    selectbackground=PAL.SELECT_INPUT_BG,
                    selectforeground=PAL.TEXT, relief="flat")
    # 通用页统一成 OsEasy 配置页/伪教师端同款白卡片：白色底、浅色标题条、深蓝标题
    style.configure("TFrame", background=PAL.CARD)
    style.configure("TLabel", background=PAL.CARD, foreground=PAL.TEXT,
                    font=font)
    style.configure("Head.TLabel", background=PAL.CARD, foreground=PAL.TEXT,
                    font=(family, ui.BASE_FONT_SIZE + 1, "bold"))

    # 按钮：白底细描边，悬停浅蓝、按下浅蓝底；禁用态统一灰蓝
    style.configure("TButton", background=PAL.CARD, foreground=PAL.TEXT,
                    bordercolor=PAL.BORDER, lightcolor=PAL.CARD,
                    darkcolor=PAL.CARD, relief="solid", borderwidth=1,
                    padding=(10, 4), font=font)
    style.map("TButton",
              background=[("pressed", PAL.PRIMARY_SOFT),
                          ("active", PAL.HOVER),
                          ("disabled", "#f1f5fb")],
              foreground=[("disabled", PAL.TEXT_DISABLED)],
              bordercolor=[("pressed", PAL.PRIMARY),
                           ("active", PAL.BORDER_STRONG),
                           ("disabled", PAL.BORDER)],
              lightcolor=[("pressed", PAL.PRIMARY_SOFT),
                          ("active", PAL.HOVER),
                          ("disabled", "#f1f5fb")],
              darkcolor=[("pressed", PAL.PRIMARY_SOFT),
                         ("active", PAL.HOVER),
                         ("disabled", "#f1f5fb")])

    # 输入框 / 下拉框 / 数值框：白底、1px 描边、聚焦蓝边
    entry_args = dict(background=PAL.INPUT_BG, fieldbackground=PAL.INPUT_BG,
                      foreground=PAL.TEXT, bordercolor=PAL.INPUT_BORDER,
                      lightcolor=PAL.INPUT_BORDER,
                      darkcolor=PAL.INPUT_BORDER, relief="solid",
                      borderwidth=1, padding=(6, 4), font=font)
    style.configure("TEntry", **entry_args)
    style.map("TEntry",
              fieldbackground=[("readonly", PAL.INPUT_BG),
                               ("disabled", PAL.INPUT_DISABLED_BG)],
              foreground=[("disabled", PAL.TEXT_DISABLED)],
              bordercolor=[("focus", PAL.INPUT_FOCUS),
                           ("disabled", PAL.BORDER)],
              lightcolor=[("focus", PAL.INPUT_FOCUS),
                          ("disabled", PAL.BORDER)],
              darkcolor=[("focus", PAL.INPUT_FOCUS),
                         ("disabled", PAL.BORDER)])

    style.configure("TCombobox", **entry_args)
    style.map("TCombobox",
              fieldbackground=[("disabled", PAL.INPUT_DISABLED_BG),
                               ("readonly", PAL.INPUT_BG)],
              foreground=[("disabled", PAL.TEXT_DISABLED),
                          ("readonly", "focus", PAL.TEXT),
                          ("readonly", PAL.TEXT)],
              background=[("active", PAL.HOVER),
                          ("pressed", PAL.PRIMARY_SOFT),
                          ("disabled", PAL.INPUT_DISABLED_BG)],
              arrowcolor=[("disabled", PAL.TEXT_DISABLED)],
              bordercolor=[("focus", PAL.INPUT_FOCUS),
                           ("disabled", PAL.BORDER)],
              lightcolor=[("focus", PAL.INPUT_FOCUS),
                          ("disabled", PAL.BORDER)],
              darkcolor=[("focus", PAL.INPUT_FOCUS),
                         ("disabled", PAL.BORDER)],
              selectbackground=[("readonly", PAL.SELECT_INPUT_BG)],
              selectforeground=[("readonly", PAL.TEXT)])

    style.configure("TSpinbox", **entry_args)
    style.map("TSpinbox",
              fieldbackground=[("readonly", PAL.INPUT_BG),
                               ("disabled", PAL.INPUT_DISABLED_BG)],
              background=[("active", PAL.HOVER),
                          ("disabled", PAL.INPUT_DISABLED_BG)],
              foreground=[("disabled", PAL.TEXT_DISABLED)],
              arrowcolor=[("disabled", PAL.TEXT_DISABLED)],
              bordercolor=[("focus", PAL.INPUT_FOCUS),
                           ("disabled", PAL.BORDER)])

    # 复选框 / 单选框：白底方框 + 勾选时橙色实心（与自绘 ThemeCheckbox 一致）
    for name in ("TCheckbutton", "TRadiobutton"):
        style.configure(name, background=PAL.CARD, foreground=PAL.TEXT,
                        indicatorbackground=PAL.INPUT_BG,
                        indicatorforeground=PAL.ACCENT,
                        upperbordercolor=PAL.INPUT_BORDER,
                        lowerbordercolor=PAL.INPUT_BORDER,
                        padding=2, font=font)
        style.map(name,
                  background=[("active", PAL.HOVER)],
                  foreground=[("disabled", PAL.TEXT_DISABLED)],
                  indicatorbackground=[("selected", PAL.ACCENT),
                                       ("pressed", PAL.PRIMARY_SOFT),
                                       ("disabled", PAL.INPUT_DISABLED_BG)],
                  indicatorforeground=[("selected", "#ffffff"),
                                       ("disabled", PAL.TEXT_DISABLED)],
                  upperbordercolor=[("selected", PAL.ACCENT),
                                    ("disabled", PAL.BORDER)],
                  lowerbordercolor=[("selected", PAL.ACCENT),
                                    ("disabled", PAL.BORDER)])

    # 分组框 / 页签（浅色工作区风格）
    style.configure("TLabelframe", background=PAL.CARD,
                    foreground=PAL.TEXT, bordercolor=PAL.BORDER,
                    lightcolor=PAL.CARD, darkcolor=PAL.BORDER,
                    relief="solid", borderwidth=1, labelmargins="0 0 0 4",
                    labeloutside=True)
    style.configure("TLabelframe.Label", background=PAL.PANEL_HEADER,
                    foreground=PAL.HEADER_DARK, padding=(8, 4),
                    font=(family, ui.BASE_FONT_SIZE, "bold"))
    style.configure("TNotebook", background=PAL.SURFACE,
                    bordercolor=PAL.BORDER, lightcolor=PAL.BORDER,
                    darkcolor=PAL.BORDER, tabmargins="2 2 0 0")
    # 页签：与伪教师端顶部导航一致——无方块背景，选中项下方橙色横条
    style.configure("TNotebook.Tab", background=PAL.SURFACE,
                    foreground=PAL.MUTED, bordercolor=PAL.SURFACE,
                    lightcolor=PAL.SURFACE, darkcolor=PAL.SURFACE,
                    padding=(12, 7), font=font)
    style.map("TNotebook.Tab",
              background=[("selected", PAL.SURFACE), ("active", PAL.HOVER)],
              foreground=[("selected", PAL.HEADER_DARK),
                          ("disabled", PAL.TEXT_DISABLED)],
              font=[("selected", (family, ui.BASE_FONT_SIZE, "bold"))],
              lightcolor=[("selected", PAL.SURFACE)],
              darkcolor=[("selected", PAL.SURFACE)])

    # 数据表 / 树表：白底、浅蓝表头、浅色选中行
    style.configure("Treeview", background=PAL.CARD,
                    fieldbackground=PAL.CARD, foreground=PAL.TEXT,
                    bordercolor=PAL.BORDER, lightcolor=PAL.BORDER,
                    darkcolor=PAL.BORDER, relief="solid", borderwidth=1,
                    rowheight=24, font=font)
    style.map("Treeview",
              background=[("selected", PAL.PRIMARY_SOFT)],
              foreground=[("selected", PAL.HEADER_DARK),
                          ("disabled", PAL.TEXT_DISABLED)],
              fieldbackground=[("disabled", PAL.INPUT_DISABLED_BG)])
    style.configure("Treeview.Heading", background=PAL.PANEL_HEADER,
                    foreground=PAL.HEADER_DARK, bordercolor=PAL.BORDER,
                    lightcolor=PAL.PANEL_HEADER, darkcolor=PAL.BORDER,
                    relief="flat", padding=(6, 4),
                    font=(family, ui.BASE_FONT_SIZE, "bold"))
    style.map("Treeview.Heading",
              background=[("active", PAL.HOVER)],
              foreground=[("disabled", PAL.TEXT_DISABLED)])
    style.configure("Patch.Treeview", rowheight=24)

    # 滚动条 / 进度条 / 分隔条 / 分隔窗格 / 滑块
    for name in ("Vertical.TScrollbar", "Horizontal.TScrollbar"):
        style.configure(name, background=PAL.BORDER_STRONG,
                        troughcolor=PAL.CARD,
                        bordercolor=PAL.CARD,
                        lightcolor=PAL.CARD,
                        darkcolor=PAL.CARD,
                        arrowcolor=PAL.MUTED, arrowsize=9,
                        relief="flat", borderwidth=0)
        style.map(name,
                  background=[("pressed", PAL.PRIMARY),
                              ("active", PAL.SCROLL_THUMB_HOVER),
                              ("disabled", PAL.CARD)])
    for name in ("Horizontal.TProgressbar", "Vertical.TProgressbar"):
        style.configure(name, background=PAL.PRIMARY,
                        troughcolor=PAL.PANEL, bordercolor=PAL.BORDER,
                        lightcolor=PAL.PRIMARY, darkcolor=PAL.PRIMARY)
    style.configure("TSeparator", background=PAL.BORDER)
    style.configure("TPanedwindow", background=PAL.CARD)
    for name in ("Horizontal.TScale", "Vertical.TScale"):
        style.configure(name, background=PAL.CARD,
                        troughcolor=PAL.PANEL, bordercolor=PAL.BORDER,
                        lightcolor=PAL.CARD, darkcolor=PAL.BORDER)


def _configure_native(style, family):
    font = (family, ui.BASE_FONT_SIZE)
    try:
        style.configure(".", font=font)
        style.configure("Treeview", rowheight=20)
        style.configure("Treeview.Heading", font=(family, ui.BASE_FONT_SIZE, "bold"))
        style.configure("Head.TLabel", font=(family, ui.BASE_FONT_SIZE + 1, "bold"))
        style.configure("Patch.Treeview", rowheight=22)
    except tk.TclError:
        pass


def _is_preserved(widget):
    if getattr(widget, "_theme_preserve", False):
        return True
    mod = getattr(widget.__class__, "__module__", "") or ""
    return (mod.startswith("oseasy_toolkit.app.gui.theme.")
            or mod in ("oseasy_toolkit.app.gui.cast_window",))


def _apply_options(widget, opts):
    if not opts:
        return
    try:
        widget.configure(**opts)
    except tk.TclError:
        pass


def _palette_bgs():
    global _CUSTOM_PALETTE_BG
    if _CUSTOM_PALETTE_BG is None:
        _CUSTOM_PALETTE_BG = {
            str(PAL.INPUT_BG).lower(), str(PAL.CARD).lower(),
            str(PAL.LOG_BG).lower(), str(PAL.SURFACE).lower(),
            str(PAL.PANEL).lower(), str(PAL.PANEL_HEADER).lower(),
        }
    return _CUSTOM_PALETTE_BG


def _style_plain_colors(widget, colors, mode):
    """按当前模式刷新纯 tk 控件颜色；深色终端与自绘控件不动。"""
    try:
        cls = widget.winfo_class()
    except tk.TclError:
        return
    if _is_preserved(widget):
        return
    try:
        bg = str(widget.cget("background")).lower()
    except tk.TclError:
        bg = ""
    if cls in ("Text", "Listbox", "Entry"):
        if cls == "Text" and bg in _DARK_TEXT_BG:
            return
        key = {"Text": "text", "Listbox": "listbox", "Entry": "entry"}[cls]
        if mode != MODE_OE:
            # 只恢复被自绘主题改过的控件；显式日志底色等保持不变
            if "_theme_orig" in widget.__dict__:
                _apply_options(widget, widget.__dict__["_theme_orig"])
                widget.__dict__.pop("_theme_orig", None)
            elif bg in _palette_bgs():
                _apply_options(widget, colors.get(key, {}))
        else:
            if "_theme_orig" not in widget.__dict__:
                widget.__dict__["_theme_orig"] = {
                    k: str(widget.cget(k))
                    for k in ("background", "foreground", "relief",
                              "borderwidth", "highlightthickness",
                              "highlightbackground", "highlightcolor")
                    if k in colors.get(key, {})}
            _apply_options(widget, colors.get(key, {}))
    elif cls == "Menu":
        _apply_options(widget, colors.get("menu", {}))
    elif cls == "Toplevel":
        if mode == MODE_OE:
            if "_theme_orig_bg" not in widget.__dict__:
                try:
                    widget.__dict__["_theme_orig_bg"] = str(
                        widget.cget("background"))
                except tk.TclError:
                    pass
            _apply_options(widget, {"background": colors.get("window_bg")})
        else:
            orig = widget.__dict__.pop("_theme_orig_bg", None)
            if orig:
                _apply_options(widget, {"background": orig})
            elif bg in _palette_bgs():
                _apply_options(widget, {"background": colors.get("window_bg")})


def _walk_menus(root, menu, colors, mode, seen):
    if menu is None or str(menu) in seen:
        return
    seen.add(str(menu))
    if not _is_preserved(menu):
        _apply_options(menu, colors.get("menu", {}))
    try:
        end = menu.index("end")
    except tk.TclError:
        end = None
    if end is None:
        return
    for index in range(end + 1):
        try:
            if menu.type(index) == "cascade":
                path = menu.entrycget(index, "menu")
                _walk_menus(root, root.nametowidget(path), colors, mode, seen)
        except (tk.TclError, KeyError):
            continue


def _restyle_plain_widgets(root, mode, colors):
    seen_menus = set()

    def walk(widget):
        for child in widget.winfo_children():
            if hasattr(child, "_sync_accent"):
                try:
                    child._sync_accent(mode)
                except Exception:
                    pass
            _style_plain_colors(child, colors, mode)
            if child.winfo_class() == "Menu":
                _walk_menus(root, child, colors, mode, seen_menus)
            walk(child)

    walk(root)
    try:
        bar = root.cget("menu")
        if bar:
            _walk_menus(root, root.nametowidget(bar), colors, mode, seen_menus)
    except (tk.TclError, KeyError):
        pass


def _state(root):
    state = getattr(root, "_theme_state", None)
    if state is None:
        raise RuntimeError("主题未初始化：先调用 style.setup(root)")
    return state


def current_mode(root):
    return _state(root).get("mode") or MODE_OE


def native_theme(root):
    return _state(root).get("native") or "clam"


def display_name(mode, native="clam"):
    mode = normalize_mode(mode)
    return "OE" if mode == MODE_OE else mode_label(mode)


def apply(root, mode=MODE_OE, style=None):
    """切换到 OE / VISTA / CLAM 主题；返回显示用主题名。"""
    state = _state(root)
    mode = normalize_mode(mode, style)
    style = style or state.get("style") or ttk.Style(root)
    if mode == MODE_OE:
        target = CUSTOM_THEME
    else:
        names = style.theme_names()
        if mode in names:
            target = mode
        else:
            fallback = state.get("native") if state.get("native") in names else (
                "clam" if "clam" in names else _native_theme_name(style))
            mode = normalize_mode(fallback, style)
            target = fallback
    try:
        style.theme_use(target)
    except tk.TclError:
        if mode == MODE_OE:
            _ensure_custom(root, style, state["family"])
            style.theme_use(CUSTOM_THEME)
        else:
            style.theme_use(state["native"])
    if mode == MODE_OE:
        _ensure_custom(root, style, state["family"])
        _configure_custom(style, state["family"])
    else:
        _configure_native(style, state["family"])
    colors = _custom_plain_colors() if mode == MODE_OE \
        else _native_plain_colors(state)
    _set_option_defaults(root, colors)
    _restyle_plain_widgets(root, mode, colors)
    try:
        root.configure(bg=colors.get("window_bg"))
    except tk.TclError:
        pass
    state["mode"] = mode
    if mode != MODE_OE:
        state["native"] = target
    try:
        root.event_generate("<<ThemeChanged>>")
    except tk.TclError:
        pass
    return display_name(mode, state["native"])


def _ensure_custom(root, style, family):
    if CUSTOM_THEME in style.theme_names():
        return
    names = style.theme_names()
    parent = "clam" if "clam" in names else (
        "default" if "default" in names else names[0])
    try:
        style.theme_create(CUSTOM_THEME, parent=parent, settings={})
    except tk.TclError:
        pass


_ORIG_LABELFRAME = ttk.LabelFrame
_LABELFRAME_PATCHED = False


class _AccentedLabelframe(_ORIG_LABELFRAME):
    """ttk.LabelFrame 包装：自绘主题下标题左侧加橙色竖杠，原生主题下退回普通标题。"""

    def __init__(self, master=None, **kw):
        raw = kw.get("text", "")
        self._accent_text = "" if raw is None else str(raw)
        self._accent_custom = bool(kw.get("labelwidget"))
        self._accent_widget = None
        self._accent_bar = None
        self._accent_label = None
        if "text" in kw and kw.get("text") is None:
            kw["text"] = ""
        if kw.get("labelwidget") is None:
            kw.pop("labelwidget", None)
        _ORIG_LABELFRAME.__init__(self, master, **kw)
        if self._accent_text and not self._accent_custom:
            try:
                mode = current_mode(self._root())
            except Exception:
                mode = MODE_OE
            self._sync_accent(mode)

    def _build_accent(self):
        root = self._root()
        try:
            family = tkfont.nametofont("TkDefaultFont", root).actual("family")
        except Exception:
            family = "TkDefaultFont"
        w = tk.Frame(self, bg=PAL.PANEL_HEADER)
        bar = tk.Frame(w, bg=PAL.ACCENT, width=3, height=14)
        bar.pack(side="left", padx=(8, 6), pady=4)
        bar.pack_propagate(False)
        lbl = tk.Label(w, text=self._accent_text, bg=PAL.PANEL_HEADER,
                       fg=PAL.HEADER_DARK,
                       font=(family, ui.BASE_FONT_SIZE, "bold"))
        lbl.pack(side="left", padx=(0, 8), pady=3)
        self._accent_widget, self._accent_bar, self._accent_label = w, bar, lbl

    def _sync_accent(self, mode):
        if self._accent_custom or not self._accent_text:
            return
        try:
            if mode != MODE_OE:
                if str(self.cget("labelwidget") or ""):
                    self.configure(labelwidget="")
                return
            if self._accent_widget is None:
                self._build_accent()
            root = self._root()
            try:
                family = tkfont.nametofont("TkDefaultFont", root).actual("family")
            except Exception:
                family = "TkDefaultFont"
            self._accent_widget.configure(bg=PAL.PANEL_HEADER)
            self._accent_bar.configure(bg=PAL.ACCENT)
            self._accent_label.configure(bg=PAL.PANEL_HEADER,
                                         fg=PAL.HEADER_DARK,
                                         text=self._accent_text,
                                         font=(family, ui.BASE_FONT_SIZE, "bold"))
            if not str(self.cget("labelwidget") or ""):
                self.configure(labelwidget=self._accent_widget)
        except tk.TclError:
            pass


def _install_accent_labelframes():
    global _LABELFRAME_PATCHED
    if _LABELFRAME_PATCHED:
        return
    if ttk.LabelFrame is _ORIG_LABELFRAME:
        ttk.LabelFrame = _AccentedLabelframe
        try:
            ttk.Labelframe = _AccentedLabelframe
        except Exception:
            pass
    _LABELFRAME_PATCHED = True


def install_accent_labelframes():
    """供其它模块在定义 LabelFrame 子类前确保装饰补丁已安装。"""
    _install_accent_labelframes()


_ORIG_NOTEBOOK = ttk.Notebook
_NOTEBOOK_PATCHED = False


class _AnimatedNotebook(_ORIG_NOTEBOOK):
    """ttk.Notebook 包装：自动挂载 Office 风格页签下划线动画。"""

    def __init__(self, master=None, **kw):
        _ORIG_NOTEBOOK.__init__(self, master, **kw)
        self._tab_underline = None
        try:
            from oseasy_toolkit.app.gui.theme.tab_anim import attach_notebook
            self._tab_underline = attach_notebook(self)
        except Exception:                # noqa: BLE001 - 动画失败不影响页面
            self._tab_underline = None


def _install_animated_notebooks():
    """让后续创建的 ttk.Notebook 都带上页签下划线动画。"""
    global _NOTEBOOK_PATCHED
    if _NOTEBOOK_PATCHED:
        return
    if ttk.Notebook is _ORIG_NOTEBOOK:
        ttk.Notebook = _AnimatedNotebook
    _NOTEBOOK_PATCHED = True


def setup(root, mode=MODE_CUSTOM):
    """初始化主题引擎，创建 oseasy 主题并应用 mode；返回 (显示名, Style)。"""
    style = ttk.Style(root)
    native = _native_theme_name(style)
    family = _family_for(root)
    _configure_named_fonts(root, family)
    defaults = _capture_native_defaults(root)
    state = {"style": style, "native": native, "family": family,
             "defaults": defaults, "mode": None}
    root._theme_state = state
    _ensure_custom(root, style, family)
    _install_accent_labelframes()
    _install_animated_notebooks()
    name = apply(root, normalize_mode(mode, style), style=style)
    return name, style


__all__ = ["NAMED_FONTS", "CUSTOM_THEME", "MODE_OE", "MODE_VISTA", "MODE_CLAM",
           "MODE_CUSTOM", "MODE_NATIVE", "MODE_LABELS", "available_modes",
           "normalize_mode", "mode_label", "mode_from_label", "current_mode",
           "native_theme", "display_name", "apply", "setup",
           "install_accent_labelframes"]
