# -*- coding: utf-8 -*-
"""悬停提示：鼠标停在任何控件上，底部提示条显示 config/tooltips.py 里的那句话。

为什么用 bind_all + <Enter> 而不是给每个控件挂 Tooltip：
  * 全工具 790 个控件、316 个交互控件，逐个挂要在几十个文件里各加一行，漏一个就
    是"有的地方有说明有的没有"，而且以后新加的控件还得记得加；
  * <Enter>/<Leave> 走 Tk 的 all 绑定，对**之后才创建**的控件（对话框、弹窗）同样
    生效，等于装一次全覆盖；
  * 说明文字全在 config/tooltips.py，这里只做"从控件倒推该查哪一条"，逻辑集中。

为什么显示在底部提示条而不是浮动小黄条：浮动提示会挡住控件、要算位置、要处理
多显示器与 DPI，还容易和右键菜单打架；底栏是常驻区域，字号稳定、不遮挡任何东西，
与浏览器状态栏的观感一致（本工具本来就是"工具软件"，不是触屏应用）。
"""
from __future__ import annotations

import os
import tkinter as tk

from oseasy_toolkit.config import limits, paths, tooltips, ui

#: 能直接读出「可见文字」的控件类
TEXT_CLASSES = ("TButton", "TCheckbutton", "TRadiobutton", "TLabel", "TLabelframe")
#: 1.28.3 起把纯 tk.Label 也纳入按文字查表：工作区页签条上的 ＋ / ✕ / 页签名都是
#: tk.Label（ttk 的页签条画不出 ✕，只能自绘），不纳入的话它们只能退回整页说明。
TEXT_CLASSES = TEXT_CLASSES + ("Label",)

#: 需要按同行标签推断说明的控件类（输入框/下拉/数值框/进度条）
FIELD_CLASSES = ("TEntry", "TCombobox", "TSpinbox", "TScale", "TProgressbar")


def _widget_of(event):
    """把事件里的 widget 收敛成控件对象；不是控件就返回 None。

    为什么要这层：bind_all 会把**所有**控件的事件都送到这里，其中包括 Tk 自己在
    Tcl 侧创建的界面元素——ttk 的下拉列表窗（ttk::combobox::PopdownWindow）、
    tk_messageBox 的对话框、菜单等。这些在 Python 侧没有包装对象，event.widget
    是个 Tk 路径**字符串**，直接调 winfo_exists() 会抛 AttributeError；鼠标每划过
    一次下拉列表就刷一条 traceback（真机上满屏都是）。
    """
    widget = getattr(event, "widget", None)
    return widget if isinstance(widget, tk.Misc) else None


def _text_of(widget):
    """取控件可见文字；取不到返回空串。"""
    try:
        value = widget.cget("text")
    except Exception:            # noqa: BLE001 - 控件已销毁或没有 text 选项
        return ""
    return str(value or "").strip()


def _grid_cell(widget):
    """返回 (row, column) 整数坐标；不是 grid 布局返回 (None, None)。"""
    try:
        if widget.winfo_manager() != "grid":
            return None, None
        info = widget.grid_info()
        return int(info.get("row")), int(info.get("column"))
    except Exception:            # noqa: BLE001
        return None, None


def row_label(widget):
    """同一行、同一父容器里、列号更小的最右那个 TLabel 的文字。

    表单都是「标签 + 输入框」两格排一行，所以这就是输入框的名字（服务器/端口/…）。
    拿不到就退回 pack 顺序里的前一个 TLabel。
    """
    parent = getattr(widget, "master", None)
    if parent is None:
        return ""
    row, col = _grid_cell(widget)
    if row is None:
        # pack 布局（如「循环重复执行勾选项，每 [N] 毫秒」这种行内句子）：取前一个标签
        prev = ""
        try:
            for child in parent.winfo_children():
                if child is widget:
                    return prev
                if child.winfo_class() == "TLabel":
                    prev = _text_of(child)
        except tk.TclError:
            return ""
        return prev
    best = None
    try:
        for child in parent.winfo_children():
            if child is widget or child.winfo_class() != "TLabel":
                continue
            crow, ccol = _grid_cell(child)
            if crow is None or crow != row or ccol is None or ccol >= col:
                continue
            if best is None or ccol > best[0]:
                best = (ccol, _text_of(child))
    except tk.TclError:
        return ""
    return best[1] if best else ""


def _ancestor_attr(widget, name, depth=6):
    """沿父链找主题控件挂的提示属性（hint_key / hint_tab）。"""
    node = widget
    for _ in range(depth):
        if node is None:
            break
        try:
            value = getattr(node, name, None)
        except Exception:        # noqa: BLE001
            value = None
        if value:
            return value
        node = getattr(node, "master", None)
    return None


def group_text(widget):
    """最近的 LabelFrame / 主题卡片标题：组内控件的兜底说明靠它。"""
    node = getattr(widget, "master", None)
    for _ in range(8):
        if node is None:
            break
        try:
            section = getattr(node, "section_title", None)
            if section:
                return str(section)
            if node.winfo_class() == "TLabelframe":
                return _text_of(node)
        except tk.TclError:
            return ""
        node = getattr(node, "master", None)
    return ""


def page_key(app, widget):
    """控件所在页签的属性名（teacher/student/…）；不在任何页签里返回空串。

    结果缓存在控件自身（``_hint_page_key``）：控件的页签归属不会变，
    算一次就够，避免每次 Enter 都走 40 层 × 已建页签数的身份比对。
    """
    cached = getattr(widget, "_hint_page_key", None)
    if cached is not None:
        return cached
    names = getattr(app, "_hint_pages", None)
    if names is None:
        names = [spec[0] for spec in _tab_specs()]
        try:
            app._hint_pages = names
        except Exception:        # noqa: BLE001 - 只读对象，退化即可
            pass
    # 只查**已经建出来**的页签：页签是按需构建的，这里若用 getattr 逐个比对，
    # 悬停一次就会把十二页全建一遍（等于把「启动慢」原封不动搬到第一次划鼠标）
    probe = getattr(app, "built_page", None)
    pages = []
    for name in names:
        page = probe(name) if callable(probe) else getattr(app, name, None)
        if page is not None:
            pages.append((name, page))
    result = ""
    node = widget
    for _ in range(40):
        if node is None:
            break
        for name, page in pages:
            if page is node:
                result = name
                break
        if result:
            break
        node = getattr(node, "master", None)
    try:
        widget._hint_page_key = result
    except Exception:            # noqa: BLE001 - 控件已销毁
        pass
    return result


def _tab_specs():
    """延迟导入页签表（hints 在 app 层，导入不会成环，但保持惰性更稳）。"""
    try:
        from oseasy_toolkit.app.gui.constants import TAB_SPECS
        return TAB_SPECS
    except Exception:            # noqa: BLE001
        return ()


def describe(app, widget):
    """按 config/tooltips.py 的查表顺序给出一句说明；查不到返回空串。"""
    if widget is None:
        return ""
    page = page_key(app, widget)
    page_hints = tooltips.HINTS.get(page, {})
    cls = ""
    try:
        cls = widget.winfo_class()
    except tk.TclError:
        return ""

    text = _text_of(widget) if cls in TEXT_CLASSES else ""
    if text and getattr(widget, "hint_tab", False):
        hit = tooltips.TABS.get(text)
        if hit:
            return hit
    if text:
        hit = page_hints.get(text) or tooltips.COMMON.get(text)
        if hit:
            return hit
        if cls == "TLabelframe":
            # 分组标题本身就在 GROUPS 里：停在整个框上时讲这一组，而不是退回整页说明
            hit = tooltips.GROUPS.get(text)
            if hit:
                return hit
    hint_key = _ancestor_attr(widget, "hint_key")
    if hint_key:
        hit = (page_hints.get(hint_key) or tooltips.COMMON.get(hint_key)
               or tooltips.GROUPS.get(hint_key)
               or tooltips.TABS.get(hint_key))
        if hit:
            return hit
    if cls in FIELD_CLASSES:
        label = row_label(widget)
        if label:
            hit = page_hints.get(label) or tooltips.COMMON.get(label)
            if hit:
                return hit
    group = group_text(widget)
    if group:
        # 分组名可能跨页重名（「网络」在解锁页与配置页都有），先查按页覆盖
        hit = tooltips.GROUP_OVERRIDES.get(page, {}).get(group) \
            or tooltips.GROUPS.get(group)
        if hit:
            return hit
    if page:
        hit = tooltips.PAGES.get(page)
        if hit:
            return hit
    hit = tooltips.BY_CLASS.get(cls)
    return hit or ""


def clip(text, limit=None):
    """按显示长度截断（底部只有一行，长文案会被窗口边框吃掉）。"""
    limit = limits.HINT_MAX_CHARS if limit is None else limit
    text = " ".join(str(text or "").split())
    if len(text) <= limit:
        return text
    return text[:limit - 1] + "…"


class HintBar(object):
    """把悬停说明写进 app.hint（底部提示条读它）。

    <Leave> 不立刻清空：指针从子控件移到父容器时会先 Leave 再 Enter，清早了就闪一下。
    所以延后 HINT_RESTORE_MS 再清，期间来了新的 Enter 就取消这次清除。
    """

    def __init__(self, app):
        self.app = app
        self._timer = None
        self._last = ""
        self._notebooks = set()

    # ---- 安装 ----
    def install(self):
        root = self.app
        root.bind_all("<Enter>", self._on_enter, add="+")
        root.bind_all("<Leave>", self._on_leave, add="+")
        root.bind_all("<Destroy>", self._on_destroy, add="+")
        return self

    def stop(self):
        """窗口销毁前解绑：bind_all 的回调在 Tk 销毁后还会被排队执行。"""
        self._cancel()
        root = self.app
        for seq, fn in (("<Enter>", self._on_enter), ("<Leave>", self._on_leave),
                        ("<Destroy>", self._on_destroy)):
            try:
                root.unbind_all(seq)
            except tk.TclError:
                pass
        self._notebooks.clear()

    # ---- 事件 ----
    def _on_destroy(self, event):
        """控件销毁时（如切换页面后重建）把它的页签绑定丢掉，顺便停计时器。"""
        if _widget_of(event) is self.app:
            self.stop()

    def _on_enter(self, event):
        if self._dragging():
            return
        widget = _widget_of(event)
        if widget is None:
            # Tk 在 Tcl 侧建的界面元素（下拉列表窗/消息框/菜单）：没有说明可查，跳过
            return
        try:
            if not widget.winfo_exists():
                return
        except tk.TclError:
            return
        self._cancel()
        text = describe(self.app, widget)
        if not text:
            # 没有专门说明的容器（Frame/Panedwindow）不代表要清空：保持上一条，避免闪
            return
        self._show(text)
        if widget.winfo_class() == "TNotebook":
            self._watch_notebook(widget)

    def _on_leave(self, _event):
        if self._dragging():
            return
        self._schedule_clear()

    def _watch_notebook(self, book):
        """页签的 <Enter> 落在 Notebook 本体上，具体是哪个页签要看指针坐标。"""
        if book in self._notebooks:
            return
        self._notebooks.add(book)
        try:
            book.bind("<Motion>", self._on_notebook_motion, add="+")
        except tk.TclError:
            pass

    def _on_notebook_motion(self, event):
        if self._dragging():
            return
        book = _widget_of(event)
        if book is None:
            return
        try:
            index = book.index("@%d,%d" % (event.x, event.y))
            text = str(book.tab(index, "text"))
        except (tk.TclError, Exception):    # noqa: BLE001 - 不在任何页签上
            return
        hit = tooltips.TABS.get(text)
        if hit:
            self._show(hit)

    # ---- 提示条 ----
    def _show(self, text):
        if self._dragging():
            return
        body = ui.HINT_PREFIX + clip(text)
        if body == self._last:
            return
        self._last = body
        try:
            self.app.hint.set(body)
        except tk.TclError:
            pass

    def _schedule_clear(self):
        if self._dragging():
            return
        self._cancel()
        try:
            from oseasy_toolkit.features.preferences import timing
            delay = timing.get_int("hint.restore_ms")
        except Exception:            # noqa: BLE001 - 偏好读不到就用出厂值
            delay = limits.HINT_RESTORE_MS
        try:
            self._timer = self.app.after(delay, self._clear)
        except tk.TclError:
            self._timer = None

    def _clear(self):
        self._timer = None
        self._last = ""
        try:
            self.app.hint.set("")
        except tk.TclError:
            pass

    def _cancel(self):
        if self._timer is not None:
            try:
                self.app.after_cancel(self._timer)
            except Exception:    # noqa: BLE001
                pass
            self._timer = None

    def _dragging(self):
        guard = getattr(self.app, "drag_guard", None)
        return bool(guard is not None and getattr(guard, "active", False))


def screenshot_mode():
    """截图模式（OSEASY_SCREENSHOT=1）：不装悬停，让底栏稳定显示常驻文案。"""
    return bool(os.environ.get(paths.SCREENSHOT_ENV))


def install(app):
    """装一次，覆盖此后创建的所有控件。"""
    bar = HintBar(app)
    if screenshot_mode():
        return bar
    return bar.install()


__all__ = ["install", "describe", "clip", "row_label", "group_text", "page_key",
           "HintBar", "TEXT_CLASSES", "FIELD_CLASSES"]
