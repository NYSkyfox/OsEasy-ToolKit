#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""页签动画帧率探针：仅测自绘主题（oseasy），Windows / Linux 均可运行。

在 Windows runner 上运行 `python scripts/ci/anim_probe.py --json-out anim-report.json`，
记录环境、Tk 定时器精度、悬停/切页/教师端自绘页签的逐帧间隔、切页重绘阻塞与
强制主线程阻塞（模拟慢机）下的表现；结果同时写入 JSON 与 Job Summary。
"""
from __future__ import annotations

import argparse
import ctypes
import json
import os
import platform
import statistics
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# 隔离偏好设置（默认主题为自绘）；必须在导入工具包模块之前设置
os.environ.setdefault("OSEASY_CACHE_DIR", tempfile.mkdtemp(prefix="oseasy_anim_"))


def _pct(values, p):
    if not values:
        return None
    if len(values) == 1:
        return round(float(values[0]), 2)
    k = (len(values) - 1) * p
    lo = int(k)
    hi = min(lo + 1, len(values) - 1)
    frac = k - lo
    return round(float(values[lo]) * (1.0 - frac) + float(values[hi]) * frac, 2)


def stats(values):
    vals = [float(v) for v in (values or []) if v is not None]
    if not vals:
        return {"count": 0}
    ordered = sorted(vals)
    return {
        "count": len(ordered),
        "min": round(ordered[0], 2),
        "mean": round(sum(ordered) / len(ordered), 2),
        "p50": _pct(ordered, 0.50),
        "p90": _pct(ordered, 0.90),
        "p95": _pct(ordered, 0.95),
        "max": round(ordered[-1], 2),
    }


def environment_info():
    info = {
        "platform": platform.platform(),
        "python": sys.version.split()[0],
        "cpu_count": os.cpu_count(),
        "processor": platform.processor(),
    }
    if sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
                info["cpu_name"] = str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
        except Exception:        # noqa: BLE001
            pass
        try:
            class _Mem(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            mem = _Mem()
            mem.dwLength = ctypes.sizeof(_Mem)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(mem))
            info["total_ram_gb"] = round(mem.ullTotalPhys / (1024.0 ** 3), 1)
        except Exception:        # noqa: BLE001
            pass
    return info


def pump(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.update()
        time.sleep(0.0005)


def pump_until(app, cond, timeout=1.5):
    end = time.perf_counter() + timeout
    while time.perf_counter() < end:
        app.update()
        try:
            if cond():
                return True
        except Exception:        # noqa: BLE001
            pass
        time.sleep(0.0005)
    app.update()
    try:
        return bool(cond())
    except Exception:        # noqa: BLE001
        return False


def busy_wait(seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        pass


def cadence(app, interval_ms, count):
    """测 Tk `after(interval_ms)` 的实际触发间隔（验证 Windows 定时器粒度）。"""
    stamps = []

    def tick(i):
        stamps.append(time.perf_counter())
        if i + 1 < count:
            try:
                app.after(interval_ms, lambda: tick(i + 1))
            except Exception:        # noqa: BLE001
                pass

    try:
        app.after(interval_ms, lambda: tick(0))
    except Exception:        # noqa: BLE001
        return {"requested_ms": interval_ms, "ticks": 0}
    deadline = time.perf_counter() + max(1.5, count * interval_ms / 1000.0 * 5)
    while len(stamps) < count and time.perf_counter() < deadline:
        app.update()
        time.sleep(0.0005)
    gaps = [(b - a) * 1000.0 for a, b in zip(stamps, stamps[1:])]
    return {"requested_ms": interval_ms, "ticks": len(stamps),
            "intervals_ms": stats(gaps)}


class FrameRecorder(object):
    """包裹 AnimatedBar._step，记录每一帧的时间戳与绘制工作量。"""

    def __init__(self):
        self.frames = []
        self._orig = None
        self._ta = None

    def install(self):
        import oseasy_toolkit.app.gui.theme.tab_anim as TA
        self._ta = TA
        self._orig = TA.AnimatedBar._step
        rec = self

        def step(bar):
            t0 = time.perf_counter()
            rec._orig(bar)
            work_ms = (time.perf_counter() - t0) * 1000.0
            rec.frames.append({
                "t": time.perf_counter(),
                "work_ms": work_ms,
                "x": round(bar.x, 2),
                "w": round(bar.width, 2),
                "visible": bool(bar.visible),
                "color": bar.color,
            })

        TA.AnimatedBar._step = step

    def restore(self):
        if self._ta is not None and self._orig is not None:
            self._ta.AnimatedBar._step = self._orig

    def clear(self):
        self.frames = []


def summarize_action(rec, t0, trigger_ms, ok, final_checks=None):
    frames = [f for f in rec.frames]
    gaps = [(b["t"] - a["t"]) * 1000.0
            for a, b in zip(frames, frames[1:])]
    out = {
        "completed": bool(ok),
        "trigger_ms": round(trigger_ms, 2),
        "frames": len(frames),
        "first_frame_delay_ms": round((frames[0]["t"] - t0) * 1000.0, 2) if frames else None,
        "total_ms": round((frames[-1]["t"] - t0) * 1000.0, 2) if frames else None,
        "intervals_ms": stats(gaps),
        "intervals_raw_ms": [round(g, 2) for g in gaps],
        "frame_work_ms": stats([f["work_ms"] for f in frames]),
    }
    if final_checks:
        out.update(final_checks)
    return out


def probe_main_notebook(app, rec, report):
    from oseasy_toolkit.app.gui.constants import TAB_SPECS
    anim = getattr(app.nb, "_tab_underline", None)
    if anim is None:
        report["error"] = "主 Notebook 没有挂载页签下划线动画"
        return None
    pump_until(app, lambda: anim._active._job is None
               and anim._hoverbar._job is None
               and getattr(anim, "_slide_job", None) is None, 1.2)
    anim.set_hover(None)
    pump_until(app, lambda: anim._active._job is None
               and anim._hoverbar._job is None, 1.0)
    pump(app, 0.12)
    cur = anim._current
    if cur is None or cur not in anim._rects:
        report["error"] = "动画器没有页签矩形：%r" % (cur,)
        return None
    rect = anim._rects[cur]
    idle_w = max(4.0, rect[2] * anim.idle_scale)
    out = {"current_index": cur, "tab_width": rect[2],
           "idle_width": round(idle_w, 2)}

    # 1) 悬停选中页签：展开到整格
    rec.clear()
    t0 = time.perf_counter()
    anim.set_hover(cur)
    t1 = time.perf_counter()
    ok = pump_until(app, lambda: anim._active._job is None, 1.0)
    out["hover_selected"] = summarize_action(
        rec, t0, (t1 - t0) * 1000.0, ok,
        {"final_width": round(anim._active.width, 2),
         "target_width": float(rect[2]),
         "width_ok": abs(anim._active.width - rect[2]) <= 2.0})
    pump(app, 0.08)

    # 2) 移开：收缩回居中短条
    rec.clear()
    t0 = time.perf_counter()
    anim.set_hover(None)
    t1 = time.perf_counter()
    ok = pump_until(app, lambda: anim._active._job is None, 1.0)
    out["leave_selected"] = summarize_action(
        rec, t0, (t1 - t0) * 1000.0, ok,
        {"final_width": round(anim._active.width, 2),
         "target_width": round(idle_w, 2),
         "width_ok": abs(anim._active.width - idle_w) <= 2.0})
    pump(app, 0.08)

    # 3) 悬停未选中页签：灰色下划线展开
    others = [i for i in anim._rects if i != cur]
    other = others[0] if others else None
    if other is not None:
        target_w = float(anim._rects[other][2])
        rec.clear()
        t0 = time.perf_counter()
        anim.set_hover(other)
        t1 = time.perf_counter()
        ok = pump_until(app, lambda: anim._hoverbar._job is None, 1.0)
        out["hover_unselected"] = summarize_action(
            rec, t0, (t1 - t0) * 1000.0, ok,
            {"visible": bool(anim._hoverbar.visible),
             "final_width": round(anim._hoverbar.width, 2),
             "target_width": round(target_w, 2),
             "width_ok": abs(anim._hoverbar.width - target_w) <= 2.0})
        rec.clear()
        t0 = time.perf_counter()
        anim.set_hover(None)
        t1 = time.perf_counter()
        ok = pump_until(app, lambda: anim._hoverbar._job is None, 1.0)
        out["leave_unselected"] = summarize_action(
            rec, t0, (t1 - t0) * 1000.0, ok,
            {"visible": bool(anim._hoverbar.visible)})
        pump(app, 0.08)

    # 4.0) 拆分基线：只 tkraise 页面（不切 ttk 页签、不触发事件）
    cur_idx = app.nb.index("current")
    other_idx = next((i for i in range(len(app.nb._entries)) if i != cur_idx), None)
    if other_idx is not None:
        cur_page = app.nb._entries[cur_idx]["page"]
        other_page = app.nb._entries[other_idx]["page"]
        pump(app, 0.15)
        rec.clear()
        t0 = time.perf_counter()
        other_page.tkraise()
        app.update()
        t1 = time.perf_counter()
        pump(app, 0.08)
        t2 = time.perf_counter()
        cur_page.tkraise()
        app.update()
        t3 = time.perf_counter()
        pump(app, 0.08)
        out["pure_page_raise"] = {
            "other_index": other_idx,
            "raise_update_ms": round((t1 - t0) * 1000.0, 2),
            "restore_update_ms": round((t3 - t2) * 1000.0, 2),
        }

    # 4) 切页滑动：真实页面重绘 + 延后启动动画
    slides = []
    targets = [i for i in (2, 4, 0, 8, 1) if i < len(app.nb._entries)]
    for target in targets:
        pump(app, 0.25)
        pump_until(app, lambda: anim._active._job is None
                   and anim._hoverbar._job is None
                   and getattr(anim, "_slide_job", None) is None, 1.0)
        rec.clear()
        t0 = time.perf_counter()
        app.nb.select(target)
        t1 = time.perf_counter()
        app.update()
        t2 = time.perf_counter()
        ok = pump_until(
            app,
            lambda: anim._active._job is None
            and getattr(anim, "_slide_job", None) is None, 1.2)
        geom = anim._abs_geom(target, anim._hover == target)
        checks = {
            "target": target,
            "current_index": anim._current,
            "select_ms": round((t1 - t0) * 1000.0, 2),
            "first_update_ms": round((t2 - t1) * 1000.0, 2),
            "final_x": round(anim._active.x, 2) if anim._active else None,
            "target_x": round(geom[0], 2) if geom else None,
            "final_width": round(anim._active.width, 2) if anim._active else None,
            "target_width": round(geom[2], 2) if geom else None,
            "position_ok": bool(geom and abs(anim._active.x - geom[0]) <= 2.0
                                 and abs(anim._active.width - geom[2]) <= 2.0),
        }
        slides.append(summarize_action(rec, t0, (t1 - t0) * 1000.0, ok, checks))
    out["page_switch_slides"] = slides

    # 5) 模拟慢机：切页后主线程被占 90ms（例如低配机页面重绘更慢）
    if len(app.nb._entries) > 5:
        pump(app, 0.25)
        pump_until(app, lambda: anim._active._job is None
                   and getattr(anim, "_slide_job", None) is None, 1.0)
        target = 5 if len(app.nb._entries) > 5 else 0
        block_ms = 90.0
        rec.clear()
        t0 = time.perf_counter()
        app.nb.select(target)
        t1 = time.perf_counter()
        busy_wait(block_ms / 1000.0)
        t2 = time.perf_counter()
        ok = pump_until(
            app,
            lambda: anim._active._job is None
            and getattr(anim, "_slide_job", None) is None, 1.5)
        geom = anim._abs_geom(target, anim._hover == target)
        out["slow_machine_sim"] = summarize_action(
            rec, t0, (t1 - t0) * 1000.0, ok,
            {"blocked_ms": round((t2 - t1) * 1000.0, 2),
             "target": target,
             "position_ok": bool(geom and abs(anim._active.x - geom[0]) <= 2.0
                                  and abs(anim._active.width - geom[2]) <= 2.0)})

    # 6) 快速连续切页：最终停在最后一个目标
    if len(app.nb._entries) > 6:
        pump(app, 0.25)
        pump_until(app, lambda: anim._active._job is None
                   and getattr(anim, "_slide_job", None) is None, 1.0)
        seq = [4, 2, 6, 3]
        rec.clear()
        t0 = time.perf_counter()
        for target in seq:
            app.nb.select(target)
        t1 = time.perf_counter()
        ok = pump_until(
            app,
            lambda: anim._active._job is None
            and getattr(anim, "_slide_job", None) is None, 1.5)
        pump(app, 0.06)
        geom = anim._abs_geom(seq[-1], anim._hover == seq[-1])
        out["rapid_switch"] = summarize_action(
            rec, t0, (t1 - t0) * 1000.0, ok,
            {"sequence": seq,
             "final_current": anim._current,
             "position_ok": bool(geom and anim._current == seq[-1]
                                  and abs(anim._active.x - geom[0]) <= 2.0
                                  and abs(anim._active.width - geom[2]) <= 2.0)})
    return out


def probe_teacher_tabs(app, rec, report):
    teacher = app.teacher if app.built_page("teacher") is not None else None
    if teacher is None:
        report["error"] = "伪教师端页面未构建，无法测 ThemeTabs"
        return None
    app.nb.select(teacher)
    pump(app, 0.35)
    tb = teacher.nb
    pages = tb.pages()
    if len(pages) < 2:
        report["error"] = "教师端页签不足"
        return None
    tb._set_hover_page(None)
    pump_until(app, lambda: tb._active_bar._job is None
               and tb._hover_bar._job is None, 1.0)
    pump(app, 0.12)
    out = {"tab_count": len(pages)}

    # 切到第 2 个页签：自绘滑动 + 页面 raise
    rec.clear()
    t0 = time.perf_counter()
    tb.select(pages[1])
    t1 = time.perf_counter()
    app.update()
    t2 = time.perf_counter()
    ok = pump_until(app, lambda: tb._active_bar._job is None, 1.0)
    geom = tb._entry_geom(tb.entry_of(pages[1]), False)
    out["select_tab"] = summarize_action(
        rec, t0, (t1 - t0) * 1000.0, ok,
        {"select_ms": round((t1 - t0) * 1000.0, 2),
         "first_update_ms": round((t2 - t1) * 1000.0, 2),
         "final_x": round(tb._active_bar.x, 2),
         "target_x": round(geom[0], 2) if geom else None,
         "final_width": round(tb._active_bar.width, 2),
         "target_width": round(geom[2], 2) if geom else None,
         "position_ok": bool(geom
                             and abs(tb._active_bar.x - geom[0]) <= 2.0
                             and abs(tb._active_bar.width - geom[2]) <= 2.0)})
    pump(app, 0.08)

    # 悬停选中页签：展开整格
    box1 = tb.entry_of(pages[1])["box"]
    rec.clear()
    t0 = time.perf_counter()
    tb._set_hover_page(pages[1])
    t1 = time.perf_counter()
    ok = pump_until(app, lambda: tb._active_bar._job is None, 1.0)
    out["hover_selected"] = summarize_action(
        rec, t0, (t1 - t0) * 1000.0, ok,
        {"final_width": round(tb._active_bar.width, 2),
         "target_width": box1.winfo_width(),
         "width_ok": abs(tb._active_bar.width - box1.winfo_width()) <= 2.0})
    pump(app, 0.08)

    # 悬停未选中页签：灰色下划线
    box0 = tb.entry_of(pages[0])["box"]
    rec.clear()
    t0 = time.perf_counter()
    tb._set_hover_page(pages[0])
    t1 = time.perf_counter()
    ok = pump_until(app, lambda: tb._hover_bar._job is None, 1.0)
    out["hover_unselected"] = summarize_action(
        rec, t0, (t1 - t0) * 1000.0, ok,
        {"visible": bool(tb._hover_bar.visible),
         "final_width": round(tb._hover_bar.width, 2),
         "target_width": box0.winfo_width(),
         "width_ok": abs(tb._hover_bar.width - box0.winfo_width()) <= 2.0})
    tb._set_hover_page(None)
    pump_until(app, lambda: tb._hover_bar._job is None, 0.6)
    return out


def build_summary(report):
    lines = []
    env = report.get("environment", {})
    lines.append("## Windows 自绘主题动画探针" if sys.platform == "win32" else "## 自绘主题动画探针")
    lines.append("")
    lines.append("- 系统：`%s`  Python：`%s`" % (env.get("platform"), env.get("python")))
    lines.append("- CPU：`%s`（逻辑核心 %s）  内存：%s GB"
                 % (env.get("cpu_name") or env.get("processor"),
                    env.get("cpu_count"), env.get("total_ram_gb", "?")))
    tk = report.get("tk", {})
    lines.append("- Tk：`%s`" % tk.get("patchlevel"))
    app_info = report.get("app", {})
    lines.append("- 主题：`%s`  窗口 viewable：`%s`  屏幕：`%s`"
                 % (app_info.get("theme_mode"), app_info.get("window_viewable"),
                    app_info.get("screen")))
    lines.append("- 注意：GitHub runner 配置很高，下面的绝对毫秒数只能作为结论下限，"
                 "不能等同于普通低配 Windows 电脑的体验。")
    lines.append("")
    timer = report.get("timer", {})
    lines.append("### Tk 定时器精度（after 实测）")
    lines.append("| 场景 | 请求间隔 | ticks | 实测 p50 | p95 | max |")
    lines.append("|---|---|---|---|---|---|")
    for label, key in (("timeBeginPeriod前", "before"), ("timeBeginPeriod后", "after")):
        block = timer.get(key) or {}
        for name in ("after1", "after10"):
            item = block.get(name) or {}
            s = item.get("intervals_ms") or {}
            lines.append("| %s %s | %s | %s | %s | %s | %s |"
                         % (label, name, item.get("requested_ms"), item.get("ticks"),
                            s.get("p50"), s.get("p95"), s.get("max")))
    lines.append("")
    main = report.get("main_notebook") or {}
    lines.append("### 主 Notebook（自绘页签条 + 常驻页面栈）")
    lines.append("| 项目 | 帧数 | 首帧延迟ms | 帧间隔 p50 | p95 | max | 单帧工作 max | 完成 |")
    lines.append("|---|---|---|---|---|---|---|---|")
    for label, key in (("悬停选中", "hover_selected"),
                       ("移开选中", "leave_selected"),
                       ("悬停未选中", "hover_unselected"),
                       ("移开未选中", "leave_unselected")):
        item = main.get(key) or {}
        iv = item.get("intervals_ms") or {}
        fw = item.get("frame_work_ms") or {}
        lines.append("| %s | %s | %s | %s | %s | %s | %s | %s |"
                     % (label, item.get("frames"), item.get("first_frame_delay_ms"),
                        iv.get("p50"), iv.get("p95"), iv.get("max"),
                        fw.get("max"), item.get("completed")))
    slides = main.get("page_switch_slides") or []
    if slides:
        lines.append("")
        lines.append("| 切页目标 | select ms | 首次 update ms | 首帧延迟 ms | 帧数 | 帧间隔 p50 | p95 | max | 位置正确 |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for item in slides:
            iv = item.get("intervals_ms") or {}
            lines.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |"
                         % (item.get("target"), item.get("select_ms"),
                            item.get("first_update_ms"), item.get("first_frame_delay_ms"),
                            item.get("frames"), iv.get("p50"), iv.get("p95"),
                            iv.get("max"), item.get("position_ok")))
    pure = main.get("pure_page_raise") or {}
    if pure:
        lines.append("")
        lines.append("- 拆分基线（只 tkraise 页面，不切页签不触发事件）：raise+update %s ms，还原 %s ms"
                     % (pure.get("raise_update_ms"), pure.get("restore_update_ms")))
    slow = main.get("slow_machine_sim") or {}
    if slow:
        iv = slow.get("intervals_ms") or {}
        lines.append("")
        lines.append("- 慢机模拟（切页后主线程忙等 %s ms）：帧数 %s，首帧延迟 %s ms，帧间隔 p50 %s / p95 %s / max %s，位置正确 %s"
                     % (slow.get("blocked_ms"), slow.get("frames"),
                        slow.get("first_frame_delay_ms"), iv.get("p50"),
                        iv.get("p95"), iv.get("max"), slow.get("position_ok")))
    rapid = main.get("rapid_switch") or {}
    if rapid:
        lines.append("- 快速连续切页：最终序号 %s，帧数 %s，位置正确 %s"
                     % (rapid.get("final_current"), rapid.get("frames"),
                        rapid.get("position_ok")))
    teacher = report.get("teacher_tabs") or {}
    if teacher:
        lines.append("")
        lines.append("### 伪教师端 ThemeTabs（自绘 header）")
        lines.append("| 项目 | 帧数 | 首帧延迟ms | 帧间隔 p50 | p95 | max | 完成/宽度 |")
        lines.append("|---|---|---|---|---|---|---|")
        for label, key, flag in (("切换页签", "select_tab", "position_ok"),
                                 ("悬停选中", "hover_selected", "width_ok"),
                                 ("悬停未选中", "hover_unselected", "width_ok")):
            item = teacher.get(key) or {}
            iv = item.get("intervals_ms") or {}
            lines.append("| %s | %s | %s | %s | %s | %s | %s |"
                         % (label, item.get("frames"), item.get("first_frame_delay_ms"),
                            iv.get("p50"), iv.get("p95"), iv.get("max"),
                            item.get(flag, item.get("completed"))))
    checks = report.get("checks") or {}
    lines.append("")
    lines.append("### 判定")
    lines.append("- 正确性：`%s`" % ("PASS" if checks.get("correctness") else "FAIL"))
    warnings = report.get("warnings") or []
    if warnings:
        lines.append("- 提示：" + "；".join(warnings))
    if report.get("error"):
        lines.append("- 错误：`%s`" % report["error"])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json-out", default="anim-report.json")
    parser.add_argument("--summary-out", default="anim-summary.md")
    args = parser.parse_args(argv)

    report = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "environment": environment_info()}
    import tkinter as tk
    from oseasy_toolkit.app.gui.app import ToolKitApp
    from oseasy_toolkit.app.gui.constants import TAB_SPECS
    from oseasy_toolkit.app.gui import style as _theme
    from oseasy_toolkit.app.gui.theme import tab_anim as TA

    rec = FrameRecorder()
    app = None
    try:
        app = ToolKitApp()
        report["tk"] = {"version": tk.TkVersion,
                        "patchlevel": str(app.tk.call("info", "patchlevel"))}
        app.home.refresh = lambda *a, **k: None
        if getattr(app, "theme_mode", None) != _theme.MODE_CUSTOM:
            app.set_theme(_theme.MODE_CUSTOM)
        pump(app, 0.3)
        report["app"] = {
            "theme_mode": getattr(app, "theme_mode", None),
            "theme_use": str(app.style.theme_use()),
            "window_viewable": bool(app.winfo_viewable()),
            "window_mapped": bool(app.winfo_ismapped()),
            "screen": [app.winfo_screenwidth(), app.winfo_screenheight()],
            "geometry": app.geometry(),
        }

        # 先测定时器基线，再让动画器的 _raise_timer_resolution 生效后复测
        timer = {"before": {"after1": cadence(app, 1, 25),
                             "after10": cadence(app, 10, 15)}}
        TA._raise_timer_resolution()
        timer["after"] = {"after1": cadence(app, 1, 25),
                           "after10": cadence(app, 10, 15)}
        report["timer"] = timer

        built = []
        build_errors = {}
        for attr, _cls, _title in TAB_SPECS:
            try:
                app.materialize(attr)
                built.append(attr)
            except Exception as exc:        # noqa: BLE001
                build_errors[attr] = repr(exc)
        pump(app, 0.35)
        report["build"] = {"pages": built, "errors": build_errors}

        rec.install()
        report["main_notebook"] = probe_main_notebook(app, rec, report)
        report["teacher_tabs"] = probe_teacher_tabs(app, rec, report)

        # 正确性判定（timing 只做提示，不作为硬失败：runner 高配不代表低配机）
        ok = True
        main_info = report.get("main_notebook") or {}
        if report.get("error"):
            ok = False
        if not main_info:
            ok = False
        else:
            for key in ("hover_selected", "leave_selected", "hover_unselected",
                        "leave_unselected"):
                item = main_info.get(key)
                if item is None:
                    continue
                if not item.get("completed") or item.get("frames", 0) < 2:
                    ok = False
                if key in ("hover_selected", "leave_selected") and not item.get("width_ok"):
                    ok = False
                if key == "hover_unselected" and not item.get("width_ok"):
                    ok = False
            slides = main_info.get("page_switch_slides") or []
            if not slides:
                ok = False
            for item in slides:
                if not item.get("completed") or not item.get("position_ok"):
                    ok = False
            slow = main_info.get("slow_machine_sim") or {}
            if slow and not (slow.get("completed") and slow.get("position_ok")):
                ok = False
            rapid = main_info.get("rapid_switch") or {}
            if rapid and not (rapid.get("completed") and rapid.get("position_ok")):
                ok = False
        teacher_info = report.get("teacher_tabs") or {}
        if not teacher_info or report.get("error"):
            ok = False
        else:
            for key, flag in (("select_tab", "position_ok"),
                              ("hover_selected", "width_ok"),
                              ("hover_unselected", "width_ok")):
                item = teacher_info.get(key) or {}
                if not item.get("completed") or not item.get(flag):
                    ok = False
        if report.get("app", {}).get("theme_mode") != _theme.MODE_CUSTOM:
            ok = False
        report["checks"] = {"correctness": bool(ok)}

        warnings = []
        if report.get("app", {}).get("theme_use") != "oseasy":
            warnings.append("当前 ttk 主题不是 oseasy")
        if not report.get("app", {}).get("window_viewable"):
            warnings.append("窗口不可见（可能没有交互桌面），页面重绘耗时会偏小")
        for item in (main_info.get("page_switch_slides") or []):
            iv = item.get("intervals_ms") or {}
            if (iv.get("p50") or 0) > 25 or (iv.get("p95") or 0) > 45 or (iv.get("max") or 0) > 150:
                warnings.append("切页 %s 帧间隔偏大：p50=%s p95=%s max=%s"
                                % (item.get("target"), iv.get("p50"), iv.get("p95"), iv.get("max")))
        if built == []:
            warnings.append("没有任何页面构建成功")
        if build_errors:
            warnings.append("部分页面构建失败：%s" % ", ".join(sorted(build_errors)))
        report["warnings"] = warnings

        summary = build_summary(report)
        print(summary)
        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=2)
        if args.summary_out:
            with open(args.summary_out, "w", encoding="utf-8") as handle:
                handle.write(summary)
        return 0 if ok else 1
    except Exception as exc:        # noqa: BLE001
        import traceback
        traceback.print_exc()
        report["error"] = repr(exc)
        report["checks"] = {"correctness": False}
        report["warnings"] = report.get("warnings", []) + ["探针异常退出"]
        try:
            summary = build_summary(report)
            print(summary)
            if args.json_out:
                with open(args.json_out, "w", encoding="utf-8") as handle:
                    json.dump(report, handle, ensure_ascii=False, indent=2)
            if args.summary_out:
                with open(args.summary_out, "w", encoding="utf-8") as handle:
                    handle.write(summary)
        except Exception:        # noqa: BLE001
            pass
        return 1
    finally:
        rec.restore()
        if app is not None:
            try:
                app.destroy()
            except Exception:        # noqa: BLE001
                pass


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
