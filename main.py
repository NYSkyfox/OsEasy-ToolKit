#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""OsEasy-ToolKit 统一入口。

用法::

    python3 main.py                       # 无参数 -> 启动 xenthon Fluent GUI
    python3 main.py gui                   # 同上；OSEASY_GUI_BACKEND=tk 可回到旧 Tk GUI
    python3 main.py mmpc --preset probe --host 10.0.0.5
    python3 main.py patch --dir D:\Os-Easy --list
    python3 main.py --version
    python3 main.py --selftest
    python3 main.py --elevate-system [--as system|ti] [--dry-run|--probe]

其余子命令与 python3 -m oseasy_toolkit <子命令> 完全一致（同一份 argparse）。
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _gui(argv):
    """启动 GUI：把控制台变成启动日志（黑窗不再空着）。

    只在**有控制台**时输出（双击 .py 就是这种情形）；输出被重定向到管道/文件时保持
    安静，免得污染 CI 与截图脚本。要强制开关：OSEASY_STARTUP_LOG=1 / OSEASY_NO_STARTUP_LOG=1。
    """
    import platform

    from oseasy_toolkit.app import startup as _startup

    log = _startup.get()
    _prepare_console()
    try:
        from oseasy_toolkit.version import __version__
    except Exception:                    # noqa: BLE001 - 版本号拿不到不该拦启动
        __version__ = "?"
    log.banner("OsEasy-ToolKit %s 启动" % __version__,
               ["Python %s %sbit" % (platform.python_version(),
                                     8 * __import__("struct").calcsize("P")),
                "%s / %s" % (platform.system() or "?", platform.release() or "?"),
                "解释器 %s" % sys.executable])
    log.note("这个控制台可以一直留着：启动、切页签、连目标都会继续打印耗时")
    log.note("关掉它就等于结束程序", indent=1)

    log.begin("载入界面层（tkinter / 主题 / 页签类）")
    token = _startup.track_imports()
    try:
        from oseasy_toolkit.app.gui.app import main as gui_main
    finally:
        _startup.untrack_imports(token)
    log.end()
    for name, ms in _startup.slow_imports(token, limit=3, min_ms=2.0,
                                          prefix="oseasy_toolkit."):
        log.note("慢模块 %s %.1f ms" % (name, ms))

    try:
        return gui_main(argv)
    except SystemExit:
        raise
    except BaseException:                # noqa: BLE001 - 启动期崩了要留下痕迹
        import traceback
        traceback.print_exc()
        if sys.stderr is not None and getattr(sys.stderr, "isatty", lambda: False)():
            try:
                input("启动失败：按回车关闭这个窗口…")
            except Exception:            # noqa: BLE001
                pass
    return 1


def _wants_xent():
    """默认走 xenthon Fluent；显式设置 OSEASY_GUI_BACKEND=tk 时保留旧 Tk 界面。"""
    backend = os.environ.get("OSEASY_GUI_BACKEND", "").strip().lower()
    if backend in ("tk", "tkinter", "legacy", "classic", "old"):
        return False
    return True


def _prepare_console():
    """Windows 控制台的准备：改标题、关掉「快速编辑」。

    为什么要关快速编辑：控制台一旦进入选择模式，写入会被卡住 —— 用户点一下窗口选中
    两行文字，日志就停在那里，看着像程序卡死。改标题只是让窗口标题不再是 python.exe。
    """
    if os.name != "nt":
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        kernel32.SetConsoleTitleW("OsEasy-ToolKit 启动日志")
        handle = kernel32.GetStdHandle(-11)          # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            keep = mode.value | 0x0080               # ENABLE_EXTENDED_FLAGS
            kernel32.SetConsoleMode(handle, keep & ~0x0040)   # 去掉 QUICK_EDIT
    except Exception:                    # noqa: BLE001 - 控制台改不动不影响启动
        pass


def _option(argv, name, default=None):
    """取 --opt value 形式参数的值：引导参数只有几个，不值得为它引 argparse。"""
    if name in argv:
        index = argv.index(name)
        if index + 1 < len(argv):
            return argv[index + 1]
    return default


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)

    if "--fodhelper-finish" in argv:
        # FodHelper 以管理员令牌拉起本工具：先恢复临时注册表，再继续启动 GUI
        _idx = argv.index("--fodhelper-finish")
        if _idx + 1 >= len(argv):
            return 2
        from oseasy_toolkit.platform.win import fodhelper
        try:
            fodhelper.finish(argv[_idx + 1])
        except Exception as _exc:              # noqa: BLE001 - 清理失败仍让父进程兜底
            print("FodHelper 回收失败：%s" % _exc, file=sys.stderr)
        os.environ[fodhelper.SKIP_PROMPT_ENV] = "1"
        argv = argv[:_idx] + argv[_idx + 2:]

    if argv and argv[0] in ("-V", "--version", "version"):
        from oseasy_toolkit.version import __version__
        print("%s %s" % ("OsEasy-ToolKit", __version__))
        return 0

    if argv and argv[0] == "--elevate-system":
        # 本工具自己换身份：阶段 1 需要管理员，只建一次性任务并触发
        # --as system|ti 选目标身份（默认 system），--probe 只验 TI 令牌、不拉窗口
        from oseasy_toolkit.platform.win import elevate
        return elevate.run_stage1(target=_option(argv, "--as", elevate.TARGET_SYSTEM),
                                  dry_run="--dry-run" in argv[1:],
                                  probe="--probe" in argv[1:])

    if argv and argv[0] == "--elevate-stage2":
        # 内部入口：由阶段 1 建的计划任务以 SYSTEM 调起，不面向用户
        from oseasy_toolkit.platform.win import elevate
        return elevate.run_stage2(target=_option(argv, "--as", elevate.TARGET_SYSTEM),
                                  probe="--probe" in argv[1:])

    if argv and argv[0] == "--selftest":
        try:
            from oseasy_toolkit.app.selftest import run_selftest
        except ImportError:                 # 尚未完成 S4 拆分时的过渡
            from oseasy_toolkit.app.gui.app import selftest as run_selftest
        return run_selftest()

    # 无参数 = GUI；"gui" 子命令也走这里，避免 GUI 与 CLI 各维护一个入口
    if argv and argv[0] in ("xgui", "xent-gui"):
        from oseasy_toolkit.app.gui_xent.app import main as xgui_main
        return xgui_main(argv[1:])

    if not argv or argv[0] == "gui":
        if _wants_xent():
            from oseasy_toolkit.app.gui_xent import xent as _xent_mod
            if _xent_mod.xt is not None or os.name == "nt":
                from oseasy_toolkit.app.gui_xent.app import main as xgui_main
                return xgui_main(argv[1:] if argv else [])
            if sys.stderr is not None:
                sys.stderr.write(
                    "xenthon 未安装（Fluent GUI 仅支持 Windows）；当前平台回退到旧 Tk GUI。\n")
        return _gui(argv[1:] if argv else [])

    from oseasy_toolkit.app.cli import main as cli_main
    return cli_main(argv)


if __name__ == "__main__":
    sys.exit(main())
