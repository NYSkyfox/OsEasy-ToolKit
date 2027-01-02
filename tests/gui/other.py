# -*- coding: utf-8 -*-
"""其他页与审查回归：座位号→IP→推荐、广播画面直连（默认值/校验/起停）、本轮审查修复项。

从 tests/gui_smoke.py 拆出（1.28.2）：原来 19 个场景挤在一个 1690 行的 main() 里，
且共享一整套局部变量。按「连续的一段」拆开之后，单文件只装一个页面的断言；
顺序由 tests/gui_smoke.py 的 SCENES 决定，与拆分前完全一致。
"""
from __future__ import annotations

from __future__ import annotations
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
from tkinter import filedialog
from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.app.gui import cast_window as CASTWIN
from oseasy_toolkit.features.proto9003 import student as S
from oseasy_toolkit.features.screencast import player as PLAYER
from oseasy_toolkit.app.gui.pages.other import (SCHEME_DIRECT,
                                                   SCHEME_LABELS, SCHEME_TS)

from gui._util import (ROOT, SAMPLE, _labels_of, _tkmenu,  # noqa: F401
                       pump, pump_until)

def run(app):
    """见模块说明。"""
    # ---- 「其他」页：座位号 -> IP -> 推荐 + 命令预览（不真正改 IP）----
    _other = getattr(app, "other", None)
    assert _other is not None, "缺少「其他」页"
    _titles = [app.nb.tab(t, "text") for t in app.nb.tabs()]
    assert "屏幕广播 / 本机 IP" in _titles, _titles
    # 冒烟里没有真实网卡（Linux），直接指定名字；命令预览不依赖系统
    _other.v_adapter.set("以太网")
    _other.v_base.set("192.168.1")
    _other.v_seat.set("23")
    _other._apply_seat()
    pump(app, 0.1)
    assert _other.v_ip.get() == "192.168.1.23", _other.v_ip.get()
    assert _other.v_mask.get() == "255.255.255.0", _other.v_mask.get()
    assert _other.v_gateway.get() == "192.168.1.254", _other.v_gateway.get()
    assert _other.v_dns.get().startswith("192.168.1.254"), _other.v_dns.get()
    assert "子网掩码" in _other.lbl_plan.cget("text"), _other.lbl_plan.cget("text")
    _other.log.clear()
    _other._preview()
    pump(app, 0.1)
    _od = _other.log.dump()
    assert "netsh interface ipv4 set address" in _od, _od[-300:]
    # 非法座位号必须报错，不能默默算出个越界 IP
    _other.v_seat.set("999")
    _other._apply_seat()
    pump(app, 0.1)
    assert "座位号" in _other.log.dump(), _other.log.dump()[-200:]

    # ---- 「其他」页新增：广播画面直连（默认值/校验/起停）----
    assert hasattr(app.other, "v_cast_teacher"), "缺少广播画面直连区块"
    assert hasattr(app.other, "picker"), "缺少教师机 IP 选择控件"
    assert hasattr(app.other.picker, "btn_find"), "教师机控件缺少「自动获取」按钮"
    # 1.28.22：自动监听改成「勾上即开始收流」，默认不勾（避免启动就占端口）
    assert app.other.v_cast_auto.get() is False, "自动监听默认应不勾"
    assert hasattr(app.other, "v_cast_ffmpeg"), "缺少播放器路径输入"
    assert hasattr(app.other, "v_cast_kind"), "缺少画面方案单选"
    assert set(app.other.rb_cast_kind) == {PLAYER.KIND_FFMPEG, PLAYER.KIND_WINDOW,
                                          PLAYER.KIND_VLC}, app.other.rb_cast_kind
    for _rb in app.other.rb_cast_kind.values():
        assert _rb.winfo_class() == "TRadiobutton", _rb.winfo_class()
    assert app.other._cast_kind() == PLAYER.KIND_WINDOW, app.other._cast_kind()
    # 1.28.32：两层选择 —— 收流方案下拉（直连/TS），下面是三个画面样式单选
    assert hasattr(app.other, "cb_cast_scheme"), "缺少收流方案下拉"
    assert app.other._cast_scheme() == SCHEME_DIRECT, app.other._cast_scheme()
    assert app.other.v_cast_scheme.get() == SCHEME_LABELS[SCHEME_DIRECT]
    # 直连方案下 VLC 收不了裸流 stdin：那个单选必须是禁用的
    assert app.other.rb_cast_kind[PLAYER.KIND_VLC].instate(["disabled"]), "VLC 应被禁用"
    app.other.v_cast_scheme.set(SCHEME_LABELS[SCHEME_TS])
    app.other._cast_scheme_changed()
    assert not app.other.rb_cast_kind[PLAYER.KIND_VLC].instate(["disabled"]),         "切到现有方案后 VLC 应可用"
    app.other.v_cast_scheme.set(SCHEME_LABELS[SCHEME_DIRECT])
    app.other._cast_scheme_changed()
    assert app.other.rb_cast_kind[PLAYER.KIND_VLC].instate(["disabled"])
    assert app.other.v_cast_kind.get() == PLAYER.KIND_WINDOW, app.other.v_cast_kind.get()
    assert "自带窗口" in PLAYER.label_of(PLAYER.KIND_WINDOW)
    assert app.other.v_cast_udp.get() == "7778", app.other.v_cast_udp.get()
    assert app.other.v_cast_http.get() == "17778", app.other.v_cast_http.get()
    assert app.other.btn_cast_stop.instate(["disabled"]), "停止按钮初始应禁用"
    app.other.v_cast_teacher.set("")
    try:
        app.other._cast_options()
    except ValueError as _exc:
        assert "教师机 IP" in str(_exc), _exc
    else:
        raise AssertionError("空教师机 IP 未被拦")
    app.other.v_cast_teacher.set("192.168.1.200")
    _t, _g, _u, _h = app.other._cast_options()
    assert (_t, _g, _u, _h) == ("192.168.1.200", "229.1.1.200", 7778, 17778), (_t, _g, _u, _h)
    app.other.v_cast_http.set("7778")
    try:
        app.other._cast_options()
    except ValueError as _exc:
        assert "不能相同" in str(_exc), _exc
    else:
        raise AssertionError("端口相同未被拦")
    # 起流：Linux 上加入组播可能失败，但绑定与收流线程必须能起、能停
    app.other.v_cast_http.set("17798")
    app.other.v_cast_udp.set("17799")
    app.other.v_cast_scheme.set(SCHEME_LABELS[SCHEME_TS])
    app.other._cast_scheme_changed()
    app.other._cast_start()
    assert pump_until(app, lambda: app.other.cast is not None
                      and app.other.cast.running, timeout=8.0), "收流没起来"
    # 还没收到画面时是「等待画面」，有帧之后由 tick 改成「收流中」
    assert "live.ts" in app.other.v_cast_status.get(), app.other.v_cast_status.get()
    app.other._cast_stop()
    assert pump_until(app, lambda: app.other.cast is None, timeout=8.0), "收流没停下"
    assert not app.other.btn_cast_start.instate(["disabled"]), "开始按钮应恢复可用"
    app.other.v_cast_udp.set("7778")
    app.other.v_cast_http.set("17778")

    # 新方案（直连）：同一个端口也能起，但没有播放地址，状态写「直连」
    app.other.v_cast_scheme.set(SCHEME_LABELS[SCHEME_DIRECT])
    app.other._cast_scheme_changed()
    app.other.v_cast_udp.set("17797")
    app.other._cast_start()
    assert pump_until(app, lambda: app.other.cast is not None
                      and app.other.cast.running, timeout=8.0), "直连收流没起来"
    assert app.other.cast.url == "", app.other.cast.url
    assert "直连" in app.other.v_cast_status.get(), app.other.v_cast_status.get()
    app.other.log.clear()
    app.other._cast_copy()
    pump(app, 0.1)
    assert "没有播放地址" in app.other.log.dump(), app.other.log.dump()[-200:]
    app.other._cast_stop()
    assert pump_until(app, lambda: app.other.cast is None, timeout=8.0), "直连没停下"
    app.other.v_cast_udp.set("7778")

    # 状态卡片：tick 回调必须真的跑通（曾因缺 import time 静默抛 NameError）
    app.other._update_metrics({"frames": 3, "packets": 9, "lost": 0}, "未播放")
    assert "3 帧" in app.other.v_m_count.get(), app.other.v_m_count.get()
    assert "9 包" in app.other.v_m_count.get(), app.other.v_m_count.get()
    app.other._reset_metrics()
    assert app.other.v_m_count.get() == "累计：0 帧 / 0 包", app.other.v_m_count.get()

    # 自动监听：喂一帧真分片，必须自己把播放器拉起来（用 /bin/true 冒充 ffmpeg）
    _true = shutil.which("true")
    if _true:
        import struct as _struct
        app.other.v_cast_udp.set("17799")
        app.other.v_cast_http.set("17798")
        app.other.v_cast_auto.set(True)
        app.other.v_cast_scheme.set(SCHEME_LABELS[SCHEME_TS])
        app.other._cast_scheme_changed()
        # 这条覆盖「外部播放器」分支：切成 ffmpeg 档，用 /bin/true 冒充播放器
        app.other.v_cast_kind.set(PLAYER.KIND_FFMPEG)
        app.other.v_cast_ffmpeg.set(_true)
        # 收流端按「源 IP == 教师机 IP」过滤，所以这里把教师机设成回环地址
        app.other.picker.set_ip("127.0.0.1")
        app.other.log.clear()
        app.other._cast_start()
        _sps = b"\x00\x00\x00\x01\x67\x42\x00\x1e"
        _pps = b"\x00\x00\x00\x01\x68\xce\x3c\x80"
        _idr = b"\x00\x00\x00\x01\x65" + bytes(range(64)) * 8
        _frame = _sps + _pps + _idr
        _hdr = _struct.pack("<8H", 0xFFFF, 0, 1, 640, 480, 1, 640, 480)
        _tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            _deadline = time.time() + 20
            while time.time() < _deadline:
                _tx.sendto(_hdr + _frame, ("127.0.0.1", 17799))
                if "已拉起播放器" in app.other.log.dump():
                    break
                pump(app, 0.2)
        finally:
            _tx.close()
        _dump = app.other.log.dump()
        assert "已拉起播放器" in _dump, _dump[-600:]
        assert "NameError" not in _dump, _dump[-600:]
        app.other._cast_stop()
        app.other.v_cast_kind.set(PLAYER.KIND_WINDOW)
        app.other.v_cast_ffmpeg.set("")
        app.other.v_cast_udp.set("7778")
        app.other.v_cast_http.set("17778")
        app.other.picker.set_ip("192.168.1.200")

    # ---- ffmpeg 档启动前会问「要不要修补」：答是 → 原地打补丁并留 .bak ----
    from oseasy_toolkit.features.patch import ffmpeg_sdl as _FF
    _d = tempfile.mkdtemp()
    _fake = os.path.join(_d, "ffmpeg.exe")
    _buf = bytearray(0x30000)
    for _n, _o, _orig, _new in _FF.POINTS:
        _buf[_o:_o + len(_orig)] = _orig
    open(_fake, "wb").write(bytes(_buf))
    app.other.v_cast_kind.set(PLAYER.KIND_FFMPEG)
    app.other.v_cast_ffmpeg.set(_fake)
    _asked = []
    _real_confirm = app.confirm
    app.confirm = lambda text: (_asked.append(text), True)[1]
    try:
        app.other._maybe_patch_ffmpeg(lambda: _asked.append("next"))
        assert pump_until(app, lambda: _FF.probe_state(_fake) == "patched",
                          timeout=8.0), "答「是」之后没真的打上补丁"
        assert pump_until(app, lambda: "next" in _asked,
                          timeout=8.0), "修补完必须继续启动流程"
    finally:
        app.confirm = _real_confirm
    assert _asked and "花屏" in _asked[0], _asked[:1]
    assert os.path.exists(_fake + ".bak"), "原地打补丁必须先留 .bak"

    # ---- 勾上「自动监听」= 武装全局探测器；发现广播先弹窗，确认才启动 ----
    from oseasy_toolkit.app.gui.common import notice as _NOTICE
    app.other.v_cast_kind.set(PLAYER.KIND_WINDOW)
    app.other.v_cast_ffmpeg.set("")
    app.other.v_cast_udp.set("17795")
    app.other.v_cast_http.set("17794")
    app.other.picker.set_ip("192.168.1.200")
    app.other.v_cast_auto.set(True)
    app.other._auto_toggled()
    assert app.other.watchdog.armed, "勾上自动监听应武装全局探测器"
    assert app.other.cast is None, "确认之前不该自己开始收流"
    _info = {"group": "229.1.1.200", "udp": 17795,
             "from": "192.168.1.200", "bytes": 1416}
    _asked = []
    _real_notice = _NOTICE.ask_start_broadcast
    # 答「否」：只提示、继续监听，不启动收流
    _NOTICE.ask_start_broadcast = lambda a, info: (_asked.append(info), False)[1]
    try:
        app.other._watch_found(_info)
        pump(app, 0.3)
    finally:
        _NOTICE.ask_start_broadcast = _real_notice
    assert _asked, "发现广播必须弹窗询问"
    assert app.other.cast is None, "答「否」不应启动接收"
    app.other.watchdog.stop()
    # 答「是」：现在启动接收
    _NOTICE.ask_start_broadcast = lambda a, info: True
    try:
        app.other._watch_found(_info)
        assert pump_until(app, lambda: app.other.cast is not None
                          and app.other.cast.running, timeout=8.0), "答「是」应开始收流"
    finally:
        _NOTICE.ask_start_broadcast = _real_notice
    assert not app.other.watchdog.armed, "收流起来后探测器应让位"
    app.other.v_cast_auto.set(False)
    app.other._auto_toggled()
    app.other._cast_stop()
    app.other.v_cast_udp.set("7778")
    app.other.v_cast_http.set("17778")

    # ---- 自带播放窗口：黑底画布 + 等比居中（喂假像素，不开真解码器）----
    _exe = shutil.which("ffmpeg") or shutil.which("true")
    _win = CASTWIN.CastWindow(app, "http://127.0.0.1:1/live.ts", _exe,
                              video_size=(1024, 768))
    pump(app, 0.05)
    assert _win.alive(), "窗口刚开就应该算活着"
    assert _win.canvas.cget("bg") == CASTWIN.BG, _win.canvas.cget("bg")
    _win._box = (1400, 420)
    _win.pump.size = (560, 420)
    _win._show(560, 420, b"\x40" * (560 * 420 * 3))
    assert tuple(_win.canvas.coords(_win._item)) == (420.0, 0.0), _win.canvas.coords(_win._item)
    _win._box = (520, 900)
    _win.pump.size = (520, 390)
    _win._show(520, 390, b"\x80" * (520 * 390 * 3))
    assert tuple(_win.canvas.coords(_win._item)) == (0.0, 255.0), _win.canvas.coords(_win._item)
    assert _win.stop() is True, "关窗应返回 True"
    assert _win.alive() is False, "关掉之后不能再算活着"

    # ---- 本轮审查修复项的回归断言 ----
    # R36：每个页签都必须实现 shutdown()，退出流程按表调用而不是 hasattr 探测
    from oseasy_toolkit.app.gui import app as _appmod
    for _name in _appmod.TAB_ATTRS:
        _tab = getattr(app, _name, None)
        if _tab is None:
            # 页签是按需构建的：没被点过的页面此时还是占位，先把真页建出来再查契约
            _tab = app.materialize(_name)
        assert _tab is not None, "页签缺失: %s" % _name
        assert callable(getattr(_tab, "shutdown", None)), "页签缺少 shutdown(): %s" % _name

    # R70：Agent 黑色终端的右键菜单必须有「清空」（靠显式注入 _ctx_clear）
    net_tab = getattr(app, "mmpc", None)
    if net_tab is not None:
        # 1.28.3：默认不开终端，取控件前先 ensure_page（否则这里恒为 None，
        # 断言又变成死代码——上一版刚修过同一处毛病）
        _panel = getattr(net_tab, "agent_panel", None)
        _out = _panel.ensure_page("cmd").out_text if _panel is not None else None
        if _out is not None:
            _m2 = app.ctx_menu
            _m2._on_right_click(type("E", (), {
                "widget": _out,
                "x_root": _out.winfo_rootx() + 8,
                "y_root": _out.winfo_rooty() + 8})())
            assert "清空" in _labels_of(_tkmenu(_m2)), _labels_of(_tkmenu(_m2))
            _tkmenu(_m2).unpost()
