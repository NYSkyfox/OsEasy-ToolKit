#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""xenthon Fluent 截图：在 Windows 桌面启动真实 xenthon 窗口，逐页切换并抓图。

用法（Windows + 已安装 xenthon）::

    python tools/dev/xent_shots.py --out xent-shots
    python tools/dev/xent_shots.py --out xent-shots --pages 0,1,8,9

截图顺序对应 TAB_SPECS 的 15 个页面；整程一个进程，切换用 xt.post(("nav", i))。
窗口会先最大化，再逐页等待渲染后抓取。图像优先用屏幕抓取，拿不到内容时回退
PrintWindow(PW_RENDERFULLCONTENT)。输出目录内写 manifest.json。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import sys
import tempfile
import threading
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

PAGES = (
    (0, "home"), (1, "environment"), (2, "student"), (3, "teacher"),
    (4, "mmpc9030"), (5, "remote"), (6, "liss8045"), (7, "arp"),
    (8, "patch"), (9, "voi"), (10, "capture"), (11, "advanced"),
    (12, "unlock"), (13, "mount"), (14, "other"),
)

#: 进入某页后需要主动触发一次的数据加载：(消息, 额外等待秒)
PREP = {
    7: (("arp", "refresh"), 2.0),
    8: (("patch", "refresh"), 3.0),
    9: (("voi", "refresh"), 3.0),
}


def _user32():
    if os.name != "nt":
        raise RuntimeError("xenthon 截图只能在 Windows 上运行")
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND,
                                                ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.IsWindowVisible.restype = wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    user32.GetWindowRect.restype = wintypes.BOOL
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT,
                                    wintypes.WPARAM, wintypes.LPARAM]
    user32.PostMessageW.restype = wintypes.BOOL
    user32.GetWindowDC.argtypes = [wintypes.HWND]
    user32.GetWindowDC.restype = ctypes.c_void_p
    user32.ReleaseDC.argtypes = [wintypes.HWND, ctypes.c_void_p]
    user32.ReleaseDC.restype = ctypes.c_int
    user32.PrintWindow.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.UINT]
    user32.PrintWindow.restype = wintypes.BOOL
    gdi32.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    gdi32.CreateCompatibleDC.restype = ctypes.c_void_p
    gdi32.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int,
                                             ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = ctypes.c_void_p
    gdi32.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    gdi32.SelectObject.restype = ctypes.c_void_p
    gdi32.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT,
                                wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p,
                                wintypes.UINT]
    gdi32.GetDIBits.restype = ctypes.c_int
    gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [ctypes.c_void_p]
    gdi32.DeleteDC.restype = wintypes.BOOL
    return user32, gdi32


def _windows_of_self():
    user32, _gdi32 = _user32()
    out = []
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [enum_proc, wintypes.LPARAM]
    user32.EnumWindows.restype = wintypes.BOOL

    @enum_proc
    def callback(hwnd, _lparam):
        try:
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value != os.getpid() or not user32.IsWindowVisible(hwnd):
                return True
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return True
            area = max(0, rect.right - rect.left) * max(0, rect.bottom - rect.top)
            if area <= 0:
                return True
            length = user32.GetWindowTextLengthW(hwnd)
            title = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, title, length + 1)
            out.append({"area": area, "hwnd": hwnd, "title": title.value,
                        "rect": (rect.left, rect.top, rect.right, rect.bottom)})
        except Exception:
            pass
        return True

    user32.EnumWindows(callback, 0)
    out.sort(key=lambda one: -one["area"])
    return out


def _wait_window(seconds=60.0):
    deadline = time.time() + seconds
    while time.time() < deadline:
        rows = _windows_of_self()
        if rows:
            return rows[0]
        time.sleep(0.25)
    raise RuntimeError("等待 xenthon 窗口超时（%ss）" % seconds)


def _rect_of(hwnd):
    user32, _gdi32 = _user32()
    rect = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        raise RuntimeError("GetWindowRect 失败")
    return rect.left, rect.top, rect.right, rect.bottom


def _varied(image):
    colors = image.convert("RGB").resize((48, 48)).getcolors(maxcolors=1024)
    return colors is None or len(colors) > 1


def _print_window(hwnd, width, height):
    from PIL import Image
    user32, gdi32 = _user32()

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
                    ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                    ("biSizeImage", wintypes.DWORD),
                    ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG),
                    ("biClrUsed", wintypes.DWORD),
                    ("biClrImportant", wintypes.DWORD)]

    class BITMAPINFO(ctypes.Structure):
        _fields_ = [("bmiHeader", BITMAPINFOHEADER),
                    ("bmiColors", wintypes.DWORD * 3)]

    hdc = user32.GetWindowDC(hwnd)
    mem = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, width, height)
    old = gdi32.SelectObject(mem, bmp)
    try:
        user32.PrintWindow(hwnd, mem, 2)
        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = width
        bmi.bmiHeader.biHeight = -height
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = 0
        buf = ctypes.create_string_buffer(width * height * 4)
        gdi32.GetDIBits(mem, bmp, 0, height, buf, ctypes.byref(bmi), 0)
        return Image.frombuffer("RGB", (width, height), buf, "raw", "BGRX", 0, 1).copy()
    finally:
        gdi32.SelectObject(mem, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mem)
        user32.ReleaseDC(hwnd, hdc)


def _grab(hwnd):
    from PIL import ImageGrab
    left, top, right, bottom = _rect_of(hwnd)
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0:
        raise RuntimeError("窗口尺寸无效：%sx%s" % (width, height))
    try:
        image = ImageGrab.grab(bbox=(left, top, right, bottom))
        if _varied(image):
            return image
        print("  screen grab 像空白，回退 PrintWindow", flush=True)
    except Exception as exc:          # noqa: BLE001
        print("  screen grab 失败：%s" % exc, flush=True)
    image = _print_window(hwnd, width, height)
    if not _varied(image):
        print("  PrintWindow 图像也近乎空白，仍保存", flush=True)
    return image


def _voi_fixture():
    from oseasy_toolkit.domain import voi_os as V
    buf = bytearray(V.OS_SIZE)
    buf[V.DISK_COUNT_OFF] = 3
    for index, value in enumerate((1, 0, 0)):
        buf[V.type_offset(index)] = value
        buf[V.date_offset(index)] = 1 if value else 0
    name = "Student-3309".encode("utf-16-le")
    buf[0:len(name)] = name
    host = "TEACH-ROOM-09".encode("utf-16-le")
    buf[V.COMPUTER_OFF:V.COMPUTER_OFF + len(host)] = host
    folder = tempfile.mkdtemp(prefix="xent_voi_")
    path = os.path.join(folder, "osinfo.bin")
    with open(path, "wb") as handle:
        handle.write(bytes(buf))
    return path


def _driver(xt, out_dir, pages):
    user32, _gdi32 = _user32()
    record = _wait_window(60.0)
    hwnd = record["hwnd"]
    print("window: %r hwnd=%s" % (record["title"], hwnd), flush=True)
    user32.ShowWindow(hwnd, 3)          # SW_MAXIMIZE
    user32.SetForegroundWindow(hwnd)
    time.sleep(8.0)          # 等首页状态采集完成
    results = []
    for page, slug in pages:
        print("page %02d %s ..." % (page, slug), flush=True)
        xt.post(("nav", page))
        time.sleep(0.4)
        prep = PREP.get(page)
        if prep is not None:
            xt.post(prep[0])
            time.sleep(prep[1])
        else:
            time.sleep(1.2)
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        image = _grab(hwnd)
        name = "xent-%02d-%s.png" % (page, slug)
        path = os.path.join(out_dir, name)
        image.save(path)
        results.append({"page": page, "slug": slug, "file": name,
                        "size": [image.size[0], image.size[1]],
                        "bytes": os.path.getsize(path)})
        print("  saved %s %s" % (name, image.size), flush=True)
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump({"created": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "title": record["title"], "pages": results}, fh,
                  ensure_ascii=False, indent=2)
    print("done: %d screenshots" % len(results), flush=True)
    user32.PostMessageW(hwnd, 0x0010, 0, 0)      # WM_CLOSE

    def force_exit():
        time.sleep(12.0)
        print("窗口未在 12s 内退出，强制结束进程", flush=True)
        os._exit(0)

    threading.Thread(target=force_exit, name="xent-force-exit", daemon=True).start()


def _parse_pages(text):
    if not text:
        return list(PAGES)
    wanted = set()
    for piece in str(text).replace(" ", ",").split(","):
        if not piece:
            continue
        wanted.add(int(piece))
    return [row for row in PAGES if row[0] in wanted]


def main(argv=None):
    parser = argparse.ArgumentParser(description="xenthon Fluent 截图")
    parser.add_argument("--out", default=os.path.join(ROOT, "xent-shots"))
    parser.add_argument("--pages", default="")
    args = parser.parse_args(argv)
    if os.name != "nt":
        print("xenthon 仅支持 Windows；当前平台无法截图")
        return 2
    pages = _parse_pages(args.pages)
    out_dir = os.path.abspath(args.out)
    os.makedirs(out_dir, exist_ok=True)

    sample = os.environ.get("OSESAMPLE", "")
    if not sample:
        candidate = os.path.join(ROOT, "sample-src", "samples", "os-easy")
        if os.path.isdir(candidate):
            sample = candidate
    voi_dir = os.environ.get("OSEASY_VOI_SAMPLE", "")
    if not voi_dir:
        candidate = os.path.join(ROOT, "sample-src", "samples", "VOI", "Platform", "client")
        if os.path.isdir(candidate):
            voi_dir = candidate
    if voi_dir and os.path.isdir(voi_dir):
        os.environ["OSEASY_VOI_DIR"] = voi_dir
        os.environ["OSEASY_VOI_OSINFO"] = _voi_fixture()
        print("VOI sample:", voi_dir, flush=True)
    if sample and os.path.isdir(sample):
        print("OsEasy sample:", sample, flush=True)

    from oseasy_toolkit.app.gui_xent import app as XAPP
    from oseasy_toolkit.app.gui_xent import xent
    from oseasy_toolkit.app.gui_xent.runtime import AppRuntime
    from oseasy_toolkit.app.gui.constants import TITLE

    xt = xent.get()
    state = XAPP.build_state(0)
    if sample and os.path.isdir(sample):
        from dataclasses import replace
        state = replace(state, patch=replace(state.patch, dirpath=sample))
    XAPP._runtime = AppRuntime()
    threading.Thread(target=XAPP._boot_post, name="xent-boot", daemon=True).start()
    threading.Thread(target=_driver, args=(xt, out_dir, pages),
                     name="xent-shots", daemon=True).start()
    try:
        code = xt.run(state, XAPP.update, XAPP.view, title=TITLE,
                      width=1360, height=860, theme=xt.Theme.SYSTEM,
                      backdrop=xt.Backdrop.MICA)
    finally:
        try:
            for module in (XAPP.ADVANCED, XAPP.UNLOCK, XAPP.STUDENT, XAPP.TEACHER,
                           XAPP.REMOTE, XAPP.ARP, XAPP.PATCH, XAPP.VOI,
                           XAPP.CAPTURE, XAPP.MOUNT, XAPP.OTHER):
                try:
                    module.shutdown()
                except Exception:          # noqa: BLE001
                    pass
        except Exception:          # noqa: BLE001
            pass
        XAPP._runtime.stop()
    return int(code or 0)


if __name__ == "__main__":
    sys.exit(main())
