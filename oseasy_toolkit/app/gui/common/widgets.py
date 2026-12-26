# -*- coding: utf-8 -*-
"""GUI 公共组件：日志面板、动态表单、后台任务封装。"""
from __future__ import annotations

import queue
import re
import sys
import threading
import time
import traceback
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.popup_menu import PopupMenu
from oseasy_toolkit.config import limits, ui

#: 日志分级配色；具体内容在 config/ui.py（改颜色不必碰代码）
#: 字体在 LogPanel 里按运行时真实族名补上：TkDefaultFont 是"命名字体"不是族名，
#: 直接放进 font=("TkDefaultFont", 9) 在非 Windows 下会静默失效（R68）。
LOG_TAGS = ui.LOG_TAGS


def font_family(widget, name="TkDefaultFont"):
    """取命名字体的真实族名；取不到时返回 None（调用方回退默认字体）。"""
    try:
        from tkinter import font as tkfont
        return tkfont.nametofont(name, widget).actual("family")
    except Exception:
        return None


def trim_text(widget, max_lines=limits.LOG_MAX_LINES, cut=limits.LOG_TRIM_CHUNK):
    """Text 控件超过 max_lines 行时从顶部裁掉 cut 行。

    LogPanel 与 Agent 命令终端共用（R35）：两者都是"只追加"的输出区，长时间运行
    后 Tk Text 里堆几十万行会明显拖慢滚动与重绘。
    """
    try:
        lines = int(widget.index("end-1c").split(".")[0])
        if lines > max_lines:
            widget.delete("1.0", "%d.0" % (cut + 1))
    except (tk.TclError, ValueError):
        pass


class LogPanel(ttk.Frame):
    def __init__(self, parent, height=limits.LOG_PANEL_HEIGHT, **kw):
        ttk.Frame.__init__(self, parent, **kw)
        # width 必须给：tk.Text 默认 80 字符 ≈ 646px 的**请求宽度**，会把所在的栏
        # 顶到这么宽；三栏合计超过窗口时 columnconfigure 的 weight 失效，中间
        # （干活的那一栏）就被压窄。日志实际宽度由网格的 weight 决定（1.41.0）。
        self.text = tk.Text(self, height=height, width=24, wrap="word",
                            state="disabled",
                            font=(ui.MONO_FAMILIES[0], ui.BASE_FONT_SIZE),
                            background=ui.LOG_BACKGROUND)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=bar.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        for tag, cfg in LOG_TAGS.items():
            self.text.tag_configure(tag, **cfg)
        family = font_family(self)
        if family:
            self.text.tag_configure("head", font=(family, 9, "bold"))
        self._count = 0

    def log(self, text, tag="info"):
        self.text.configure(state="normal")
        self.text.insert("end", time.strftime("[%H:%M:%S] ") + str(text) + "\n", tag)
        self._count += 1
        # 超过 5000 行裁掉前 500 行（与 Agent 终端共用同一个裁剪函数）
        trim_text(self.text)
        self.text.see("end")
        self.text.configure(state="disabled")

    def clear(self):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.configure(state="disabled")
        self._count = 0

    def dump(self):
        return self.text.get("1.0", "end")


def add_log_panel(log, parent, height=limits.LOG_SUB_HEIGHT):
    """在 parent 里建一块日志格并接到 log（LogFanout 也行，单个 LogPanel 也行）。

    工具子页（备份 / 密码 / 假截图 / 广播窗口化）都必须有自己的日志格：它们的
    结果只写进 PatchTab 的 fanout，如果不显示在本页，用户点完按钮会以为没反应。
    返回建好的面板，由调用方 pack/grid。
    """
    panel = LogPanel(parent, height=height)
    if hasattr(log, "add"):
        return log.add(panel)
    return panel


class LogFanout(object):
    """一份日志投到多个面板：各子页都能看到同一串消息，而不用把面板搬来搬去。

    典型用途：补丁页拆成「内存 patch / 文件 patch」两个页签后，两个页都要有日志格。
    面板可以晚于对象创建（`add`），所以先建 LogFanout 再建页面是安全的。
    """

    def __init__(self, *panels):
        self.panels = [p for p in panels if p is not None]

    def add(self, panel):
        """登记一个面板；重复登记无害。"""
        if panel is not None and panel not in self.panels:
            self.panels.append(panel)
        return panel

    def log(self, text, tag="info"):
        for panel in list(self.panels):
            try:
                panel.log(text, tag)
            except Exception:        # noqa: BLE001 - 某一块面板坏了不能拖垮日志
                pass

    def clear(self):
        for panel in list(self.panels):
            try:
                panel.clear()
            except Exception:        # noqa: BLE001
                pass

    def dump(self):
        return self.panels[0].dump() if self.panels else ""


class FormBuilder(ttk.Frame):
    """按字段描述生成表单（C2：fields 为 dict 列表，过渡期兼容旧四元组）。

    dict 字段：{"name", "type", "default", "hint", "required", "choices"}
      * type: str / int / bool / choice；旧键名 kind 作为 type 的别名读取
      * required 为真时标签加星号
    旧格式：[name, default, hint, required]，按 str 渲染（过渡期兼容）
    渲染：int → 带数字校验的输入框；bool → 复选框；choice → 只读下拉；其它 → 文本框。
    """

    TYPES = ("str", "int", "bool", "choice")
    # 整数输入框允许的写法：十进制或 0x 十六进制（9030 的 broadcast 支持 0x10）
    INT_RE = re.compile(r"^[+-]?(?:0[xX][0-9a-fA-F]+|[0-9]+)?$")

    def __init__(self, parent, fields, columns=2, **kw):
        ttk.Frame.__init__(self, parent, **kw)
        self.vars = {}
        self.widgets = {}
        self.fields = [self.normalize_field(f) for f in (fields or [])]
        for row, f in enumerate(self.fields):
            name = f["name"]
            kind = f["type"]
            if kind == "bool":
                var = tk.BooleanVar(value=bool(f["default"]))
            else:
                var = tk.StringVar(value="" if f["default"] is None else str(f["default"]))
            self.vars[name] = var
            label = ttk.Label(self, text=name + ("*" if f["required"] else ""))
            label.grid(row=row, column=0, sticky="w", padx=(0, 6), pady=2)
            if kind == "bool":
                w = ttk.Checkbutton(self, variable=var)
            elif kind == "choice":
                w = ttk.Combobox(self, textvariable=var, values=list(f["choices"]),
                                 state="readonly", width=22)
            elif kind == "int":
                # 只允许数字/0x 十六进制：输错立刻拒输入，不必等点发送才报错
                w = ttk.Entry(self, textvariable=var, width=26, validate="key",
                              validatecommand=(self.register(self._validate_int), "%P"))
            else:
                w = ttk.Entry(self, textvariable=var, width=26)
            w.grid(row=row, column=1, sticky="we", pady=2)
            if f["hint"]:
                # 提示文字过长时换行，否则会把输入框挤成一条竖线
                ttk.Label(self, text=f["hint"], foreground="#666666",
                          wraplength=210, justify="left").grid(
                    row=row, column=2, sticky="w", padx=(8, 0))
            self.widgets[name] = w
        if not self.fields:
            # 无字段命令：给一句明确提示，而不是留一个空的表单容器（会渲染成一条空凹槽）
            ttk.Label(self, text="该命令无参数，直接发送",
                      foreground="#666666").grid(row=0, column=0, sticky="w")
        self.columnconfigure(1, weight=1, minsize=150)

    @staticmethod
    def normalize_field(f):
        """把 C2 dict 或旧四元组统一成内部 dict（未知 type 回退 str）。"""
        if isinstance(f, dict):
            kind = str(f.get("type") or f.get("kind") or "str")
            if kind not in FormBuilder.TYPES:
                kind = "str"
            return {"name": f.get("name") or "", "type": kind,
                    "default": f.get("default"), "hint": f.get("hint") or "",
                    "required": bool(f.get("required")),
                    "choices": list(f.get("choices") or [])}
        seq = list(f) if isinstance(f, (list, tuple)) else [f]
        seq = seq + [None] * max(0, 4 - len(seq))
        return {"name": seq[0] or "", "type": "str", "default": seq[1],
                "hint": seq[2] or "", "required": bool(seq[3]), "choices": []}

    def _validate_int(self, proposed):
        return bool(self.INT_RE.match(proposed or ""))

    def get(self):
        out = {}
        for name, var in self.vars.items():
            out[name] = var.get()
        return out


class CommandTable(ttk.Frame):
    """左侧命令列表 + 过滤框。"""

    def __init__(self, parent, rows, columns=("type", "desc", "risk"), on_select=None):
        ttk.Frame.__init__(self, parent)
        self.all_rows = list(rows)
        self.on_select = on_select
        top = ttk.Frame(self)
        top.grid(row=0, column=0, sticky="we")
        ttk.Label(top, text="过滤").pack(side="left")
        self.filter_var = tk.StringVar()
        self.filter_var.trace_add("write", lambda *a: self._refill())
        ttk.Entry(top, textvariable=self.filter_var, width=18).pack(side="left", padx=4, fill="x", expand=True)
        self.tree = ttk.Treeview(self, columns=columns, show="headings", selectmode="browse", height=14)
        # 请求宽度要小：Treeview 的「请求宽度」= 各列 width 之和，而它会把整栏撑到
        # 这个宽度以上——三栏合计超过窗口时，columnconfigure 的 weight 就失效，
        # 中间（干活的那一栏）被压到 200 多像素。多出来的宽度由 stretch 分配。
        widths = {"type": 120, "desc": 180, "risk": 44}
        # 列宽按比例给，并允许自行拉宽：写死宽度会让这个表成为左栏的"最小宽度来源"
        # （三栏加起来超过窗口，中栏就被压成一条）。stretch=True 之后多出来的宽度
        # 分给各列，而不是留在表尾（1.41.0）。
        weights = {"type": 34, "desc": 56, "risk": 10}
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=widths.get(col, 100), minwidth=60,
                             stretch=True)
        self._col_weights = weights
        self.tree.grid(row=1, column=0, sticky="nsew")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        bar.grid(row=1, column=1, sticky="ns")
        self.rowconfigure(1, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.bind("<<TreeviewSelect>>", self._selected)
        self._refill()

    def _refill(self):
        kw = self.filter_var.get().strip().lower()
        self.tree.delete(*self.tree.get_children())
        for row in self.all_rows:
            if kw and kw not in " ".join(str(x) for x in row).lower():
                continue
            self.tree.insert("", "end", values=row)

    def _selected(self, _evt=None):
        sel = self.tree.selection()
        if sel and self.on_select:
            values = self.tree.item(sel[0], "values")
            self.on_select(values[0])


class Background(object):
    """后台线程执行 + 队列回主线程（线程安全地更新 Tk）。

    on_internal_error: 回调自身抛异常时的出口（app 接到状态栏/日志）。此前这里
    是 except Exception: pass，任何 on_done 的 bug 都表现成"界面没反应"（R30）。
    """

    def __init__(self, root, on_internal_error=None):
        self.root = root
        self.q = queue.Queue()
        self.on_internal_error = on_internal_error
        self._stopped = False
        self._pump_id = self.root.after(self._pump_ms(), self._pump)

    @staticmethod
    def _pump_ms():
        """回调检查间隔（毫秒）：可在「间隔设置」里改，改完下一轮就生效。"""
        from oseasy_toolkit.features.preferences import timing
        return timing.get_int("pump.tick_ms")

    def post(self, fn):
        """从任意线程把一个无参回调排到主线程执行。"""
        if self._stopped:
            return
        self.q.put((lambda _r: fn(), None, None))

    def submit(self, fn, on_done=None, on_error=None):
        """在后台线程执行 fn；结果经队列回主线程交给 on_done/on_error。

        SystemExit（例如 pcap.main 的正常退出）也必须回报，否则该次任务既不成功
        也不失败；KeyboardInterrupt 照常向上抛，交给主线程处理（R31）。
        """
        def worker():
            try:
                res = fn()
            except KeyboardInterrupt:
                raise
            except SystemExit as exc:
                code = getattr(exc, "code", None)
                self.q.put((on_error, None,
                            RuntimeError("任务提前退出（SystemExit: %s）" % (code,))))
                return
            except BaseException as exc:  # noqa: BLE001 - 后台线程不能静默死掉
                self.q.put((on_error, None, exc))
                return
            self.q.put((on_done, res, None))
        threading.Thread(target=worker, daemon=True).start()

    def stop(self):
        """窗口销毁前停泵：取消挂起的 after，之后 post 直接丢弃。"""
        self._stopped = True
        if self._pump_id is not None:
            try:
                self.root.after_cancel(self._pump_id)
            except Exception:
                pass
            self._pump_id = None

    @staticmethod
    def _destroyed_tcl_error(exc):
        """窗口已销毁时的 TclError（invalid command name ...）不值得刷屏。"""
        return isinstance(exc, tk.TclError) and "invalid command name" in str(exc)

    def _report_internal(self, exc):
        if self._destroyed_tcl_error(exc):
            return
        traceback.print_exc()
        if self.on_internal_error is not None:
            try:
                self.on_internal_error(exc)
            except Exception:
                traceback.print_exc()

    def _pump(self):
        self._pump_id = None
        if self._stopped:
            return
        guard = getattr(self.root, "drag_guard", None)
        if guard is not None and getattr(guard, "active", False):
            # 拖动窗口期间降频：不处理回调队列，减小主线程与 modal move loop 的争抢
            try:
                self._pump_id = self.root.after(max(self._pump_ms(), 300), self._pump)
            except tk.TclError:
                self._stopped = True
            return
        while True:
            try:
                cb, res, err = self.q.get_nowait()
            except queue.Empty:
                break
            try:
                if err is not None:
                    if cb:
                        cb(err)
                elif cb:
                    cb(res)
            except Exception as exc:  # 回调里的 bug 必须可见，不能吞
                self._report_internal(exc)
        if not self._stopped:
            try:
                self._pump_id = self.root.after(self._pump_ms(), self._pump)
            except tk.TclError:
                self._stopped = True


def labeled_entry(parent, label, var, width=26, row=None, col=0):
    ttk.Label(parent, text=label).grid(row=row, column=col, sticky="w", padx=(0, 6), pady=2)
    e = ttk.Entry(parent, textvariable=var, width=width)
    e.grid(row=row, column=col + 1, sticky="we", pady=2)
    return e


class TextPrompt(tk.Toplevel):
    """单行文本输入对话框（替代 tkinter.simpledialog.askstring）。

    simpledialog 用的是 1980 年代那套 tk 原生控件：没有图标、没有主题、
    按钮是方角灰块，和本工具的其他窗口完全是两种风格。这里用 ttk 自己搭一个
    小窗口：标题 / 说明 / 输入框 / 确定取消，Enter 提交、Esc 取消、
    打开即全选，位置居中在父窗口上。
    """

    def __init__(self, parent, title, prompt, initial="", show=None, width=42):
        tk.Toplevel.__init__(self, parent)
        self.withdraw()
        self.title(title)
        self.resizable(True, False)
        self.transient(parent.winfo_toplevel())
        self.result = None
        outer = ttk.Frame(self, padding=12)
        outer.pack(fill="both", expand=True)
        ttk.Label(outer, text=prompt or title, justify="left",
                  wraplength=380).pack(anchor="w")
        self.var = tk.StringVar(value="" if initial is None else str(initial))
        self.entry = ttk.Entry(outer, textvariable=self.var, width=width,
                               show=show or "")
        self.entry.pack(fill="x", pady=(8, 0))
        bar = ttk.Frame(outer)
        bar.pack(fill="x", pady=(12, 0))
        ttk.Button(bar, text="取消", width=8,
                   command=self._cancel).pack(side="right")
        self.btn_ok = ttk.Button(bar, text="确定", width=8, command=self._ok)
        self.btn_ok.pack(side="right", padx=(0, 6))
        self.entry.bind("<Return>", lambda _e: self._ok())
        self.entry.bind("<Escape>", lambda _e: self._cancel())
        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self._place(parent)
        self.deiconify()
        self.entry.focus_set()
        try:
            self.entry.select_range(0, "end")
            self.entry.icursor("end")
        except tk.TclError:
            pass
        # 输入类对话框用局部 grab：只挡父窗口，不挡整个应用的其他顶层窗
        try:
            self.grab_set()
        except tk.TclError:
            pass

    def _place(self, parent):
        try:
            self.update_idletasks()
            w = max(320, self.winfo_reqwidth())
            h = self.winfo_reqheight()
            top = parent.winfo_toplevel()
            x = top.winfo_rootx() + max(0, (top.winfo_width() - w) // 2)
            y = top.winfo_rooty() + max(0, (top.winfo_height() - h) // 3)
            self.geometry("%dx%d+%d+%d" % (w, h, x, y))
        except tk.TclError:
            pass

    def _ok(self):
        self.result = self.var.get()
        self._close()

    def _cancel(self):
        self.result = None
        self._close()

    def _close(self):
        try:
            self.grab_release()
        except tk.TclError:
            pass
        self.destroy()


def save_text_dialog(parent, text, initialfile, defaultextension=".txt",
                     title=None):
    """弹保存对话框把 text 写盘。返回 (路径, 错误说明)；取消时路径为 None。

    抽出来是因为「保存日志」在补丁页与「其他」页各写了一遍（含 OSError 处理）。
    """
    kwargs = {"defaultextension": defaultextension, "initialfile": initialfile}
    if title:
        kwargs["title"] = title
    if parent is not None:
        kwargs["parent"] = parent
    path = filedialog.asksaveasfilename(**kwargs)
    if not path:
        return None, ""
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)
    except OSError as exc:
        return None, str(exc)
    return path, ""


def ask_text(parent, title, prompt, initial="", show=None):
    """弹出单行输入框并返回字符串；取消返回 None。"""
    dlg = TextPrompt(parent, title, prompt, initial=initial, show=show)
    try:
        parent.wait_window(dlg)
    except tk.TclError:
        return None
    return dlg.result


class ContextMenu(object):
    """单行输入框 + 多行文本区的右键菜单。

    条目顺序照 Windows 惯例：撤消／剪切／复制／粘贴／删除 → 全选，
    自定义的「清空」单独排在最后；不适用的项直接不出现（如只读文本没有
    剪切/粘贴），不可用的项置灰。

    外观：**不直接用 tk.Menu**。tk.Menu 在 Windows 上并不是系统原生菜单，而是
    Tk 自己拿 3D 立体边框画的（灰底 + 凸起边框，Win95/2000 那一代的观感），
    无法通过 ttk 主题改扁平。显示层交给 common/popup_menu.py：Windows 下直接调
    Win32 的 CreatePopupMenu + TrackPopupMenu，得到与资源管理器一致的**系统原生
    菜单**（跟随系统主题、圆角、原生悬停高亮）；其他平台才回退 tk.Menu。
    本类只负责「该显示哪些条目」这一层逻辑。
    """

    def __init__(self, root):
        self.root = root
        self.widget = None
        self.menu = PopupMenu(root)
        root.bind_all("<Button-3>", self._on_right_click, add="+")
        if sys.platform == "darwin":
            # macOS 的右键是 Button-2，另有 Control+左键
            root.bind_all("<Button-2>", self._on_right_click, add="+")
            root.bind_all("<Control-Button-1>", self._on_right_click, add="+")

    # ---- 能力探测 ----
    @staticmethod
    def _text_state(widget):
        try:
            return str(widget.cget("state"))
        except tk.TclError:
            return "normal"

    @staticmethod
    def _has_selection(widget):
        try:
            if isinstance(widget, tk.Text):
                return bool(widget.tag_ranges("sel"))
            return bool(widget.selection_present())
        except tk.TclError:
            return False

    @staticmethod
    def _entry_state(widget):
        try:
            return set(widget.state())
        except Exception:
            return set()

    def _clear_handler(self, widget):
        """找到「清空」该调谁。

        优先级：① 控件显式注入的 _ctx_clear（Agent 黑色终端这类深层嵌套控件靠它）；
        ② 只读 Text 沿祖先链最多 4 层找 clear()/_clear_out()（日志面板就是这形态）。
        普通输入框与可编辑文本一律不给「清空」：向上猜会命中无关页签的 clear()，
        表现为随便一个输入框右键都多出「清空」——放宽层数时踩到过这个坑（R70）。
        """
        fn = getattr(widget, "_ctx_clear", None)
        if callable(fn):
            return fn
        if not isinstance(widget, tk.Text):
            return None
        if self._text_state(widget) not in ("disabled", "readonly"):
            return None
        node = getattr(widget, "master", None)
        for _ in range(4):
            if node is None:
                break
            for name in ("clear", "_clear_out"):
                fn = getattr(node, name, None)
                if callable(fn):
                    return fn
            node = getattr(node, "master", None)
        return None

    # ---- 事件 ----
    def _on_right_click(self, event):
        widget = event.widget
        if not isinstance(widget, (ttk.Entry, tk.Text)):
            return None
        try:
            widget.focus_set()          # 菜单动作打给「刚右键的那个控件」
        except tk.TclError:
            pass
        # 原生菜单是模态的，期间光标会停在菜单上：临时改成箭头，否则显示 I-beam
        prev = None
        try:
            prev = widget.cget("cursor")
            widget.configure(cursor="arrow")
        except Exception:
            prev = None
        try:
            self.post(widget, event.x_root, event.y_root)
        finally:
            try:
                widget.configure(cursor=prev or "")
            except Exception:
                pass
        return "break"

    # ---- 菜单内容 ----
    def _spec(self, widget):
        """按控件类型与当前状态给出 (标签, 快捷键, 动作, 是否可用) 序列。"""
        items = []
        if isinstance(widget, ttk.Entry):
            states = self._entry_state(widget)
            locked = bool(states & {"readonly", "disabled"})
            sel = self._has_selection(widget)
            items.append(("剪切", "Ctrl+X", lambda: self._fire("<<Cut>>"), sel and not locked))
            items.append(("复制", "Ctrl+C", lambda: self._fire("<<Copy>>"), sel))
            items.append(("粘贴", "Ctrl+V", lambda: self._fire("<<Paste>>"), not locked))
            items.append(("删除", "Del", lambda: self._fire("<<Clear>>"), sel and not locked))
            items.append((None, None, None, None))
            items.append(("全选", "Ctrl+A", lambda: self._fire("<<SelectAll>>"), not locked))
            return items

        # 多行文本区
        editable = self._text_state(widget) != "disabled"
        sel = self._has_selection(widget)
        try:
            can_undo = bool(int(widget.cget("undo")))
        except (tk.TclError, ValueError):
            can_undo = False
        if editable and can_undo:
            items.append(("撤消", "Ctrl+Z", lambda: self._fire("<<Undo>>"), True))
        if editable:
            items.append(("剪切", "Ctrl+X", lambda: self._fire("<<Cut>>"), sel))
        items.append(("复制", "Ctrl+C", lambda: self._fire("<<Copy>>"), sel))
        if editable:
            items.append(("粘贴", "Ctrl+V", lambda: self._fire("<<Paste>>"), True))
            items.append(("删除", "Del", lambda: self._fire("<<Clear>>"), sel))
            items.append((None, None, None, None))
        items.append(("全选", "Ctrl+A", lambda: self._fire("<<SelectAll>>"), True))
        clear = self._clear_handler(widget)
        if clear is not None:
            items.append((None, None, None, None))
            items.append(("清空", None, clear, True))
        return items

    def post(self, widget, x_root, y_root):
        """在 (x_root, y_root) 弹出菜单：条目由 _spec 决定，显示交给 PopupMenu。"""
        self.widget = widget
        items = []
        for label, accel, action, enabled in self._spec(widget):
            if label is None:
                items.append((None, None, None, None))
                continue
            items.append((label, accel or "", action, bool(enabled)))
        self.menu.post(x_root, y_root, items)

    def _fire(self, virtual_event):
        widget = self.widget
        if widget is None:
            return
        try:
            if widget.winfo_exists():
                widget.event_generate(virtual_event)
        except tk.TclError:
            pass


def install_context_menus(root):
    """应用启动时装一次：覆盖所有 ttk.Entry / ttk.Combobox 与 tk.Text。"""
    return ContextMenu(root)


class EntryDragScroll(object):
    """让单行输入框「拖选到边界后自动滚动」变顺。

    根因（Tk 侧，不是本工具的代码）：ttk 的 *TEntry* 类绑定在指针拖出控件后
    走 ttk::Repeatedly + ttk::entry::AutoScroll，而 ttk/utils.tcl 里
    Repeat(delay)=300ms、Repeat(interval)=100ms，AutoScroll 每次只滚 2 个
    字符。也就是说：拖出边界先僵住 300ms，之后每 100ms 猛跳 2 个字符——手感
    就是「一卡一卡」。

    这里取消它那只慢速定时器（ttk::CancelRepeat），改用 15ms 一档、按指针
    离边界多远滚 1~4 个字符，再用 ttk::entry::DragTo 续上选区，滚动即连续。
    """

    TICK_MS = 15      # 每档间隔，越小越顺
    MAX_STEP = 4      # 单档最多滚几个字符（指针离得越远越快）
    STEP_DIST = 24    # 每超出 24 像素多滚一个字符

    def __init__(self, root):
        self.root = root
        self._widget = None
        self._timer = None
        self._x = 0        # 最近一次拖拽事件的 x（ttk 也是用事件坐标判断边界）
        # 依赖 ttk 的 DragTo（Tk 8.6 / 9.0 都有）；没有就保持原生行为，不报错
        try:
            self.enabled = bool(root.tk.call("info", "procs", "ttk::entry::DragTo"))
        except Exception:
            self.enabled = False
        if not self.enabled:
            return
        root.bind_all("<B1-Motion>", self._on_motion, add="+")
        root.bind_all("<B1-Leave>", self._on_leave, add="+")
        root.bind_all("<B1-Enter>", self._on_stop, add="+")
        root.bind_all("<ButtonRelease-1>", self._on_stop, add="+")

    # ---- 边界 ----
    @staticmethod
    def _outside(widget, x):
        return x < 0 or x > widget.winfo_width()

    def _cancel_stock(self):
        """停掉 ttk 自带那只 300ms/100ms 的定时器——它不停就会继续一跳一跳。"""
        try:
            self.root.tk.call("ttk::CancelRepeat")
        except Exception:
            pass

    # ---- 事件 ----
    def _on_motion(self, event):
        widget = event.widget
        if not isinstance(widget, ttk.Entry):
            return
        guard = getattr(self.root, "drag_guard", None)
        if guard is not None and getattr(guard, "active", False):
            return
        try:
            if self._outside(widget, event.x):
                self._x = event.x
                self._begin(widget)
            elif widget is self._widget:
                self._finish()
        except tk.TclError:
            self._finish()

    def _on_leave(self, event):
        widget = event.widget
        if not isinstance(widget, ttk.Entry):
            return
        try:
            self._x = event.x
            if self._outside(widget, event.x):
                self._begin(widget)
        except tk.TclError:
            self._finish()

    def _on_stop(self, _event):
        self._finish()

    # ---- 滚动循环 ----
    def _begin(self, widget):
        self._cancel_stock()
        if widget is not self._widget:
            self._finish()
            self._widget = widget
        if self._timer is None:
            self._timer = self.root.after(self.TICK_MS, self._tick)

    def _finish(self):
        if self._timer is not None:
            try:
                self.root.after_cancel(self._timer)
            except Exception:
                pass
            self._timer = None
        self._widget = None

    def _tick(self):
        self._timer = None
        widget = self._widget
        if widget is None:
            return
        try:
            if not widget.winfo_exists():
                self._finish()
                return
            width = widget.winfo_width()
            x = self._x
            if x < 0:
                step = min(self.MAX_STEP, 1 + (-x) // self.STEP_DIST)
                widget.xview_scroll(-step, "units")
            elif x > width:
                step = min(self.MAX_STEP, 1 + (x - width) // self.STEP_DIST)
                widget.xview_scroll(step, "units")
            else:
                # 指针回到框内：交回 ttk 的常规拖选
                self._finish()
                return
            widget.tk.call("ttk::entry::DragTo", widget._w, x)
            self._timer = self.root.after(self.TICK_MS, self._tick)
        except tk.TclError:
            self._finish()


def install_entry_drag_scroll(root):
    """在应用启动时装一次，覆盖此后创建的所有 ttk.Entry。"""
    return EntryDragScroll(root)
