# -*- coding: utf-8 -*-
"""主窗口：Notebook 组织全部功能页签。"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox, ttk

from ..version import __version__
from . import theme
from .tabs_9003 import StudentTab, TeacherTab
from .tabs_net import ArpTab, Liss8045Tab, Mmpc9030Tab
from .tabs_patch import PatchTab
from .tabs_tools import AnalysisTab, CaptureTab
from .widgets import Background, install_context_menus, install_entry_drag_scroll

TITLE = "OsEasy-ToolKit %s — 授权测试专用" % __version__


class ToolKitApp(tk.Tk):
    def __init__(self):
        tk.Tk.__init__(self)
        self.title(TITLE)
        self.geometry("1360x860")
        self.minsize(1180, 720)
        self.theme_name, self.style = theme.setup(self)
        self.bg = Background(self)
        self._build_menu()
        self._build_tabs()
        self._build_status()
        # 单行输入框拖选到边界后的自动滚动（ttk 默认 300ms/100ms 才滚 2 字符，很顿）
        self.entry_scroll = install_entry_drag_scroll(self)
        # 右键菜单：单行输入框 + 多行文本区（撤消/剪切/复制/粘贴/删除/全选/清空）
        self.ctx_menu = install_context_menus(self)

    def _build_menu(self):
        menubar = tk.Menu(self)
        m_file = tk.Menu(menubar, tearoff=False)
        m_file.add_command(label="退出", command=self.on_close)
        menubar.add_cascade(label="文件", menu=m_file)
        m_help = tk.Menu(menubar, tearoff=False)
        m_help.add_command(label="关于", command=self._about)
        menubar.add_cascade(label="帮助", menu=m_help)
        self.config(menu=menubar)

    def _build_tabs(self):
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=4, pady=(4, 0))
        self.nb = nb
        self.teacher = TeacherTab(nb, self)
        self.student = StudentTab(nb, self)
        self.mmpc = Mmpc9030Tab(nb, self)
        self.liss = Liss8045Tab(nb, self)
        self.arp = ArpTab(nb, self)
        self.patch = PatchTab(nb, self)
        self.capture = CaptureTab(nb, self)
        self.analysis = AnalysisTab(nb, self)
        for tab, title in ((self.teacher, "9003 教师"), (self.student, "9003 学生"),
                           (self.mmpc, "9030 命令/Agent"), (self.liss, "8045 LissHelper"),
                           (self.arp, "ARP 二层"), (self.patch, "补丁"),
                           (self.capture, "抓包"), (self.analysis, "分析/REA")):
            nb.add(tab, text=title)

    def _build_status(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", side="bottom")
        self.status = tk.StringVar(value="就绪 · 主题 %s · Python %s" % (
            self.theme_name, sys.version.split()[0]))
        ttk.Label(bar, textvariable=self.status, foreground="#666666").pack(side="left", padx=6)
        ttk.Label(bar, text="仅限自有/授权资产", foreground="#b26a00").pack(side="right", padx=6)

    # ---- 公共 ----------------------------------------------------------
    def confirm(self, text):
        return messagebox.askyesno("确认", text, parent=self)

    @staticmethod
    def local_ip():
        from ..core.protocol import local_ip
        return local_ip()

    def _about(self):
        messagebox.showinfo("关于", "OsEasy-ToolKit %s\n\n"
                            "9003 / 9030 / 8045 协议研究、补丁、抓包与分析工具集合。\n"
                            "仅用于自有或已获授权的资产。" % __version__, parent=self)

    def on_close(self):
        if not messagebox.askyesno("退出", "确定退出？运行中的服务会被停止。", parent=self):
            return
        for tab in (self.teacher, self.student):
            try:
                if hasattr(tab, "stop"):
                    tab.stop()
                if hasattr(tab, "disconnect"):
                    tab.disconnect()
            except Exception:
                pass
        try:
            if self.mmpc.agent:
                self.mmpc.agent.close()
        except Exception:
            pass
        self.destroy()


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        return selftest()
    app = ToolKitApp()
    if "--dir" in argv:
        idx = argv.index("--dir")
        if idx + 1 < len(argv):
            app.patch.v_dir.set(argv[idx + 1])
            app.patch.refresh()
    if "--tab" in argv:
        idx = argv.index("--tab")
        try:
            app.nb.select(int(argv[idx + 1]))
        except Exception:
            pass
    if "--shot" in argv:
        idx = argv.index("--shot")
        out = argv[idx + 1] if idx + 1 < len(argv) else "toolkit.png"
        def shot():
            try:
                from PIL import ImageGrab
                ImageGrab.grab().save(out)
                print("saved", out)
            except Exception as exc:
                print("screenshot failed:", exc)
            app.after(200, app.destroy)
        app.after(1200, shot)
    app.mainloop()
    return 0


def selftest():
    """无显示环境下的结构自检：导入全部页签并校验目录数据。"""
    from ..catalog import lisshelper8045, mmpc9030
    from ..patch import tables
    assert len(mmpc9030.COMMANDS) == 19
    assert len(lisshelper8045.COMMANDS) == 6
    assert len(tables.MEM_PATCHES) == 9
    assert len(tables.EXTRA_TARGETS) == 10
    from . import tabs_9003, tabs_net, tabs_patch, tabs_tools  # noqa: F401
    print("selftest OK: tabs importable, catalogs complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
