# -*- coding: utf-8 -*-
"""把「从资源管理器拖文件到本工具窗口」接上（Windows WM_DROPFILES）。

为什么需要自己挂窗口过程：Tk 不处理 WM_DROPFILES，必须
  1) DragAcceptFiles(hwnd, True) 让窗口接受拖放；
  2) 用 SetWindowLongPtrW 换掉窗口过程，在收到 WM_DROPFILES 时取出路径；
  3) 其它消息原样交给 CallWindowProcW，否则整个窗口会失灵。

**1.28.28 重写的原因（用户实测拖文件进来直接闪退）**：旧实现在窗口过程里直接调
`widget.after(...)`。窗口过程是 Windows 在 Tk 的消息循环**内部**回调进来的，此时
Tcl 解释器可能正处在一次调用的中途；在那种状态下再进 Tcl（even 只是 after）会让
Tcl 自己 abort 掉进程 —— 表现就是「拖一下就没了」，Python 层连 traceback 都来不及打。
现在的规矩是：**窗口过程只做两件事** —— 取路径、塞进队列；真正的业务回调由 Tk 侧
的 after 轮询取走，永远不在 C 回调里碰 Tcl。另外：

  * 回调整体包 try/except BaseException：异常绝不能越过 ctypes 边界；
  * SetWindowLongPtrW 拿不到原过程时**回滚**（旧实现会留下一个没挂全的窗口）；
  * 同一个 hwnd 被多个页面 enable 时，切换回调而不是重复挂钩；
  * 任何一步失败都返回 None/False，调用方据此提示「本平台不支持拖入」。
"""
from __future__ import annotations

import ctypes
import queue
import sys

WM_DROPFILES = 0x0233
GWLP_WNDPROC = -4

#: 队列轮询间隔：拖放是人的操作，100ms 级别足够，也不会在 idle 时空转太多
POLL_MS = 100

#: hwnd -> {"proc", "old", "callback", "widget", "after_id", "queue"}
#: 必须长期持有：SetWindowLongPtrW 只保存函数指针，Python 侧一旦回收就是野指针。
_HOOKS = {}
_user32 = None
_shell32 = None

#: 诊断计数（闪退现场能靠它判断「到底是不是拖放触发的」）
_stats = {"drops": 0, "paths": 0, "errors": 0, "last_error": ""}


class DropQueue(object):
    """路径队列：窗口过程 put，Tk 侧 take。跨平台可测（不碰 Win32）。"""

    def __init__(self):
        self._items = queue.Queue()

    def put(self, paths):
        items = [str(one) for one in (paths or []) if one]
        if not items:
            return 0
        self._items.put(items)
        return len(items)

    def take(self):
        """把当前积压的路径一次性取走（没有就返回空列表）。"""
        out = []
        while True:
            try:
                out.extend(self._items.get_nowait())
            except queue.Empty:
                break
        return out

    def empty(self):
        return self._items.empty()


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


def stats():
    """拖放计数（诊断用）：收到几次、几个路径、几次异常。"""
    return dict(_stats)


def dropped_paths(hdrop):
    """从 HDROP 句柄取出所有路径（纯函数式，便于在没有真实拖放时测）。"""
    if not _load() or not hdrop:
        return []
    try:
        count = _shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
    except Exception:            # noqa: BLE001
        _stats["errors"] += 1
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
            _stats["errors"] += 1
            continue
    return out


def enable(widget, on_drop):
    """让 widget 所在的顶层窗口接受文件拖入；成功返回 True。

    on_drop(paths) 在 Tk 主线程被调用（由 after 轮询从队列取），**不在**窗口过程里。
    同一个顶层窗口再次 enable 只切换回调，不重复挂钩。
    """
    if not _load():
        return False
    try:
        hwnd = int(widget.winfo_toplevel().winfo_id())
    except Exception:            # noqa: BLE001
        return False
    if not hwnd:
        return False
    if hwnd in _HOOKS:
        info = _HOOKS[hwnd]
        info["callback"] = on_drop
        info["widget"] = widget
        return True

    proc_type = _HOOKS["_WNDPROC"]
    drops = DropQueue()

    def handler(h, msg, wparam, lparam):
        """窗口过程：只取路径、进队列。异常一律吞掉（绝不让它越过 C 边界）。"""
        try:
            if msg == WM_DROPFILES:
                try:
                    paths = dropped_paths(wparam)
                finally:
                    try:
                        _shell32.DragFinish(wparam)
                    except Exception:      # noqa: BLE001
                        pass
                if paths:
                    _stats["drops"] += 1
                    _stats["paths"] += drops.put(paths)
                return 0
            old = _HOOKS.get(h, {}).get("old")
            if old:
                return _user32.CallWindowProcW(old, h, msg, wparam, lparam)
            return 0
        except BaseException as exc:        # noqa: BLE001 - 关键：别让异常穿出去
            _stats["errors"] += 1
            _stats["last_error"] = "%s: %s" % (type(exc).__name__, exc)
            return 0

    proc = proc_type(handler)
    ctypes.set_last_error(0)
    try:
        old = _user32.SetWindowLongPtrW(hwnd, GWLP_WNDPROC,
                                        ctypes.cast(proc, ctypes.c_void_p))
    except Exception:            # noqa: BLE001
        return False
    if not old:
        # 原过程拿不到 = 这一步没成功：把窗口恢复成「不接受拖放」，别留半挂状态
        try:
            _shell32.DragAcceptFiles(hwnd, False)
        except Exception:        # noqa: BLE001
            pass
        _stats["errors"] += 1
        _stats["last_error"] = "SetWindowLongPtrW 返回 0（err=%s）" % (
            ctypes.get_last_error(),)
        return False
    _HOOKS[hwnd] = {"proc": proc, "old": old, "callback": on_drop,
                    "widget": widget, "queue": drops, "after_id": None}
    try:
        _shell32.DragAcceptFiles(hwnd, True)
    except Exception:            # noqa: BLE001
        pass
    _start_pump(hwnd, widget)
    return True


def _start_pump(hwnd, widget):
    """Tk 侧轮询：把队列里的路径交给业务回调（这里才是碰 Tcl 的地方）。"""
    info = _HOOKS.get(hwnd)
    if info is None:
        return
    current = info.get("widget") or widget

    def pump():
        info = _HOOKS.get(hwnd)
        if info is None:
            return                       # 已撤销
        try:
            paths = info["queue"].take()
            if paths:
                callback = info.get("callback")
                if callback is not None:
                    callback(paths)
        except Exception as exc:         # noqa: BLE001 - 业务出错不该杀进程
            _stats["errors"] += 1
            _stats["last_error"] = "%s: %s" % (type(exc).__name__, exc)
        try:
            info["after_id"] = current.after(POLL_MS, pump)
        except Exception:                # noqa: BLE001 - 窗口销毁了
            info["after_id"] = None

    try:
        info["after_id"] = current.after(POLL_MS, pump)
    except Exception:                    # noqa: BLE001
        info["after_id"] = None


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
    after_id = info.get("after_id")
    if after_id:
        try:
            widget.after_cancel(after_id)
        except Exception:        # noqa: BLE001
            pass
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
           "stats", "DropQueue", "POLL_MS", "WM_DROPFILES"]
