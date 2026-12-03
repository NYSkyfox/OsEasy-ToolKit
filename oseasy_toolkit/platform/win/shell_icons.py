# -*- coding: utf-8 -*-
"""Windows shell 图标：按扩展名/目录类型取系统图标，编码成 PNG 字节。

只用 SHGFI_USEFILEATTRIBUTES 查「这种类型长什么样」，**不碰真实文件**：
远端条目在本机根本不存在，也不需要存在。取到的 HICON 用 GetIconInfo 拿
颜色位图与掩码位图，GetDIBits 转成 RGBA，再交给 core/png 编码。

为什么不用 DrawIconEx 画到 DIB：那是「把图标画到某块背景上」，透明区域会被
合成成黑色（32 位图标的 alpha 丢失），16 色老图标更是直接黑底。直接读颜色图 +
掩码图才能保留真正的透明。

本模块只返回字节，不 import tkinter（平台层不允许），转 PhotoImage 是 app 层的事。
"""
from __future__ import annotations

import ctypes
import os
import sys

from oseasy_toolkit.core import png

# ---- shell32 / user32 常量 ----
SHGFI_ICON = 0x000000100
SHGFI_SMALLICON = 0x000000001
SHGFI_USEFILEATTRIBUTES = 0x000000010
FILE_ATTRIBUTE_NORMAL = 0x00000080
FILE_ATTRIBUTE_DIRECTORY = 0x00000010
DIB_RGB_COLORS = 0
BI_RGB = 0

#: 目录图标的缓存键（扩展名键为空串时会撞上「无扩展名文件」，所以单独一个键）
DIR_KEY = "<dir>"

_loaded = False
_shell32 = None
_user32 = None
_gdi32 = None
_cache = {}
_SH_FILEINFO = None
_ICON_INFO = None
_BITMAP = None
_BITMAPINFOHEADER = None


def _load():
    """延迟加载 DLL 并声明参数类型（Linux 上 import 本模块不能有任何副作用）。"""
    global _loaded, _shell32, _user32, _gdi32
    global _SH_FILEINFO, _ICON_INFO, _BITMAP, _BITMAPINFOHEADER
    if _loaded:
        return
    _loaded = True
    if sys.platform != "win32":
        return
    from ctypes import wintypes
    _shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)

    class SHFILEINFOW(ctypes.Structure):
        _fields_ = [("hIcon", ctypes.c_void_p),
                    ("iIcon", ctypes.c_int),
                    ("dwAttributes", wintypes.DWORD),
                    ("szDisplayName", ctypes.c_wchar * 260),
                    ("szTypeName", ctypes.c_wchar * 80)]

    class ICONINFO(ctypes.Structure):
        _fields_ = [("fIcon", wintypes.BOOL),
                    ("xHotspot", wintypes.DWORD),
                    ("yHotspot", wintypes.DWORD),
                    ("hbmMask", ctypes.c_void_p),
                    ("hbmColor", ctypes.c_void_p)]

    class BITMAP(ctypes.Structure):
        _fields_ = [("bmType", wintypes.LONG),
                    ("bmWidth", wintypes.LONG),
                    ("bmHeight", wintypes.LONG),
                    ("bmWidthBytes", wintypes.LONG),
                    ("bmPlanes", wintypes.WORD),
                    ("bmBitsPixel", wintypes.WORD),
                    ("bmBits", ctypes.c_void_p)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD),
                    ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG),
                    ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD),
                    ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD),
                    ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG),
                    ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    _shell32.SHGetFileInfoW.restype = ctypes.c_size_t
    _user32.GetIconInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(ICONINFO)]
    _user32.GetIconInfo.restype = wintypes.BOOL
    _user32.DestroyIcon.argtypes = [ctypes.c_void_p]
    _user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    _user32.GetSystemMetrics.restype = ctypes.c_int
    _gdi32.GetObjectW.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                  ctypes.c_void_p]
    _gdi32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p,
                                 wintypes.UINT, wintypes.UINT,
                                 ctypes.c_void_p, ctypes.c_void_p,
                                 wintypes.UINT]
    _gdi32.GetDIBits.restype = ctypes.c_int
    _gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    _gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    _gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
    _gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
    # 结构体类存到模块级：每次 _fetch 都要 new 一个实例，别再从 DLL 对象上翻
    _SH_FILEINFO = SHFILEINFOW
    _ICON_INFO = ICONINFO
    _BITMAP = BITMAP
    _BITMAPINFOHEADER = BITMAPINFOHEADER
    _shell32.SHGetFileInfoW.argtypes = [ctypes.c_wchar_p, wintypes.DWORD,
                                        ctypes.POINTER(SHFILEINFOW),
                                        wintypes.UINT, wintypes.UINT]


def available():
    """当前平台能不能取 shell 图标。"""
    _load()
    return sys.platform == "win32" and _shell32 is not None


def small_icon_size():
    """系统小图标边长（按当前 DPI 缩放）：100% 是 16，150% 是 24。"""
    _load()
    if _user32 is None:
        return 16
    try:
        size = int(_user32.GetSystemMetrics(49))    # SM_CXSMICON
        return size if size > 0 else 16
    except Exception:            # noqa: BLE001 - 取不到就按 16 处理
        return 16


def _read_bitmap(hbm, width, height, bpp):
    """把 HBITMAP 读成 top-down 的原始像素字节；失败返回空串。"""
    header = _BITMAPINFOHEADER()
    header.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
    header.biWidth = width
    header.biHeight = -height          # 负高度 = 自顶向下，省一次翻转
    header.biPlanes = 1
    header.biBitCount = bpp
    header.biCompression = BI_RGB
    stride = ((width * bpp + 31) // 32) * 4
    buf = ctypes.create_string_buffer(stride * height)
    # 必须给一个兼容 DC：图标里的位图是 DDB（设备相关位图），GetDIBits 只有在
    # 目标是 DIB section 时才允许 hdc=NULL。传 NULL 会静默失败并返回 0，
    # 于是整张图读成 0 —— 表现为「PNG 合法、尺寸正确、内容纯黑」。
    hdc = _gdi32.CreateCompatibleDC(None)
    if not hdc:
        return b""
    try:
        got = _gdi32.GetDIBits(hdc, hbm, 0, height, buf,
                               ctypes.byref(header), DIB_RGB_COLORS)
    finally:
        _gdi32.DeleteDC(hdc)
    if got == 0:
        return b""
    return buf.raw


def _hicon_to_rgba(hicon):
    """HICON → (w, h, RGBA 字节)。透明处 alpha=0。"""
    info = _ICON_INFO()
    if not _user32.GetIconInfo(hicon, ctypes.byref(info)):
        return 0, 0, b""
    try:
        bmp = _BITMAP()
        ref = info.hbmColor or info.hbmMask
        if not ref or not _gdi32.GetObjectW(ref, ctypes.sizeof(bmp),
                                           ctypes.byref(bmp)):
            return 0, 0, b""
        width, height = int(bmp.bmWidth), int(bmp.bmHeight)
        if width <= 0 or height <= 0:
            return 0, 0, b""
        colour = b""
        if info.hbmColor:
            colour = _read_bitmap(info.hbmColor, width, height, 32)
        # 掩码也按 32bpp 读：GetDIBits 会替我们做 1bpp→32bpp 的转换，
        # 省掉手工构造 bmiColors 调色板（少了它，1bpp 的 GetDIBits 直接失败）。
        # 转换后：掩码位 1 → 白色(非零) = 透明；位 0 → 黑色 = 不透明。
        mask = b""
        if info.hbmMask:
            mask = _read_bitmap(info.hbmMask, width, height, 32)

        # 关键判断：不是所有图标都有 alpha 通道。
        # 32 位图标（现代）alpha 里带透明信息；24 位 + 掩码的老图标，颜色位图的
        # alpha 全是 0，透明信息只在掩码里。第一版没做这个区分，于是所有图标都
        # 被读成 alpha=0 —— PNG 合法、尺寸也对，但整张图全透明，界面上等于没有图标
        # （GitHub windows-latest 上 alpha_ratio=0.0 就是这么发现的）。
        has_alpha = False
        for i in range(3, len(colour), 4):
            if colour[i]:
                has_alpha = True
                break

        out = bytearray(width * height * 4)
        for y in range(height):
            crow = y * width * 4
            for x in range(width):
                o = (y * width + x) * 4
                if colour:
                    b, g, r, a = colour[crow + x * 4:crow + x * 4 + 4]
                else:
                    b = g = r = a = 0
                if not has_alpha:
                    if mask:
                        m = crow + x * 4
                        transparent = bool(mask[m] or mask[m + 1] or mask[m + 2])
                        a = 0 if transparent else 255
                    else:
                        a = 255
                out[o:o + 4] = bytes((r, g, b, a))
        return width, height, bytes(out)
    finally:
        for hbm in (info.hbmColor, info.hbmMask):
            if hbm:
                _gdi32.DeleteObject(hbm)


def icon_png(name_or_key):
    """按扩展名（或 DIR_KEY）取图标，返回 PNG 字节；取不到返回 b""。

    结果按 key 缓存在模块级字典里：一个目录列表通常只有十几种扩展名，
    缓存后整页渲染零额外调用。
    """
    key = (name_or_key or "").strip().lower()
    if key in _cache:
        return _cache[key]
    data = b""
    try:
        data = _fetch(key)
    except Exception:            # noqa: BLE001 - 图标是装饰，任何失败都不能影响列目录
        data = b""
    _cache[key] = data
    return data


def icon_png_for(path, is_dir=False, use_attributes=True):
    """低层入口：按给定路径/属性取图标 PNG。取不到返回 b""。

    is_dir 只影响 dwFileAttributes；use_attributes=False 时要求 path 真实存在，
    换来的是「用户本机那种类型」的真实图标（例如他会话里的文件夹图标可能被
    主题改过）。探针与自检都走这个入口，避免两处各写一份 SHGetFileInfo 调用。
    """
    _load()
    if _shell32 is None:
        return b""
    attrs = FILE_ATTRIBUTE_DIRECTORY if is_dir else FILE_ATTRIBUTE_NORMAL
    flags = SHGFI_ICON | SHGFI_SMALLICON
    if use_attributes:
        flags |= SHGFI_USEFILEATTRIBUTES
    info = _SH_FILEINFO()
    if not _shell32.SHGetFileInfoW(path or "", attrs, ctypes.byref(info),
                                   ctypes.sizeof(info), flags):
        return b""
    hicon = info.hIcon
    if not hicon:
        return b""
    try:
        width, height, rgba = _hicon_to_rgba(hicon)
        if not rgba:
            return b""
        return png.encode_rgba(width, height, rgba)
    finally:
        _user32.DestroyIcon(hicon)


#: 「文件夹」图标的候选取法，按可靠性排序；folder_icon_png() 依次尝试。
#: 真机上必须用一条**真实存在的目录**（默认 %SystemRoot%）：
#:   * 传空路径 + FILE_ATTRIBUTE_DIRECTORY 时，Windows 会给出盘符/未知设备图标
#:     （用户反馈的就是这个：文件夹显示成 C 盘那种图标）；
#:   * 传一个不存在的目录名也一样，shell 只能退回通用图标。
FOLDER_PATHS = ("SystemRoot", "windir", "ProgramFiles")


def folder_icon_png():
    """目录图标：优先用真实存在的系统目录，拿不到再退回假路径。

    为什么不是「造一个假目录名交给 USEFILEATTRIBUTES」：试过，Windows 对目录
    不看扩展名，只按属性查表，假路径反而可能落到驱动器的通用图标上。
    """
    seen = set()
    for key in FOLDER_PATHS:
        path = os.environ.get(key) or ""
        if path and path not in seen and os.path.isdir(path):
            seen.add(path)
            data = icon_png_for(path, is_dir=True, use_attributes=False)
            if data:
                return data
    # 系统目录都取不到（几乎不会发生）：留一个显式兜底，别静默返回空
    for guess in ("C:" + chr(92) + "Windows", "C:" + chr(92) + "Program Files"):
        if os.path.isdir(guess):
            data = icon_png_for(guess, is_dir=True, use_attributes=False)
            if data:
                return data
    return icon_png_for("folder", is_dir=True, use_attributes=True)


def _fetch(key):
    if key == DIR_KEY:
        return folder_icon_png()
    # 造一个假文件名交给 shell：它只看扩展名，配合 USEFILEATTRIBUTES 不会碰磁盘
    return icon_png_for("x" + key, is_dir=False, use_attributes=True)


def clear_cache():
    """清缓存（DPI 变化后图标尺寸会变，需要重新取）。"""
    _cache.clear()


__all__ = ["available", "small_icon_size", "icon_png", "icon_png_for",
           "folder_icon_png", "FOLDER_PATHS", "clear_cache", "DIR_KEY"]
