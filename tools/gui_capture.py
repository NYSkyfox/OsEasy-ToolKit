#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""窗口截图小工具（Windows / 无第三方依赖 / Python 3.8 兼容）

用法:
    python gui_capture.py out.bmp [窗口标题子串]

行为:
    1) 若给了窗口标题子串：枚举顶层窗口，找到标题包含该子串的可见窗口；
       先 ShowWindow(SW_RESTORE) + SetForegroundWindow 前置，再按窗口矩形 BitBlt。
    2) 未找到窗口或未给标题：抓取整个虚拟屏幕。
    3) 输出为 32bpp 的 BMP（后续可用 PowerShell System.Drawing 转 PNG）。
"""

import ctypes
import sys

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", ctypes.c_uint32),
        ("biWidth", ctypes.c_int32),
        ("biHeight", ctypes.c_int32),
        ("biPlanes", ctypes.c_uint16),
        ("biBitCount", ctypes.c_uint16),
        ("biCompression", ctypes.c_uint32),
        ("biSizeImage", ctypes.c_uint32),
        ("biXPelsPerMeter", ctypes.c_int32),
        ("biYPelsPerMeter", ctypes.c_int32),
        ("biClrUsed", ctypes.c_uint32),
        ("biClrImportant", ctypes.c_uint32),
    ]


class BITMAPFILEHEADER(ctypes.Structure):
    _fields_ = [
        ("bfType", ctypes.c_uint16),
        ("bfSize", ctypes.c_uint32),
        ("bfReserved1", ctypes.c_uint16),
        ("bfReserved2", ctypes.c_uint16),
        ("bfOffBits", ctypes.c_uint32),
    ]


ENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)


def find_window(substr):
    """返回 (hwnd, title)，标题包含 substr 的第一个可见顶层窗口。"""
    hits = []

    def cb(hwnd, _lparam):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n <= 0:
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        title = buf.value
        if substr in title:
            hits.append((hwnd, title))
            return False
        return True

    user32.EnumWindows(ENUMPROC(cb), None)
    return hits[0] if hits else (None, "")


def bring_to_front(hwnd):
    SW_RESTORE = 9
    try:
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetForegroundWindow(hwnd)
    except Exception:                                   # noqa: BLE001
        pass


def save_bmp(path, x, y, width, height):
    hdc_screen = user32.GetDC(None)
    hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
    bmp = gdi32.CreateCompatibleBitmap(hdc_screen, width, height)
    try:
        gdi32.SelectObject(hdc_mem, bmp)
        SRCCOPY = 0x00CC0020
        ok = gdi32.BitBlt(hdc_mem, 0, 0, width, height, hdc_screen, x, y, SRCCOPY)
        if not ok:
            raise OSError("BitBlt failed")

        bi = BITMAPINFOHEADER()
        bi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bi.biWidth = width
        bi.biHeight = -height            # top-down
        bi.biPlanes = 1
        bi.biBitCount = 32
        bi.biCompression = 0

        fh = BITMAPFILEHEADER()
        fh.bfType = 0x4D42
        fh.bfSize = (ctypes.sizeof(BITMAPFILEHEADER) +
                     ctypes.sizeof(BITMAPINFOHEADER) + width * height * 4)
        fh.bfOffBits = ctypes.sizeof(BITMAPFILEHEADER) + ctypes.sizeof(BITMAPINFOHEADER)

        buf = ctypes.create_string_buffer(width * height * 4)
        got = gdi32.GetDIBits(hdc_mem, bmp, 0, height, buf,
                              ctypes.byref(bi), 0)
        if not got:
            raise OSError("GetDIBits failed")
        with open(path, "wb") as fh_out:
            fh_out.write(ctypes.string_at(ctypes.addressof(fh),
                                          ctypes.sizeof(fh)))
            fh_out.write(ctypes.string_at(ctypes.addressof(bi),
                                          ctypes.sizeof(bi)))
            fh_out.write(buf.raw)
        return width, height
    finally:
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(None, hdc_screen)


def main():
    if len(sys.argv) < 2:
        sys.stderr.write(__doc__)
        return 2
    out = sys.argv[1]
    substr = sys.argv[2] if len(sys.argv) > 2 else ""

    if substr:
        hwnd, title = find_window(substr)
        if hwnd:
            bring_to_front(hwnd)
            ctypes.windll.kernel32.Sleep(400)
            rect = RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            x = rect.left
            y = rect.top
            w = max(1, rect.right - rect.left)
            h = max(1, rect.bottom - rect.top)
            sw, sh = save_bmp(out, x, y, w, h)
            safe = title.encode("unicode_escape").decode("ascii", "replace")
            print("window=%s hwnd=%s rect=(%d,%d,%d,%d) saved=%dx%d -> %s"
                  % (safe, hwnd, x, y, w, h, sw, sh, out))
            return 0
        print("window not found (substr escaped); fallback to screen: %s"
              % substr.encode("unicode_escape").decode("ascii", "replace"))

    sw = user32.GetSystemMetrics(78)      # SM_CXVIRTUALSCREEN
    sh = user32.GetSystemMetrics(79)      # SM_CYVIRTUALSCREEN
    w, h = save_bmp(out, 0, 0, sw, sh)
    print("screen saved=%dx%d -> %s" % (w, h, out))
    return 0


if __name__ == "__main__":
    sys.exit(main())