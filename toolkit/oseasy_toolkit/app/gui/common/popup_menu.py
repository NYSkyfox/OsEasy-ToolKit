# -*- coding: utf-8 -*-
"""弹出菜单：Windows 下走**系统原生菜单**，其他平台回退 tk.Menu。

为什么不用 tk.Menu：tk.Menu 在 Windows 上并不是系统原生菜单，而是 Tk 自己拿
3D 立体边框画的（灰底 + 凸起边框，Win95/2000 那一代的观感），ttk 主题改不动它。
真正的原生菜单要直接调 Win32：

    CreatePopupMenu()                          建空菜单
    AppendMenuW(hmenu, MF_STRING, id, text)    追加条目（"文本\\t快捷键" 由系统右对齐）
    TrackPopupMenu(hmenu, TPM_RETURNCMD, ...)  模态弹出并同步返回选中 id
    DestroyMenu(hmenu)                         释放

这样得到的是资源管理器/记事本那种系统菜单：跟随系统主题（含深色模式）、圆角、
原生悬停高亮，无需任何自绘。

对外只有一个类 PopupMenu：
    menu = PopupMenu(root)
    menu.post(x_root, y_root, [(标签, 快捷键, 回调, 是否可用), (None,) * 4, ...])
标签为 None 表示分隔线。
"""
from __future__ import annotations

import ctypes
import sys
import tkinter as tk

#: MF_* 菜单项标志
MF_STRING = 0x0000
MF_SEPARATOR = 0x0800
MF_GRAYED = 0x0001

#: TPM_* 弹出标志
TPM_LEFTALIGN = 0x0000
TPM_RIGHTBUTTON = 0x0002
TPM_RETURNCMD = 0x0100

#: 菜单项命令 ID 起始值（避开系统保留区间）
CMD_BASE = 0x9000

#: GA_ROOT：取顶层祖先窗口
GA_ROOT = 2
#: IDC_ARROW：标准箭头光标资源 ID
IDC_ARROW = 32512
#: WM_NULL：弹出结束后推一条空消息，保证菜单被正确撤下
WM_NULL = 0x0000


class _Win32Popup(object):
    """Win32 原生弹出菜单（只在 Windows 下实例化）。"""

    def __init__(self):
        from ctypes import wintypes

        self._wintypes = wintypes
        self._user32 = ctypes.windll.user32
        u = self._user32
        HMENU = wintypes.HANDLE
        u.CreatePopupMenu.restype = HMENU
        u.CreatePopupMenu.argtypes = []
        u.AppendMenuW.restype = wintypes.BOOL
        u.AppendMenuW.argtypes = [HMENU, wintypes.UINT, ctypes.c_size_t,
                                  wintypes.LPCWSTR]
        u.TrackPopupMenu.restype = ctypes.c_int
        u.TrackPopupMenu.argtypes = [HMENU, wintypes.UINT, ctypes.c_int,
                                     ctypes.c_int, ctypes.c_int,
                                     wintypes.HWND, ctypes.c_void_p]
        u.DestroyMenu.restype = wintypes.BOOL
        u.DestroyMenu.argtypes = [HMENU]
        u.GetCursor.restype = wintypes.HANDLE
        u.GetCursor.argtypes = []
        u.SetCursor.restype = wintypes.HANDLE
        u.SetCursor.argtypes = [wintypes.HANDLE]
        u.LoadCursorW.restype = wintypes.HANDLE
        # 第二参既能是资源 ID，也能是字符串指针（MAKEINTRESOURCE），用 LPWSTR 承载两种
        u.LoadCursorW.argtypes = [wintypes.HANDLE, wintypes.LPWSTR]
        u.GetAncestor.restype = wintypes.HWND
        u.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        u.SetForegroundWindow.restype = wintypes.BOOL
        u.SetForegroundWindow.argtypes = [wintypes.HWND]
        u.PostMessageW.restype = wintypes.BOOL
        u.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                   wintypes.WPARAM, wintypes.LPARAM]

    # ---- 工具 ----
    def owner_hwnd(self, root):
        """winfo_id() 拿到的是子窗口，菜单 owner 要顶层窗口才不会掉焦点。"""
        try:
            hwnd = root.winfo_id()
        except tk.TclError:
            return 0
        try:
            top = self._user32.GetAncestor(hwnd, GA_ROOT)
            return top or hwnd
        except Exception:
            return hwnd

    def _item_text(self, label, accel):
        """拼 Win32 条目文本：& 需转义（否则被当助记符），快捷键用 \\t 分隔右对齐。"""
        text = str(label).replace("&", "&&")
        if accel:
            text += "\t" + str(accel)
        return text

    def _arrow_cursor(self):
        """菜单打开期间强制标准箭头，否则会残留 I-beam 文本光标。"""
        return self._user32.LoadCursorW(
            None, ctypes.cast(IDC_ARROW, self._wintypes.LPWSTR))

    # ---- 弹出 ----
    def post(self, root, x_root, y_root, items):
        """模态弹出菜单；返回被选中条目的回调（未选中返回 None）。"""
        u = self._user32
        hmenu = u.CreatePopupMenu()
        if not hmenu:
            return None
        hwnd = self.owner_hwnd(root)
        cmds = {}
        try:
            for idx, item in enumerate(items):
                if item[0] is None:
                    u.AppendMenuW(hmenu, MF_SEPARATOR, 0, None)
                    continue
                label, accel, action, enabled = item
                cmd_id = CMD_BASE + idx
                flags = MF_STRING if enabled else (MF_STRING | MF_GRAYED)
                u.AppendMenuW(hmenu, flags, cmd_id,
                              self._item_text(label, accel))
                if enabled:
                    cmds[cmd_id] = action

            saved = u.GetCursor()
            u.SetCursor(self._arrow_cursor())
            if hwnd:
                # 先置前台：否则点菜单外部不一定能撤下菜单（Win32 老规矩）
                u.SetForegroundWindow(hwnd)
            try:
                sel = u.TrackPopupMenu(
                    hmenu, TPM_RETURNCMD | TPM_RIGHTBUTTON | TPM_LEFTALIGN,
                    int(x_root), int(y_root), 0, hwnd, None)
            finally:
                u.SetCursor(saved)
                if hwnd:
                    u.PostMessageW(hwnd, WM_NULL, 0, 0)
        finally:
            u.DestroyMenu(hmenu)
        return cmds.get(sel)


class PopupMenu(object):
    """弹出菜单门面：Windows 用系统原生菜单，其他平台回退 tk.Menu。

    条目是四元组 (标签, 快捷键, 回调, 是否可用)；标签为 None 表示分隔线。
    """

    def __init__(self, root):
        self.root = root
        self._win = _Win32Popup() if sys.platform == "win32" else None
        self._tk_menu = None if self._win is not None else tk.Menu(root, tearoff=False)

    def post(self, x_root, y_root, items):
        """在屏幕坐标处弹出菜单；选中后执行对应回调。"""
        items = list(items or [])
        if not any(it[0] is not None for it in items):
            return
        if self._win is not None:
            action = self._win.post(self.root, x_root, y_root, items)
            if callable(action):
                action()
            return
        self._post_tk(x_root, y_root, items)

    # ---- 非 Windows 回退 ----
    def _post_tk(self, x_root, y_root, items):
        menu = self._tk_menu
        menu.delete(0, "end")
        for label, accel, action, enabled in items:
            if label is None:
                menu.add_separator()
                continue
            menu.add_command(label=label, accelerator=accel or "",
                             command=action,
                             state="normal" if enabled else "disabled")
        try:
            menu.tk_popup(x_root, y_root)
        finally:
            try:
                menu.grab_release()
            except tk.TclError:
                pass

    def close(self):
        """兼容接口：原生菜单是模态的，返回时已关闭，这里无事可做。"""
        return None


__all__ = ["PopupMenu"]