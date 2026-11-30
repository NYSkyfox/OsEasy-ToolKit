# -*- coding: utf-8 -*-
'''进程 DPI 感知：让 Windows 别再对窗口做位图拉伸。

为什么需要：没声明感知时，系统把整个窗口按 96 DPI 画完再放大；在 125%/150% 的机器上
文字发虚、菜单边框变糊，看起来就像「十年前的 Tk 老界面」。声明之后窗口按真实像素绘制，
Win32 原生菜单也由系统按当前 DPI 渲染，边缘是清晰的。

层级：本模块只做系统调用与数值换算，不碰 tkinter；缩放系数由 Tk 侧自己应用。
'''
from __future__ import annotations

import ctypes
import os
import sys

__all__ = ['PER_MONITOR_AWARE_V2', 'ENV_SWITCH', 'enabled', 'enable',
           'system_dpi', 'scaling_for', 'apply_scaling']

#: SetProcessDpiAwarenessContext 的 PER_MONITOR_AWARE_V2
PER_MONITOR_AWARE_V2 = -4
#: 设为 1 可强制关掉本模块（老机器/远程桌面排障用）
ENV_SWITCH = 'OSEASY_NO_DPI'

_LOGPIXELSX = 88
_FALLBACK_DPI = 96
_ENABLED = False


def _switch_off():
    return bool(os.environ.get(ENV_SWITCH))


def enabled():
    '''本进程是否已经成功声明 DPI 感知。'''
    return _ENABLED


def enable():
    '''依次尝试 V2 → 系统级 → 老 API。返回 (ok, 说明)。'''
    global _ENABLED
    if _ENABLED:
        return True, '已启用'
    if sys.platform != 'win32':
        return False, '非 Windows'
    if _switch_off():
        return False, '已由 %s 关闭' % ENV_SWITCH
    try:
        user32 = ctypes.windll.user32
    except Exception as exc:
        return False, 'user32 不可用：%s' % exc

    setter = getattr(user32, 'SetProcessDpiAwarenessContext', None)
    if setter is not None:
        try:
            setter.restype = ctypes.c_bool
            setter.argtypes = [ctypes.c_void_p]
            if setter(ctypes.c_void_p(PER_MONITOR_AWARE_V2)):
                _ENABLED = True
                return True, 'PER_MONITOR_AWARE_V2'
        except Exception:
            pass

    try:
        if ctypes.windll.shcore.SetProcessDpiAwareness(2) == 0:
            _ENABLED = True
            return True, 'PER_MONITOR（shcore）'
    except Exception:
        pass

    try:
        if user32.SetProcessDPIAware():
            _ENABLED = True
            return True, 'SYSTEM（老 API）'
    except Exception:
        pass
    return False, '全部尝试失败'


def system_dpi():
    '''主屏 DPI（拿不到就给 96）。'''
    if sys.platform != 'win32':
        return _FALLBACK_DPI
    try:
        getter = getattr(ctypes.windll.user32, 'GetDpiForSystem', None)
        if getter is not None:
            value = int(getter())
            if value > 0:
                return value
    except Exception:
        pass
    try:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        hdc = user32.GetDC(0)
        try:
            value = int(gdi32.GetDeviceCaps(hdc, _LOGPIXELSX))
        finally:
            user32.ReleaseDC(0, hdc)
        if value > 0:
            return value
    except Exception:
        pass
    return _FALLBACK_DPI


def scaling_for(dpi):
    '''DPI → Tk 的 scaling（Tk 用「像素/点」，1 点 = 1/72 英寸）。'''
    try:
        value = float(dpi)
    except (TypeError, ValueError):
        value = float(_FALLBACK_DPI)
    if value <= 0:
        value = float(_FALLBACK_DPI)
    return value / 72.0


def apply_scaling(root, dpi=None):
    '''把 scaling 应用到 Tk 根窗口。未启用感知时不动（否则会双重放大）。'''
    if root is None or not _ENABLED:
        return None
    value = scaling_for(system_dpi() if dpi is None else dpi)
    try:
        root.tk.call('tk', 'scaling', value)
    except Exception:
        return None
    return value
