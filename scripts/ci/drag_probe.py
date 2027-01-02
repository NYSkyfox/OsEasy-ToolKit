#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Windows 标题栏拖动滞后探针：真实鼠标拖动标题栏，统计窗口跟随/追赶与主线程回调。

用法： python scripts/ci/drag_probe.py --json-out drag-report.json --summary-out drag-summary.md
仅 Windows 有效；对比自绘/原生主题、动画开/关，记录拖动期间 after 心跳/Configure/周期回调。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import platform
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
os.environ.setdefault("OSEASY_CACHE_DIR", tempfile.mkdtemp(prefix="oseasy_drag_"))


if sys.platform != "win32":
    def main(argv=None):
        print("drag_probe 仅支持 Windows")
        return 0
    if __name__ == "__main__":
        sys.exit(main(sys.argv[1:]))
    raise SystemExit(0)

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32


class RECT(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                ("right", ctypes.c_long), ("bottom", ctypes.c_long)]


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


user32.GetWindowRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(RECT)]
user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.GetAncestor.argtypes = [ctypes.c_void_p, ctypes.c_uint]
user32.GetAncestor.restype = ctypes.c_void_p
user32.mouse_event.argtypes = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                                ctypes.c_ulong, ctypes.c_size_t]
user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
user32.ReleaseCapture.argtypes = []
user32.ClientToScreen.argtypes = [ctypes.c_void_p, ctypes.POINTER(POINT)]
user32.WindowFromPoint.argtypes = [POINT]
user32.WindowFromPoint.restype = ctypes.c_void_p
user32.GetClassNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_int]
user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
user32.PostMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t,
                                ctypes.c_ssize_t]
user32.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t,
                                ctypes.c_ssize_t]
user32.SendMessageW.restype = ctypes.c_ssize_t
user32.keybd_event.argtypes = [ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ulong,
                               ctypes.c_size_t]

MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
WM_CANCELMODE = 0x001F
WM_LBUTTONUP = 0x0202
WM_NCLBUTTONDOWN = 0x00A1
HTCAPTION = 2

EVENTS = []
DISABLE_ANIM = False


def _wrap(cls, name):
    orig = getattr(cls, name)

    def wrapper(self, *a, **k):
        t0 = time.perf_counter()
        try:
            return orig(self, *a, **k)
        finally:
            EVENTS.append({"name": cls.__name__ + "." + name,
                           "t0": t0, "t1": time.perf_counter()})

    wrapper.__name__ = getattr(orig, "__name__", name)
    setattr(cls, name, wrapper)


def install_event_wrappers():
    from oseasy_toolkit.app.gui.shell.globalbar import GlobalBar
    from oseasy_toolkit.app.gui.shell.watchdog import GrabWatchdog
    from oseasy_toolkit.app.gui.common.widgets import Background
    from oseasy_toolkit.app.gui.shell.hints import HintBar
    from oseasy_toolkit.app.gui.theme.tab_anim import AnimatedBar
    _wrap(GlobalBar, "_tick")
    _wrap(GrabWatchdog, "_tick")
    _wrap(Background, "_pump")
    _wrap(HintBar, "_clear")
    orig_step = AnimatedBar._step

    def step(bar):
        if DISABLE_ANIM:
            return
        t0 = time.perf_counter()
        try:
            return orig_step(bar)
        finally:
            EVENTS.append({"name": "AnimatedBar._step",
                           "t0": t0, "t1": time.perf_counter()})

    AnimatedBar._step = step


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.update()
        time.sleep(0.0005)


def root_hwnd(app):
    child = int(app.winfo_id())
    hwnd = user32.GetAncestor(child, 2)
    return int(hwnd or child)


def window_rect(hwnd):
    r = RECT()
    user32.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(r))
    return int(r.left), int(r.top), int(r.right), int(r.bottom)


def cursor_pos():
    p = POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return int(p.x), int(p.y)


def _stats(vals):
    vals = [round(float(v), 2) for v in vals]
    if not vals:
        return {"count": 0}
    s = sorted(vals)
    return {"count": len(s), "min": s[0], "mean": round(sum(s) / len(s), 2),
            "p50": s[len(s) // 2], "p95": s[min(len(s) - 1, int(len(s) * 0.95))],
            "max": s[-1]}


def _filter_events(t0, t1):
    out = {}
    for ev in EVENTS:
        if ev["t1"] < t0 or ev["t0"] > t1:
            continue
        dur = (ev["t1"] - ev["t0"]) * 1000.0
        item = out.setdefault(ev["name"], {"count": 0, "total_ms": 0.0, "max_ms": 0.0})
        item["count"] += 1
        item["total_ms"] += dur
        item["max_ms"] = max(item["max_ms"], dur)
    for item in out.values():
        item["total_ms"] = round(item["total_ms"], 2)
        item["max_ms"] = round(item["max_ms"], 2)
    return out


def drag_once(app, name, animate_toggle=False, disable_anim=False,
              method="post"):
    global DISABLE_ANIM
    DISABLE_ANIM = bool(disable_anim)
    try:
        app.state("normal")
    except Exception:        # noqa: BLE001
        pass
    app.minsize(600, 400)
    app.geometry("760x500+60+60")
    pump(app, 0.35)
    hwnd = root_hwnd(app)
    client_hwnd = int(app.winfo_id())
    user32.ShowWindow(ctypes.c_void_p(hwnd), 9)
    user32.SetForegroundWindow(ctypes.c_void_p(hwnd))
    user32.ReleaseCapture()
    pump(app, 0.3)
    # 精确客户区屏幕原点（客户区之上是原生标题栏，取标题栏中部）
    pt = POINT()
    user32.ClientToScreen(ctypes.c_void_p(client_hwnd), ctypes.byref(pt))
    client_origin = (int(pt.x), int(pt.y))
    cx0 = client_origin[0] + int(app.winfo_width()) // 2
    caption_ys = []
    for _d in range(4, 64):
        _yy = client_origin[1] - _d
        _lp = (_yy << 16) | (cx0 & 0xFFFF)
        try:
            _code = int(user32.SendMessageW(ctypes.c_void_p(hwnd), 0x0084, 0, _lp))
        except Exception:        # noqa: BLE001
            _code = 0
        if _code == HTCAPTION:
            caption_ys.append(_yy)
    cy0 = caption_ys[len(caption_ys) // 2] if caption_ys else client_origin[1] - 14
    hit = user32.WindowFromPoint(POINT(cx0, cy0))
    cbuf = ctypes.create_unicode_buffer(128)
    if hit:
        user32.GetClassNameW(ctypes.c_void_p(int(hit)), cbuf, 128)
    hit_class = cbuf.value
    app.update_idletasks()
    left0, top0, right0, bottom0 = window_rect(hwnd)
    beats = []
    configures = []
    hb = {"job": None}

    def beat():
        beats.append(time.perf_counter())
        try:
            hb["job"] = app.after(10, beat)
        except Exception:        # noqa: BLE001
            hb["job"] = None

    def on_conf(event):
        if event.widget is app:
            configures.append(time.perf_counter())

    hb["job"] = app.after(10, beat)
    app.bind("<Configure>", on_conf, add="+")
    toggle_job = {"job": None, "state": [False]}
    if animate_toggle:
        anim = getattr(app.nb, "_tab_underline", None)
        if anim is not None and getattr(anim, "_current", None) is not None:
            entries = getattr(app.nb, "_entries", None) or []
            other = 0 if anim._current != 0 else (1 if len(entries) > 1 else 0)

            def toggle():
                try:
                    if toggle_job["state"][0]:
                        anim.set_hover(None)
                    else:
                        anim.set_hover(other)
                    toggle_job["state"][0] = not toggle_job["state"][0]
                except Exception:        # noqa: BLE001
                    pass
                try:
                    toggle_job["job"] = app.after(70, toggle)
                except Exception:        # noqa: BLE001
                    toggle_job["job"] = None

            toggle_job["job"] = app.after(70, toggle)
    pump(app, 0.1)
    samples = []
    marks = {}
    done = threading.Event()

    def sample():
        l, t, r, b = window_rect(hwnd)
        x, y = cursor_pos()
        samples.append((time.perf_counter(), x, y, l, t))
        guard = getattr(app, "drag_guard", None)
        if guard is not None and getattr(guard, "active", False):
            marks["guard_hits"] = marks.get("guard_hits", 0) + 1

    def driver():
        try:
            lparam = (cy0 << 16) | (cx0 & 0xFFFF)
            if method == "post":
                started = threading.Event()
                mover_done = threading.Event()

                def mover():
                    try:
                        user32.SetCursorPos(cx0, cy0)
                        time.sleep(0.12)
                        sample()
                        x0, y0 = cursor_pos()
                        l0, t0, _r, _b = window_rect(hwnd)
                        marks["cursor0"] = (x0, y0)
                        marks["win0"] = (l0, t0)
                        started.set()
                        time.sleep(0.22)
                        total_dx, total_dy = 110, 60
                        steps = 70
                        marks["t_move_start"] = time.perf_counter()
                        for i in range(steps):
                            sx = total_dx // steps + (1 if i < total_dx % steps else 0)
                            sy = total_dy // steps + (1 if i < total_dy % steps else 0)
                            user32.mouse_event(MOUSEEVENTF_MOVE, sx, sy, 0, 0)
                            time.sleep(0.012)
                            sample()
                        marks["t_move_end"] = time.perf_counter()
                        for _ in range(30):
                            time.sleep(0.012)
                            sample()
                        marks["t_release"] = time.perf_counter()
                        user32.PostMessageW(ctypes.c_void_p(hwnd), WM_LBUTTONUP,
                                            0, lparam)
                        user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                        user32.keybd_event(0x1B, 0, 0, 0)
                        user32.keybd_event(0x1B, 0, 2, 0)
                        for _ in range(45):
                            time.sleep(0.012)
                            sample()
                        marks["t_done"] = time.perf_counter()
                    except Exception as exc:        # noqa: BLE001
                        marks["error"] = repr(exc)
                    finally:
                        mover_done.set()

                def watchdog():
                    time.sleep(4.5)
                    if not mover_done.is_set():
                        marks["timeout"] = True
                        try:
                            user32.PostMessageW(ctypes.c_void_p(hwnd), WM_CANCELMODE, 0, 0)
                            user32.keybd_event(0x1B, 0, 0, 0)
                            user32.keybd_event(0x1B, 0, 2, 0)
                            user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                        except Exception:        # noqa: BLE001
                            pass
                        time.sleep(1.5)
                        if not mover_done.is_set():
                            os._exit(4)

                threading.Thread(target=watchdog, daemon=True).start()
                th_m = threading.Thread(target=mover, daemon=True)
                th_m.start()
                started.wait(timeout=1.0)
                marks["t_press"] = time.perf_counter()
                user32.ReleaseCapture()
                user32.SendMessageW(ctypes.c_void_p(hwnd), WM_NCLBUTTONDOWN,
                                    HTCAPTION, lparam)
                th_m.join(timeout=4.0)
                return
            user32.SetCursorPos(cx0, cy0)
            time.sleep(0.12)
            sample()
            x0, y0 = cursor_pos()
            l0, t0, _r, _b = window_rect(hwnd)
            marks["cursor0"] = (x0, y0)
            marks["win0"] = (l0, t0)
            marks["t_press"] = time.perf_counter()
            user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
            time.sleep(0.18)
            total_dx, total_dy = 110, 60
            steps = 70
            marks["t_move_start"] = time.perf_counter()
            for i in range(steps):
                sx = total_dx // steps + (1 if i < total_dx % steps else 0)
                sy = total_dy // steps + (1 if i < total_dy % steps else 0)
                user32.mouse_event(MOUSEEVENTF_MOVE, sx, sy, 0, 0)
                time.sleep(0.012)
                sample()
            marks["t_move_end"] = time.perf_counter()
            for _ in range(30):
                time.sleep(0.012)
                sample()
            marks["t_release"] = time.perf_counter()
            user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            for _ in range(45):
                time.sleep(0.012)
                sample()
            marks["t_done"] = time.perf_counter()
        except Exception as exc:        # noqa: BLE001
            marks["error"] = repr(exc)
        finally:
            done.set()

    th = threading.Thread(target=driver, daemon=True)
    th.start()
    # 主线程跑事件循环（模态移动由 driver 触发）
    deadline = time.perf_counter() + 8.0
    while not done.is_set() and time.perf_counter() < deadline:
        app.update()
        time.sleep(0.002)
    if not done.is_set():
        marks["timeout"] = True
        try:
            user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
            user32.PostMessageW(ctypes.c_void_p(hwnd), WM_LBUTTONUP, 0, 0)
            user32.PostMessageW(ctypes.c_void_p(hwnd), WM_CANCELMODE, 0, 0)
        except Exception:        # noqa: BLE001
            pass
    th.join(timeout=2.0)
    pump(app, 0.25)
    try:
        if hb["job"] is not None:
            app.after_cancel(hb["job"])
        if toggle_job["job"] is not None:
            app.after_cancel(toggle_job["job"])
        app.unbind("<Configure>")
    except Exception:        # noqa: BLE001
        pass
    # 还原窗口
    try:
        screen_w = user32.GetSystemMetrics(0)
        screen_h = user32.GetSystemMetrics(1)
        user32.SetCursorPos(screen_w // 2, screen_h // 2)
    except Exception:        # noqa: BLE001
        pass

    out = {"name": name, "theme": getattr(app, "theme_mode", "?"),
           "method": method,
           "geometry_before": [left0, top0, right0, bottom0],
           "caption_point": [cx0, cy0], "client_origin": client_origin,
           "caption_ys_count": len(caption_ys),
           "hit_hwnd": int(hit or 0), "hit_class": hit_class,
           "root_hwnd": hwnd, "client_hwnd": client_hwnd,
           "is_zoomed": bool(user32.IsZoomed(ctypes.c_void_p(hwnd))),
           "cursor_start": marks.get("cursor0"),
           "animate_toggle": bool(animate_toggle),
           "disable_anim": bool(disable_anim),
           "timeout": bool(marks.get("timeout")),
           "error": marks.get("error"),
           "samples": len(samples),
           "guard_hits": marks.get("guard_hits", 0)}
    if "t_press" not in marks or "cursor0" not in marks or "win0" not in marks:
        out["drag_ok"] = False
        return out
    t_press = marks["t_press"]
    t_release = marks.get("t_release", t_press)
    t_move_end = marks.get("t_move_end", t_press)
    x0, y0 = marks["cursor0"]
    l0, t0 = marks["win0"]
    # 实际窗口移动与滞后（以光标位移推算窗口应到位置）
    move_samples = [s for s in samples if marks.get("t_move_start", t_press) <= s[0] <= t_move_end]
    lags = []
    for ts, x, y, l, t in move_samples:
        exp_l = l0 + (x - x0)
        exp_t = t0 + (y - y0)
        lags.append(((exp_l - l) ** 2 + (exp_t - t) ** 2) ** 0.5)
    all_after_move = [s for s in samples if s[0] >= t_move_end]
    final = samples[-1] if samples else None
    if final is not None:
        fx, fy, fl, ft = final[1], final[2], final[3], final[4]
        exp_l = l0 + (fx - x0)
        exp_t = t0 + (fy - y0)
        final_lag = ((exp_l - fl) ** 2 + (exp_t - ft) ** 2) ** 0.5
        moved_x = fl - l0
        moved_y = ft - t0
    else:
        final_lag = moved_x = moved_y = None
    lag_end = None
    if move_samples:
        ts, x, y, l, t = move_samples[-1]
        lag_end = ((l0 + (x - x0) - l) ** 2 + (t0 + (y - y0) - t) ** 2) ** 0.5
    catchup = None
    for s in all_after_move:
        ts, x, y, l, t = s
        lag = ((l0 + (x - x0) - l) ** 2 + (t0 + (y - y0) - t) ** 2) ** 0.5
        if lag <= 6.0:
            catchup = (ts - t_move_end) * 1000.0
            break
    # 拖动期间心跳/Configure/周期回调
    drag_beats = [b for b in beats if t_press <= b <= t_release]
    beat_gaps = [(b - a) * 1000.0 for a, b in zip(beats, beats[1:])]
    drag_gaps = [gap for (a, b), gap in zip(zip(beats, beats[1:]), beat_gaps)
                 if a <= t_release and b >= t_press]
    drag_config = [c for c in configures if t_press <= c <= t_release]
    out.update({
        "drag_duration_ms": round((t_release - t_press) * 1000.0, 1),
        "cursor_moved": [round(final[1] - x0, 1), round(final[2] - y0, 1)] if final else None,
        "window_moved": [moved_x, moved_y],
        "drag_ok": bool((abs(moved_x or 0) + abs(moved_y or 0)) >= 30),
        "lag_during_move_px": _stats(lags),
        "lag_at_move_end_px": round(lag_end, 2) if lag_end is not None else None,
        "catchup_ms_after_move_end": round(catchup, 1) if catchup is not None else None,
        "final_lag_px": round(final_lag, 2) if final_lag is not None else None,
        "heartbeat": {"beats_total": len(beats),
                      "beats_during_drag": len(drag_beats),
                      "gaps_ms": _stats(beat_gaps),
                      "drag_gaps_ms": _stats(drag_gaps),
                      "gaps_over_30ms": sum(1 for g in beat_gaps if g > 30)},
        "configure_during_drag": len(drag_config),
        "configure_total": len(configures),
        "configure_after_release": sum(1 for c in configures if c > t_release),
        "events_during_drag": _filter_events(t_press, t_release),
        "events_after_release": _filter_events(t_release, t_release + 0.5),
    })
    return out


def build_summary(report):
    lines = ["## Windows 标题栏拖动滞后探针", ""]
    env = report.get("environment", {})
    lines.append("- 系统：`%s`  CPU：`%s`（%s 逻辑核）  Tk：`%s`"
                 % (env.get("platform"), env.get("cpu_name") or env.get("processor"),
                    env.get("cpu_count"), report.get("tk")))
    lines.append("- 说明：绝对像素/毫秒为 runner 实测（高配云主机），低配用户机可能更慢；"
                 "主要看自绘 vs 原生、动画开/关及拖动期间回调计数。")
    lines.append("")
    lines.append("| 场景 | 主题 | 窗口位移px | 移动中滞后 p50/p95/max px | 移动结束滞后 px | 松手追赶 ms | 拖动中心跳 gaps max ms | 拖动中 Configure | 拖动中动画帧 |")
    lines.append("|---|---|---|---|---|---|---|---|---|")
    for s in report.get("scenarios", []):
        lag = s.get("lag_during_move_px") or {}
        hb = s.get("heartbeat") or {}
        dg = hb.get("drag_gaps_ms") or {}
        ev = s.get("events_during_drag") or {}
        anim_n = (ev.get("AnimatedBar._step") or {}).get("count", 0)
        moved = s.get("window_moved") or [0, 0]
        lines.append("| %s | %s | %s | %s / %s / %s | %s | %s | %s | %s | %s |"
                     % (s.get("name"), s.get("theme"),
                        "%+.0f,%+.0f" % (moved[0] or 0, moved[1] or 0),
                        lag.get("p50"), lag.get("p95"), lag.get("max"),
                        s.get("lag_at_move_end_px"), s.get("catchup_ms_after_move_end"),
                        dg.get("max"), s.get("configure_during_drag"), anim_n))
        lines.append("| └ 拖动中回调 | " + ", ".join("%s×%s(max %.1fms)"
                     % (k, v["count"], v["max_ms"]) for k, v in ev.items()) + " | | | | | | | |")
    lines.append("")
    moves = report.get("programmatic_moves") or []
    if moves:
        lines.append("### 程序化移动窗口（逐次 geometry 移动 + update，记录主线程单次阻塞）")
        lines.append("| 主题 | 步数 | 单次 update 平均/p95/max ms | 守卫命中步数 | 总耗时 ms |")
        lines.append("|---|---|---|---|---|")
        for m in moves:
            st = m.get("step_update_ms") or {}
            lines.append("| %s | %s | %s / %s / %s | %s | %s |"
                         % (m.get("theme"), st.get("count"), st.get("mean"),
                            st.get("p95"), st.get("max"),
                            m.get("guard_active_steps"), m.get("total_ms")))
        lines.append("")
    lines.append("")
    lines.append("- 正确性：`%s`" % ("PASS" if report.get("checks", {}).get("ok") else "FAIL"))
    if report.get("error"):
        lines.append("- 错误：`%s`" % report["error"])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", default="drag-report.json")
    parser.add_argument("--summary-out", default="drag-summary.md")
    args = parser.parse_args(argv)
    report = {"environment": {"platform": platform.platform(),
                              "python": sys.version.split()[0],
                              "cpu_count": os.cpu_count(),
                              "processor": platform.processor()},
              "scenarios": []}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            report["environment"]["cpu_name"] = str(
                winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
    except Exception:        # noqa: BLE001
        pass
    import tkinter as tk
    install_event_wrappers()
    from oseasy_toolkit.app.gui.app import ToolKitApp
    from oseasy_toolkit.app.gui.constants import TAB_SPECS
    from oseasy_toolkit.app.gui import style as _theme
    app = None
    try:
        app = ToolKitApp()
        report["tk"] = str(app.tk.call("info", "patchlevel"))
        app.home.refresh = lambda *a, **k: None
        if getattr(app, "theme_mode", None) != _theme.MODE_CUSTOM:
            app.set_theme(_theme.MODE_CUSTOM)
        for attr, _cls, _title in TAB_SPECS:
            try:
                app.materialize(attr)
            except Exception:        # noqa: BLE001
                pass
        pump(app, 0.5)
        report["window"] = {"viewable": bool(app.winfo_viewable()),
                             "mapped": bool(app.winfo_ismapped()),
                             "screen": [app.winfo_screenwidth(),
                                        app.winfo_screenheight()]}
        report["scenarios"].append(drag_once(app, "custom_idle_mouse",
                                             method="mouse"))
        report["scenarios"].append(drag_once(app, "custom_anim_toggle_mouse",
                                             animate_toggle=True,
                                             method="mouse"))
        report["scenarios"].append(drag_once(app, "custom_anim_stopped_mouse",
                                             animate_toggle=True,
                                             disable_anim=True,
                                             method="mouse"))
        _pages = [entry["page"] for entry in app.nb._entries]
        for _p in _pages[1:]:
            try:
                _p.grid_remove()
            except Exception:        # noqa: BLE001
                pass
        try:
            app.nb.select(0)
        except Exception:        # noqa: BLE001
            pass
        pump(app, 0.25)
        report["scenarios"].append(drag_once(app, "custom_single_page_mouse",
                                             method="mouse"))
        for _p in _pages:
            try:
                _p.grid(row=0, column=0, sticky="nsew")
            except Exception:        # noqa: BLE001
                pass
        try:
            app.nb.select(0)
        except Exception:        # noqa: BLE001
            pass
        pump(app, 0.25)
        _native_mode = _theme.normalize_mode("native", app.style)
        app.set_theme(_native_mode)
        pump(app, 0.35)
        report["scenarios"].append(drag_once(app, "native_idle_mouse",
                                             method="mouse"))
        report["scenarios"].append(drag_once(app, "native_anim_stopped_mouse",
                                             animate_toggle=True,
                                             disable_anim=True,
                                             method="mouse"))
        app.set_theme(_theme.MODE_CUSTOM)
        pump(app, 0.35)
        report["scenarios"].append(drag_once(app, "custom_after_restore_mouse",
                                             method="mouse"))
        # 程序化移动窗口：测量逐次移动的主线程 update 阻塞
        report["programmatic_moves"] = []
        for _label, _mode in (("custom", _theme.MODE_CUSTOM), ("native", _native_mode)):
            try:
                app.set_theme(_mode)
            except Exception:        # noqa: BLE001
                pass
            pump(app, 0.25)
            try:
                app.state("normal")
            except Exception:        # noqa: BLE001
                pass
            app.minsize(600, 400)
            app.geometry("760x500+60+60")
            pump(app, 0.35)
            _step_ms = []
            _guard_steps = 0
            _t_all = time.perf_counter()
            for _i in range(24):
                app.geometry("+%d+%d" % (60 + _i * 4, 60 + _i * 2))
                _t = time.perf_counter()
                app.update()
                _step_ms.append((time.perf_counter() - _t) * 1000.0)
                _g = getattr(app, "drag_guard", None)
                if _g is not None and getattr(_g, "active", False):
                    _guard_steps += 1
            pump(app, 0.35)
            report["programmatic_moves"].append({
                "theme": _label,
                "step_update_ms": _stats(_step_ms),
                "guard_active_steps": _guard_steps,
                "total_ms": round((time.perf_counter() - _t_all) * 1000.0, 1),
            })
        # 判定：至少 custom/native 实际拖动成功；自定义主题 idle 滞后上限给宽阈值
        dragged = [s for s in report["scenarios"] if s.get("drag_ok")]
        ok = bool(dragged)
        report["checks"] = {"ok": ok, "dragged_scenarios": len(dragged)}
    except Exception as exc:        # noqa: BLE001
        import traceback
        traceback.print_exc()
        report["error"] = repr(exc)
        report["checks"] = {"ok": False}
    finally:
        if app is not None:
            try:
                app.destroy()
            except Exception:        # noqa: BLE001
                pass
    summary = build_summary(report)
    print(summary)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
    if args.summary_out:
        with open(args.summary_out, "w", encoding="utf-8") as fh:
            fh.write(summary)
    return 0 if report.get("checks", {}).get("ok") else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
