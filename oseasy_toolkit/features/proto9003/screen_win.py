# -*- coding: utf-8 -*-
"""Windows 内置桌面抓屏：GDI BitBlt 取像素，GDI+ 缩放并编码 JPEG。

只依赖 Python 标准库（ctypes）与 Windows 自带的 user32/gdi32/gdiplus，
不启动外部进程，也不需要 Pillow。非 Windows、会话不可见或任一 API 失败时
返回 None，由调用方回退到 ffmpeg/Pillow。
"""
from __future__ import annotations

import os

#: GDI+ PixelFormat32bppRGB（忽略 alpha，避免 DIB 全 0 alpha 被当成透明）
PIXEL_FORMAT_32BPP_RGB = 0x00022009


def capture_desktop_jpeg(width=64):
    """抓取整个桌面，拉伸缩放到 width×width，返回 JPEG 字节；失败返回 None。"""
    if os.name != "nt":
        return None
    try:
        return _capture(width)
    except Exception:
        return None


def _capture(width):
    import ctypes
    import tempfile

    width = max(16, min(512, int(width or 64)))
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    gdip = ctypes.WinDLL("gdiplus", use_last_error=True)

    def proto(fn, restype, argtypes):
        fn.restype = restype
        fn.argtypes = argtypes

    void_p = ctypes.c_void_p
    c_int = ctypes.c_int
    c_uint = ctypes.c_uint
    c_uint32 = ctypes.c_uint32

    proto(user32.GetSystemMetrics, c_int, [c_int])
    proto(user32.GetDC, void_p, [void_p])
    proto(user32.ReleaseDC, c_int, [void_p, void_p])
    proto(gdi32.CreateCompatibleDC, void_p, [void_p])
    proto(gdi32.CreateCompatibleBitmap, void_p, [void_p, c_int, c_int])
    proto(gdi32.SelectObject, void_p, [void_p, void_p])
    proto(gdi32.BitBlt, c_int, [void_p, c_int, c_int, c_int, c_int,
                                void_p, c_int, c_int, c_uint32])
    proto(gdi32.GetDIBits, c_int, [void_p, void_p, c_uint, c_uint,
                                   void_p, void_p, c_uint])
    proto(gdi32.DeleteObject, c_int, [void_p])
    proto(gdi32.DeleteDC, c_int, [void_p])

    class BMIH(ctypes.Structure):
        _fields_ = [("biSize", c_uint32), ("biWidth", ctypes.c_int32),
                    ("biHeight", ctypes.c_int32), ("biPlanes", ctypes.c_uint16),
                    ("biBitCount", ctypes.c_uint16),
                    ("biCompression", c_uint32),
                    ("biSizeImage", c_uint32),
                    ("biXPelsPerMeter", ctypes.c_int32),
                    ("biYPelsPerMeter", ctypes.c_int32),
                    ("biClrUsed", c_uint32),
                    ("biClrImportant", c_uint32)]

    class StartupInput(ctypes.Structure):
        _fields_ = [("GdiplusVersion", c_uint32),
                    ("DebugEventCallback", void_p),
                    ("SuppressBackgroundThread", c_int),
                    ("SuppressExternalCodecs", c_int)]

    class GUID(ctypes.Structure):
        _fields_ = [("Data1", c_uint32), ("Data2", ctypes.c_uint16),
                    ("Data3", ctypes.c_uint16),
                    ("Data4", ctypes.c_ubyte * 8)]

    proto(gdip.GdiplusStartup, c_int,
          [ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(StartupInput), void_p])
    proto(gdip.GdiplusShutdown, None, [ctypes.c_size_t])
    proto(gdip.GdipCreateBitmapFromScan0, c_int,
          [c_int, c_int, c_int, c_int, void_p, ctypes.POINTER(void_p)])
    proto(gdip.GdipGetImageGraphicsContext, c_int,
          [void_p, ctypes.POINTER(void_p)])
    proto(gdip.GdipSetInterpolationMode, c_int, [void_p, c_int])
    proto(gdip.GdipSetPixelOffsetMode, c_int, [void_p, c_int])
    proto(gdip.GdipDrawImageRectI, c_int,
          [void_p, void_p, c_int, c_int, c_int, c_int])
    proto(gdip.GdipDeleteGraphics, c_int, [void_p])
    proto(gdip.GdipDisposeImage, c_int, [void_p])
    proto(gdip.GdipSaveImageToFile, c_int,
          [void_p, ctypes.c_wchar_p, ctypes.POINTER(GUID), void_p])

    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

    # 多显示器：取整个虚拟桌面，与 Pillow ImageGrab.grab() / ffmpeg desktop 一致
    vx = user32.GetSystemMetrics(76)
    vy = user32.GetSystemMetrics(77)
    sw = user32.GetSystemMetrics(78)
    sh = user32.GetSystemMetrics(79)
    if sw <= 0 or sh <= 0:
        return None

    hdesk = user32.GetDC(None)
    if not hdesk:
        return None
    memdc = None
    bmp = None
    old = None
    try:
        memdc = gdi32.CreateCompatibleDC(hdesk)
        bmp = gdi32.CreateCompatibleBitmap(hdesk, sw, sh) if memdc else None
        if not memdc or not bmp:
            return None
        old = gdi32.SelectObject(memdc, bmp)
        if not gdi32.BitBlt(memdc, 0, 0, sw, sh, hdesk, vx, vy, 0x00CC0020):
            return None
        gdi32.SelectObject(memdc, old)
        old = None
        bi = BMIH()
        bi.biSize = ctypes.sizeof(BMIH)
        bi.biWidth = sw
        bi.biHeight = -sh              # 负数 = 自上而下，交给 GDI+ 的顺序
        bi.biPlanes = 1
        bi.biBitCount = 32
        bi.biCompression = 0
        pixels = ctypes.create_string_buffer(sw * sh * 4)
        if not gdi32.GetDIBits(memdc, bmp, 0, sh, pixels,
                               ctypes.byref(bi), 0):
            return None
    finally:
        if old and memdc:
            gdi32.SelectObject(memdc, old)
        if bmp:
            gdi32.DeleteObject(bmp)
        if memdc:
            gdi32.DeleteDC(memdc)
        user32.ReleaseDC(None, hdesk)

    token = ctypes.c_size_t()
    startup = StartupInput()
    startup.GdiplusVersion = 1
    if gdip.GdiplusStartup(ctypes.byref(token), ctypes.byref(startup), None) != 0:
        return None

    src = void_p()
    dst = void_p()
    gfx = void_p()
    path = None
    try:
        status = gdip.GdipCreateBitmapFromScan0(
            sw, sh, sw * 4, PIXEL_FORMAT_32BPP_RGB,
            ctypes.cast(pixels, void_p), ctypes.byref(src))
        if status != 0 or not src.value:
            return None
        outbuf = ctypes.create_string_buffer(width * width * 4)
        status = gdip.GdipCreateBitmapFromScan0(
            width, width, width * 4, PIXEL_FORMAT_32BPP_RGB,
            ctypes.cast(outbuf, void_p), ctypes.byref(dst))
        if status != 0 or not dst.value:
            return None
        if gdip.GdipGetImageGraphicsContext(dst, ctypes.byref(gfx)) != 0:
            return None
        gdip.GdipSetInterpolationMode(gfx, 7)      # HighQualityBicubic
        gdip.GdipSetPixelOffsetMode(gfx, 2)        # HighQuality
        if gdip.GdipDrawImageRectI(gfx, src, 0, 0, width, width) != 0:
            return None
        gdip.GdipDeleteGraphics(gfx)
        gfx = void_p()

        jpeg = GUID()
        jpeg.Data1 = 0x557CF401
        jpeg.Data2 = 0x1A04
        jpeg.Data3 = 0x11D3
        for i, value in enumerate((0x9A, 0x73, 0x00, 0x00,
                                   0xF8, 0x1E, 0xF3, 0x2E)):
            jpeg.Data4[i] = value

        fd, path = tempfile.mkstemp(prefix="oseasy_thumb_", suffix=".jpg")
        os.close(fd)
        os.unlink(path)
        if gdip.GdipSaveImageToFile(dst, path, ctypes.byref(jpeg), None) != 0:
            return None
        with open(path, "rb") as fh:
            data = fh.read()
        return data if data[:2] == b"\xff\xd8" else None
    finally:
        if gfx.value:
            gdip.GdipDeleteGraphics(gfx)
        if dst.value:
            gdip.GdipDisposeImage(dst)
        if src.value:
            gdip.GdipDisposeImage(src)
        gdip.GdiplusShutdown(token)
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass
