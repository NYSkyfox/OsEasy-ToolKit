# -*- coding: utf-8 -*-
"""主窗口类：只负责把各装配步骤串起来，具体实现在 shell 各文件与 pages 中。"""
from __future__ import annotations

import time
import os
import sys
import tkinter as tk

from oseasy_toolkit.app.gui import style
from oseasy_toolkit.app.gui.common.widgets import (Background,
                                                   install_context_menus,
                                                   install_entry_drag_scroll)
from oseasy_toolkit.app.gui.constants import (MIN_SIZE, TAB_ATTRS, TAB_SPECS,
                                               TITLE, WINDOW_SIZE)
from oseasy_toolkit.app.gui.shell import (actions, drag_guard, hints, menu,
                                       notebook, shutdown, statusbar)
from oseasy_toolkit.app.gui.shell.watchdog import GrabWatchdog
from oseasy_toolkit.app.startup import get as _startup_log


def _is_screenshot_mode():
    """截图脚本（或 OSEASY_SCREENSHOT=1）启动时把主窗口铺满可用工作区。"""
    if os.environ.get("OSEASY_SCREENSHOT") == "1":
        return True
    try:
        return os.path.basename(sys.argv[0] or "").startswith("shot_")
    except Exception:          # noqa: BLE001
        return False


def _fit_screen_geometry(root):
    """返回 (宽, 高)：优先用 wm_maxsize，拿不到就退回屏幕尺寸。"""
    try:
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        maxw, maxh = root.wm_maxsize()
        w = maxw if 0 < maxw <= sw else sw
        h = maxh if 0 < maxh <= sh else sh
        return int(w), int(h)
    except Exception:          # noqa: BLE001
        return 0, 0


class ToolKitApp(tk.Tk):
    """主窗口。构造后即完成菜单/页签/状态栏/看门狗装配。"""

    def __init__(self):
        log = _startup_log()
        log.begin("建主窗口")
        tk.Tk.__init__(self)
        self.title(TITLE)
        self.geometry(WINDOW_SIZE)
        self.minsize(*MIN_SIZE)
        log.mark("Tk 根窗口", indent=1)
        # DPI 感知若已声明，把 Tk 的 scaling 调到真实 DPI：
        # 不动的话 125%/150% 机器上字号会偏小（系统已经不再放大窗口了）
        from oseasy_toolkit.platform.win import dpi as _dpi
        self.dpi_scaling = _dpi.apply_scaling(self)
        from oseasy_toolkit.features.preferences import settings as _prefs
        _mode = style.normalize_mode(_prefs.get("theme_mode", style.MODE_CUSTOM))
        self.theme_name, self.style = style.setup(self, _mode)
        self.theme_mode = style.current_mode(self)
        # 拖动守卫：拖动标题栏时暂停动画与后台定时器（先于页面/动画器创建）
        self.drag_guard = drag_guard.WindowDragGuard(self)
        log.mark("主题与字体（%s）" % self.theme_name, indent=1)
        # 回调自身的异常交给 report_internal_error（状态栏 + 日志 + stderr），不再静默
        self.bg = Background(self, on_internal_error=self._on_internal_error)
        log.mark("后台任务泵", indent=1)
        menu.build_menu(self)
        log.mark("菜单", indent=1)
        # 顺序要紧：状态栏必须在 Notebook 之前 pack。Notebook 是 expand=True，先装它就会
        # 把可用空间吃光，之后 side="bottom" 的底栏只能拿到 1x1（1.22.x 之前的状态栏就是
        # 这样一直没显示出来）。这里先给底栏一块固定的横向空间，剩下的才给 Notebook。
        statusbar.build_status(self)
        log.mark("状态栏", indent=1)
        notebook.build_tabs(self)
        log.mark("页签就绪（其余点开才建）", indent=1)
        # 悬停说明：装一次覆盖所有控件（含之后弹出的对话框），文字见 config/tooltips.py
        self.hint_bar = hints.install(self)
        # 单行输入框拖选到边界后的自动滚动（ttk 默认 300ms/100ms 才滚 2 字符，很顿）
        self.entry_scroll = install_entry_drag_scroll(self)
        # 右键菜单：单行输入框 + 多行文本区（撤消/剪切/复制/粘贴/删除/全选/清空）
        self.ctx_menu = install_context_menus(self)
        log.mark("悬停说明 / 拖选滚动 / 右键菜单", indent=1)
        # 退出走 on_close（停服务/停泵再销毁）。此前没注册协议，点 X 是 Tk 默认
        # 的硬销毁：残留的非守护线程会让进程变成「窗口没了但进程还在」。
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        # 模态 grab 看门狗：最小化时若还有子窗握着 grab，主窗口会彻底不响应
        self.grab_watch = GrabWatchdog(self)
        self.grab_watch.start()
        log.mark("退出钩子 / 模态看门狗", indent=1)
        log.end()
        if _is_screenshot_mode():
            self._maximize_for_screenshot()

    # ---- 执行方（本机 / 远端） ------------------------------------------
    @property
    def executor(self):
        """全局执行方：顶部栏切换它，页面通过它把动作发到本机或远端。"""
        ex = self.__dict__.get("_executor")
        if ex is None:
            from oseasy_toolkit.features.remote.executor import Executor
            ex = Executor(self)
            self.__dict__["_executor"] = ex
        return ex

    def _maximize_for_screenshot(self):
        """截图前把工具箱窗口铺满屏幕工作区。

        Windows 用 state("zoomed") 尊重任务栏；X11/Xvfb 没有窗口管理器，
        state("zoomed") 无效，因此按 wm_maxsize 设置几何尺寸（只截主窗口时
        不会把屏幕黑边带进去）。
        """
        try:
            if os.name == "nt":
                try:
                    self.state("zoomed")
                    self.update_idletasks()
                    return
                except Exception:          # noqa: BLE001
                    pass
            width, height = _fit_screen_geometry(self)
            if width > 0 and height > 0:
                self.geometry("%dx%d+0+0" % (width, height))
                self.update_idletasks()
        except Exception:          # noqa: BLE001 - 截图最大化失败不影响功能
            pass

    def run_remote(self, argv, on_log=None, on_done=None, label=""):
        """页面用的一行分流：执行方是远端时把 argv 发过去并回日志，返回 True。

        返回 False 表示「现在是本机模式，调用方继续走原有逻辑」——本机行为一点不变，
        这是接远端时最重要的约束：不能为了远端功能改坏本机路径。

        注意：Executor.run_async 在后台线程里回调 on_log / on_done。页面传进来的
        是 Tk 控件方法（如 log.log），必须经 bg.post 回主线程，否则回调抛错会被
        静默吞掉，表现为「工具箱投完了，后面什么都没发生」。
        """
        ex = self.executor
        if not ex.remote:
            return False
        logger = on_log or (lambda text, tag="info": None)

        def post_log(text, tag="info"):
            self.bg.post(lambda t=text, g=tag: logger(t, g))

        def post_done(res):
            if on_done is not None:
                self.bg.post(lambda r=res: on_done(r))
                return
            # 页面没有专门的结果处理时，把远端返回码与输出写进页面日志
            rc = res.get("rc")
            head = "远端完成：rc=%s，%s ms" % (rc, res.get("elapsed_ms"))
            post_log(head, "done" if rc == 0 else "err")
            out = (res.get("stdout") or "").strip()
            err = (res.get("stderr") or "").strip()
            if out:
                post_log(out, "info")
            if err:
                post_log("[stderr] " + err, "err")

        if label:
            logger("远端执行：%s" % label, "info")
        ex.run_async(argv, on_log=post_log, on_done=post_done)
        return True

    def remote_ask(self, title, argv_text, on_log=None):
        """参数无法自动映射时的兜底：远端模式下弹出可编辑命令窗，返回 True。

        本机模式返回 False（调用方继续走原来的本机逻辑）。这样「所有功能都能到远端」
        与「本机行为一点不变」同时成立。
        """
        if not self.executor.remote:
            return False
        from oseasy_toolkit.app.gui.shell.remoteask import RemoteAskDialog
        RemoteAskDialog(self, self, title, argv_text, on_log=on_log)
        return True

    # ---- 按需建页签 ----------------------------------------------------
    def materialize(self, attr):
        """把某个占位页换成真页（已建则原样返回）。位置、标题、索引都不变。"""
        pending = self.__dict__.get("_tab_pending") or {}
        item = pending.pop(attr, None)
        if item is None:
            return self.__dict__.get(attr)
        cls_name, title, holder = item
        index = self.nb.index(holder)
        was_selected = self.nb.select() == str(holder)
        started = time.perf_counter()
        try:
            host = self.nb.content() if hasattr(self.nb, "content") else self.nb
            page = notebook.tab_class(cls_name)(host, self)
        except Exception:
            # 建页失败：占位页留在原地，下次还能重试。以前 pop 掉的条目
            # 直接丢了，这个页签会永久空白并让 app.<attr> 抛 AttributeError。
            pending[attr] = item
            raise
        self.nb.insert(index, page, text=title)
        # 先切到真页再移除占位页：反过来的话 Forget 会让 Notebook 自动选中相邻
        # 页签，短暂多出一帧不该显示的内容（1.46.9）。
        if was_selected:
            self.nb.select(page)
        self.nb.forget(holder)
        holder.destroy()
        # 按需建页：点开一页的代价也写进控制台，看得见才谈得上优化
        _startup_log().took("建页 %s" % title,
                            time.perf_counter() - started, indent=1)
        setattr(self, attr, page)
        self.__dict__.setdefault("_tab_built", []).append(page)
        return page

    def prefetch_tab_at(self, x, y):
        """鼠标按下页签时先把目标页建好（仍不改变选中页），避免选中后白屏。"""
        pending = self.__dict__.get("_tab_pending") or {}
        try:
            index = self.nb.index("@%d,%d" % (int(x), int(y)))
        except (tk.TclError, ValueError):
            return None
        if index < 0 or index >= len(TAB_SPECS):
            return None
        attr = TAB_SPECS[index][0]
        if attr in pending:
            return self.materialize(attr)
        return self.built_page(attr)

    def materialize_page(self, page):
        """自绘页签点击回调：目标是占位页时先建出真页，返回真实页面控件。"""
        pending = self.__dict__.get("_tab_pending") or {}
        for attr, (_cls, _title, holder) in list(pending.items()):
            if holder is page:
                return self.materialize(attr)
        return page

    def click_tab_at(self, x, y):
        """真实点击页签：先按需建页，再选中目标页。

        建页会 insert/forget 替换占位页签，ttk 自带的点击选页逻辑会因为页签
        被替换而丢失，表现为首次点击未建页面要点两遍；这里在点击路径补一次选中。
        """
        page = self.prefetch_tab_at(x, y)
        if page is not None:
            try:
                self.nb.select(page)
            except tk.TclError:
                pass
        return page

    def materialize_visible(self):
        """用户点到哪个占位页，就把那一页建出来。"""
        try:
            current = self.nb.select()
        except Exception:            # noqa: BLE001 - 窗口正在销毁
            return None
        for attr, (_cls, _title, holder) in list(
                (self.__dict__.get("_tab_pending") or {}).items()):
            if str(holder) == str(current):
                return self.materialize(attr)
        return None

    def built_page(self, attr):
        """已建好的页签对象；没建返回 None —— 只读场景（收日志/定位当前页）用它。"""
        if attr in (self.__dict__.get("_tab_pending") or {}):
            return None
        return self.__dict__.get(attr)

    def built_tabs(self):
        """已经建出来的页签（退出时只停这些：没建过的没起过任何服务）。"""
        return list(self.__dict__.get("_tab_built") or [])

    @property
    def oseasy_config(self):
        """兼容别名：OsEasy 配置页已迁入环境页，返回其自绘子页对象。"""
        env = self.materialize("environment")
        return getattr(env, "osconfig", None)

    def __getattr__(self, name):
        # 只有「还没建」的页签名才会走到这里：访问即构建，调用方不需要知道是懒的
        if name in (self.__dict__.get("_tab_pending") or {}):
            return self.materialize(name)
        raise AttributeError("ToolKitApp 没有属性 %r" % (name,))

    # ---- 公共动作（转发到 shell.actions） ------------------------------
    def set_theme(self, mode):
        """在 OE / VISTA / CLAM 主题之间切换；实时生效并记住选择。"""
        target = style.normalize_mode(mode, self.style)
        if target == getattr(self, "theme_mode", None):
            return True
        self.theme_name = style.apply(self, target, style=self.style)
        self.theme_mode = style.current_mode(self)
        try:
            from oseasy_toolkit.features.preferences import settings as _prefs
            _prefs.put("theme_mode", self.theme_mode)
        except Exception:            # noqa: BLE001 - 偏好写失败不影响本次切换
            pass
        try:
            statusbar.sync_theme(self)
            statusbar.set_status(
                self, "界面主题已切换为：%s" % style.mode_label(self.theme_mode))
        except Exception:            # noqa: BLE001
            pass
        bar = getattr(self, "globalbar", None)
        if bar is not None and hasattr(bar, "sync_theme"):
            bar.sync_theme()
        return True

    def confirm(self, text):
        return actions.confirm(self, text)

    def ask_kill(self, names, title="进程正在运行"):
        """目标进程在跑时的三态提示：True=先结束 False=不结束继续 None=取消。"""
        return actions.ask_kill(self, names, title)

    @staticmethod
    def local_ip():
        return actions.local_ip()

    def _on_internal_error(self, exc):
        actions.report_internal_error(self, exc)

    def on_close(self):
        shutdown.on_close(self)


__all__ = ["ToolKitApp", "TAB_ATTRS"]
