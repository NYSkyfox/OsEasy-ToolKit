# -*- coding: utf-8 -*-
"""GUI 启动参数：--dir / --tab / --shot 与主循环。"""
from __future__ import annotations

import sys

from oseasy_toolkit.config import limits

#: --shot 截图前的等待毫秒数（等界面画完）与退出延迟；值在 config/limits.py
SHOT_DELAY_MS = limits.SHOT_DELAY_MS
SHOT_EXIT_MS = limits.SHOT_EXIT_MS


def _parse(argv):
    """解析启动参数，返回 (dir, tab, shot)。"""
    v_dir = v_tab = v_shot = None
    if "--dir" in argv:
        idx = argv.index("--dir")
        if idx + 1 < len(argv):
            v_dir = argv[idx + 1]
    if "--tab" in argv:
        idx = argv.index("--tab")
        if idx + 1 < len(argv):
            v_tab = argv[idx + 1]
    if "--shot" in argv:
        idx = argv.index("--shot")
        v_shot = argv[idx + 1] if idx + 1 < len(argv) else "toolkit.png"
    return v_dir, v_tab, v_shot


def _apply_dir(app, v_dir):
    """预置补丁目录并同步体检（--tab 依赖结果已就绪）。"""
    if not v_dir:
        return
    app.patch.v_dir.set(v_dir)
    # R32：体检已改后台线程；启动参数要求「选中页签时数据已就绪」，
    # 而这里没有人盯着界面，因此走同步路径，避免 --tab 抢在结果前面。
    app.patch.refresh(sync=True)


def _apply_tab(app, v_tab):
    if not v_tab:
        return
    try:
        app.nb.select(int(v_tab))
        # 选中的页签可能是占位页：立刻建出来，别让 --tab 落到空白页
        app.materialize_visible()
    except Exception:
        pass


def _apply_shot(app, v_shot):
    """延时截图并退出（需要 Pillow；失败只在控制台提示）。"""
    if not v_shot:
        return

    def shot():
        try:
            from PIL import ImageGrab
            ImageGrab.grab().save(v_shot)
            print("saved", v_shot)
        except Exception as exc:
            print("screenshot failed:", exc)
        app.after(SHOT_EXIT_MS, app.destroy)

    app.after(SHOT_DELAY_MS, shot)


def main(argv=None):
    """GUI 入口：装配主窗口、应用启动参数、进入主循环。"""
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--selftest" in argv:
        from oseasy_toolkit.app.selftest import run_selftest
        return run_selftest()

    from oseasy_toolkit.app import startup as _startup
    from oseasy_toolkit.app.gui.shell.window import ToolKitApp
    from oseasy_toolkit.platform.win import dpi

    log = _startup.get()
    log.begin("声明 DPI 感知（高分屏缩放）")
    # 必须在建任何窗口之前声明 DPI 感知，否则高分屏下整窗会被位图拉伸
    dpi_ok, dpi_note = dpi.enable()
    log.end("" if dpi_ok else dpi_note)

    v_dir, v_tab, v_shot = _parse(argv)
    app = ToolKitApp()                  # 内部逐段计时，见 window.ToolKitApp
    if dpi_ok:
        app.dpi_note = dpi_note
    if v_dir:
        log.begin("应用 --dir（补丁目录 + 同步体检）")
        _apply_dir(app, v_dir)
        log.end()
    if v_tab:
        log.begin("应用 --tab")
        _apply_tab(app, v_tab)
        log.end()
    _apply_shot(app, v_shot)
    if not v_shot:
        from oseasy_toolkit.app.gui.shell import adminelev
        app.after(200, lambda: adminelev.maybe_prompt(app))
    log.begin("进入主循环")
    app.after_idle(lambda: log.end("窗口已绘制，可以操作了"))
    app.mainloop()
    log.note("已退出主循环", indent=1)
    return 0


__all__ = ["main"]