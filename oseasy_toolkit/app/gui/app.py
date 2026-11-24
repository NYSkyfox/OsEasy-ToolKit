# -*- coding: utf-8 -*-
"""主窗口：Notebook 组织全部功能页签。"""
from __future__ import annotations

import sys
import tkinter as tk
from tkinter import messagebox, ttk

from oseasy_toolkit.version import __version__
from oseasy_toolkit.app.gui import theme
from oseasy_toolkit.app.gui.tabs_9003 import StudentTab, TeacherTab
from oseasy_toolkit.app.gui.tabs_net import ArpTab, Liss8045Tab, Mmpc9030Tab
from oseasy_toolkit.app.gui.tabs_patch import PatchTab
from oseasy_toolkit.app.gui.tabs.advanced import AdvancedTab
from oseasy_toolkit.app.gui.tabs.other import OtherTab
from oseasy_toolkit.app.gui.tabs.unlock import UnlockTab
from oseasy_toolkit.app.gui.tabs_tools import CaptureTab
from oseasy_toolkit.app.gui.widgets import Background, install_context_menus, install_entry_drag_scroll

TITLE = "OsEasy-ToolKit %s — 授权测试专用" % __version__

# 退出契约（R36）：页签属性名 → 每个页签都必须实现 shutdown()，停掉自己持有的
# 服务/线程/定时器。新增页签时同步加进这个元组即可，不要再写 hasattr 探测。
TAB_ATTRS = ("teacher", "student", "mmpc", "liss", "arp", "patch", "capture",
             "advanced", "unlock", "other")


class ToolKitApp(tk.Tk):
    def __init__(self):
        tk.Tk.__init__(self)
        self.title(TITLE)
        self.geometry("1360x860")
        self.minsize(1180, 720)
        self.theme_name, self.style = theme.setup(self)
        # 回调自身的异常交给 _on_internal_error（状态栏 + 日志 + stderr），不再静默
        self.bg = Background(self, on_internal_error=self._on_internal_error)
        self._build_menu()
        self._build_tabs()
        self._build_status()
        # 单行输入框拖选到边界后的自动滚动（ttk 默认 300ms/100ms 才滚 2 字符，很顿）
        self.entry_scroll = install_entry_drag_scroll(self)
        # 右键菜单：单行输入框 + 多行文本区（撤消/剪切/复制/粘贴/删除/全选/清空）
        self.ctx_menu = install_context_menus(self)
        # 退出走 on_close（停服务/停泵再销毁）。此前没注册协议，点 X 是 Tk 默认
        # 的硬销毁：残留的非守护线程会让进程变成「窗口没了但进程还在」。
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        # 模态 grab 看门狗：最小化时若还有子窗握着 grab，主窗口会彻底不响应
        # （还原不了、任务栏关不掉）。这里兜底释放，还原后再交还。
        self._grab_watch_id = None
        self._grab_held_by_watch = False
        self._watch_grab()

    # ---- 模态 grab 看门狗 ----------------------------------------------
    def _watch_grab(self):
        """主窗口最小化时释放子窗的 grab，还原后交还。

        正常的对话框（扫描、输入框）自己会在 Unmap/Map 上放/收 grab；这里是
        最后一道保险：任何遗留的 grab 都不能把主窗口锁死。
        """
        self._grab_watch_id = None
        try:
            current = str(self.tk.call("grab", "current") or "")
        except Exception:
            current = ""
        try:
            iconic = self.state() == "iconic" or not self.winfo_ismapped()
        except Exception:
            iconic = False
        try:
            if iconic and current:
                self.tk.call("grab", "release", current)
                self._grab_held_by_watch = True
            elif not iconic and self._grab_held_by_watch:
                self._grab_held_by_watch = False
                if current:
                    self.tk.call("grab", "set", current)
        except Exception:
            self._grab_held_by_watch = False
        try:
            self._grab_watch_id = self.after(1500, self._watch_grab)
        except tk.TclError:
            pass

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
        self.advanced = AdvancedTab(nb, self)
        self.unlock = UnlockTab(nb, self)
        self.other = OtherTab(nb, self)
        for tab, title in ((self.teacher, "9003 教师"), (self.student, "9003 学生"),
                           (self.mmpc, "9030 命令/Agent"), (self.liss, "8045 LissHelper"),
                           (self.arp, "ARP 二层"), (self.patch, "补丁"),
                           (self.capture, "抓包"), (self.advanced, "高级"),
                           (self.unlock, "解锁"), (self.other, "其他")):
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
        from oseasy_toolkit.core.protocol import local_ip
        return local_ip()

    def _on_internal_error(self, exc):
        """后台回调自身抛出的异常（R30）：状态栏 + 教师端日志 + stderr，绝不静默。"""
        text = "%s: %s" % (type(exc).__name__, exc)
        try:
            self.status.set("内部错误（详见控制台）：%s" % text)
        except Exception:
            pass
        try:
            panel = getattr(getattr(self, "teacher", None), "log", None)
            if panel is not None:
                panel.log("内部错误: %s" % text, "err")
        except Exception:
            pass
        sys.stderr.write("内部错误: %s\n" % text)

    def _about(self):
        messagebox.showinfo("关于", "OsEasy-ToolKit %s\n\n"
                            "9003 / 9030 / 8045 协议研究、补丁、抓包与分析工具集合。\n"
                            "仅用于自有或已获授权的资产。" % __version__, parent=self)

    def on_close(self):
        if not messagebox.askyesno("退出", "确定退出？运行中的服务会被停止。", parent=self):
            return
        for attr in TAB_ATTRS:
            tab = getattr(self, attr, None)
            if tab is None:
                sys.stderr.write("退出时找不到页签 %s（构建失败？）\n" % attr)
                continue
            try:
                tab.shutdown()
            except Exception as exc:
                # R36：不再 except pass —— 关不掉也要留下痕迹
                sys.stderr.write("关闭页签 %s 失败: %s: %s\n"
                                 % (attr, type(exc).__name__, exc))
        try:
            self.bg.stop()
        except Exception as exc:
            sys.stderr.write("停止后台任务泵失败: %s\n" % exc)
        if self._grab_watch_id is not None:
            try:
                self.after_cancel(self._grab_watch_id)
            except Exception:
                pass
            self._grab_watch_id = None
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
            # R32：体检已改后台线程；启动参数要求"选中页签时数据已就绪"，
            # 而这里没有人盯着界面，因此走同步路径，避免 --tab 抢在结果前面。
            app.patch.refresh(sync=True)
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


def _check_catalog(name, module):
    """目录结构自检（R67）：不再断言写死条数，只要求结构上的硬约束成立。"""
    commands = list(module.COMMANDS)
    types = [c["type"] for c in commands]
    assert types, "%s 目录为空" % name
    assert len(types) == len(set(types)), "%s 的 type 有重复: %s" % (name, types)
    for cmd in commands:
        for key in ("type", "desc", "risk", "fields"):
            assert key in cmd, "%s 的 %r 缺字段 %s" % (name, cmd.get("type"), key)
        assert module.get(cmd["type"]) is cmd, "%s.get(%r) 取不回该命令" % (name, cmd["type"])
        fields = cmd["fields"]
        assert isinstance(fields, (list, tuple)), \
            "%s 的 %r fields 不是列表" % (name, cmd["type"])
        for field in fields:
            if isinstance(field, dict):
                assert field.get("name"), \
                    "%s 的 %r 有字段缺 name" % (name, cmd["type"])
                kind = field.get("type") or field.get("kind") or "str"
                assert kind in ("str", "int", "bool", "choice"), \
                    "%s 的 %r 字段 %s 类型未知: %r" % (name, cmd["type"],
                                                      field["name"], kind)
                if kind == "choice":
                    assert field.get("choices"), \
                        "%s 的 %r 字段 %s 是 choice 但没有 choices" % (
                            name, cmd["type"], field["name"])
            else:
                assert len(field) == 4, \
                    "%s 的 %r 旧式字段必须是四元组: %r" % (name, cmd["type"], field)
                assert field[0], "%s 的 %r 有四元组缺字段名" % (name, cmd["type"])


def _check_tables(tables):
    """补丁数据表结构自检（R67）：key/num 唯一 + 必要字段存在。"""
    sol_keys = [s["key"] for s in tables.SOLUTIONS]
    assert len(sol_keys) == len(set(sol_keys)), "SOLUTIONS 的 key 有重复"
    for sol in tables.SOLUTIONS:
        for key in ("key", "name", "target"):
            assert key in sol, "SOLUTIONS 项 %r 缺字段 %s" % (sol.get("key"), key)

    extra_keys = [t["key"] for t in tables.EXTRA_TARGETS]
    assert len(extra_keys) == len(set(extra_keys)), "EXTRA_TARGETS 的 key 有重复"
    for tgt in tables.EXTRA_TARGETS:
        for key in ("key", "name", "files"):
            assert key in tgt, "EXTRA_TARGETS 项 %r 缺字段 %s" % (tgt.get("key"), key)

    nums = [m["num"] for m in tables.MEM_PATCHES]
    assert len(nums) == len(set(nums)), "MEM_PATCHES 的 num 有重复: %s" % nums
    for spec in tables.MEM_PATCHES:
        for key in ("key", "num", "title", "module"):
            assert key in spec, "MEM_PATCHES 项 %r 缺字段 %s" % (spec.get("num"), key)


def selftest():
    """结构自检：委托 app/selftest.py（CLI 与 GUI 共用同一份实现，S4）。

    保留这个函数是为了兼容老的调用点（python3 -m oseasy_toolkit.gui.app --selftest 等）。
    """
    from ..selftest import run_selftest
    return run_selftest()


if __name__ == "__main__":
    sys.exit(main())
