# -*- coding: utf-8 -*-
"""把「从资源管理器拖文件到本工具窗口」接上（Windows WM_DROPFILES）。

为什么需要自己挂窗口过程：Tk 不处理 WM_DROPFILES，必须
  1) DragAcceptFiles(hwnd, True) 让窗口接受拖放；
  2) 用 SetWindowLongPtrW 换掉窗口过程，在收到 WM_DROPFILES 时取出路径；
  3) 其它消息原样交给 CallWindowProcW，否则整个窗口会失灵。

风险与约束（都写在实现里）：
  * 回调必须由模块级字典持有，否则 Python 回收后窗口过程指向野指针 → 崩溃；
  * 只在 Windows 上启用，其它平台 enable() 直接返回 None；
  * 任何一步失败都返回 None，调用方据此提示「本平台不支持拖入」，绝不影响主流程。
"""
from __future__ import annotations

import ctypes
import sys

WM_DROPFILES = 0x0233
GWLP_WNDPROC = -4

#: hwnd -> {"proc": 新窗口过程, "old": 原窗口过程, "callback": 业务回调, "widget": 控件}
#: 必须长期持有：SetWindowLongPtrW 只保存函数指针，Python 侧一旦回收就是野指针。
_HOOKS = {}
_user32 = None
_shell32 = None


def _load():
    global _user32, _shell32
    if _user32 is not None:
        return True
    if sys.platform != "win32":
        return False
    try:
        from ctypes import wintypes
        _user32 = ctypes.WinDLL("user32", use_last_error=True)
        _shell32 = ctypes.WinDLL("shell32", use_last_error=True)
        _WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND,
                                      wintypes.UINT, wintypes.WPARAM,
                                      wintypes.LPARAM)
        _user32.SetWindowLongPtrW.restype = ctypes.c_void_p
        _user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int,
                                              ctypes.c_void_p]
        _user32.CallWindowProcW.restype = ctypes.c_ssize_t
        _user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND,
                                            wintypes.UINT, wintypes.WPARAM,
                                            wintypes.LPARAM]
        _shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        _shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT,
                                            ctypes.c_wchar_p, wintypes.UINT]
        _shell32.DragQueryFileW.restype = wintypes.UINT
        _shell32.DragFinish.argtypes = [ctypes.c_void_p]
        _HOOKS["_WNDPROC"] = _WNDPROC
        return True
    except Exception:            # noqa: BLE001 - 老系统或受限环境
        _user32 = None
        _shell32 = None
        return False


def available():
    """当前环境能否接收文件拖入。"""
    return _load()


def dropped_paths(hdrop):
    """从 HDROP 句柄取出所有路径（纯函数式，便于在没有真实拖放时测）。"""
    if not _load() or not hdrop:
        return []
    try:
        count = _shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
    except Exception:            # noqa: BLE001
        return []
    out = []
    for index in range(int(count)):
        try:
            need = int(_shell32.DragQueryFileW(hdrop, index, None, 0))
            if need <= 0:
                continue
            buf = ctypes.create_unicode_buffer(need + 1)
            _shell32.DragQueryFileW(hdrop, index, buf, need + 1)
            if buf.value:
                out.append(buf.value)
        except Exception:        # noqa: BLE001 - 单条坏掉不影响其它
            continue
    return out


def enable(widget, on_drop):
    """让 widget 所在的顶层窗口接受文件拖入；成功返回 True。

    on_drop(paths) 会在 Tk 主线程被调用（这里用 widget.after 排队，
    因为窗口过程是在消息循环里被调的，直接操作控件不安全）。
    """
    if not _load():
        return False
    try:
        hwnd = int(widget.winfo_toplevel().winfo_id())
    except Exception:            # noqa: BLE001
        return False
    if not hwnd or hwnd in _HOOKS:
        return hwnd in _HOOKS
    proc_type = _HOOKS["_WNDPROC"]

    def handler(h, msg, wparam, lparam):
        if msg == WM_DROPFILES:
            paths = dropped_paths(wparam)
            try:
                _shell32.DragFinish(wparam)
            except Exception:    # noqa: BLE001
                pass
            if paths:
                # 排队到 Tk 主线程：窗口过程里不能碰 Tk
                try:
                    widget.after(0, lambda: on_drop(paths))
                except Exception:    # noqa: BLE001 - 窗口正在销毁
                    pass
            return 0             # 已处理，不要再交给默认过程
        old = _HOOKS.get(h, {}).get("old")
        if old:
            return _user32.CallWindowProcW(old, h, msg, wparam, lparam)
        return 0

    proc = proc_type(handler)
    try:
        old = _user32.SetWindowLongPtrW(hwnd, GWLP_WNDPROC,
                                        ctypes.cast(proc, ctypes.c_void_p))
        _shell32.DragAcceptFiles(hwnd, True)
    except Exception:            # noqa: BLE001
        return False
    if not old:
        return False
    _HOOKS[hwnd] = {"proc": proc, "old": old, "callback": on_drop,
                    "widget": widget}
    return True


def disable(widget):
    """撤销挂钩（窗口销毁前调用；失败不抛）。"""
    if not _load():
        return False
    try:
        hwnd = int(widget.winfo_toplevel().winfo_id())
    except Exception:            # noqa: BLE001
        return False
    info = _HOOKS.pop(hwnd, None)
    if not info:
        return False
    try:
        _shell32.DragAcceptFiles(hwnd, False)
        _user32.SetWindowLongPtrW(hwnd, GWLP_WNDPROC, info["old"])
    except Exception:            # noqa: BLE001
        pass
    return True


def hooked():
    """当前已挂钩的窗口数（诊断用）。"""
    return len([k for k in _HOOKS if isinstance(k, int)])


__all__ = ["available", "enable", "disable", "dropped_paths", "hooked",
           "WM_DROPFILES"]

