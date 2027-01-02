# -*- coding: utf-8 -*-
"""xenthon（Fluent）GUI 主入口：导航 + 状态机 + 后台任务桥接。"""
from __future__ import annotations

import sys
import threading
import time
import traceback
from dataclasses import dataclass, field, replace

from oseasy_toolkit.app.gui.constants import TAB_SPECS, TITLE
from oseasy_toolkit.config import ui

from . import xent
from .pages import advanced as ADVANCED
from .pages import environment as ENV
from .pages import home as HOME
from .pages import osconfig as OSCONFIG
from .pages import udp as UDP
from .pages import unlock as UNLOCK
from .runtime import AppRuntime

#: 导航图标（Segoe Fluent Icons 名称；与 TAB_SPECS 一一对应）
NAV_ICONS = ("Home", "Globe", "Contact", "People", "CommandPrompt", "Setting",
             "Ethernet", "Network", "Repair", "Sync", "Camera", "Warning",
             "Unlock", "HardDrive", "Video")

#: 已迁移到 xenthon 的页面（TAB_SPECS 下标）
MIGRATED_PAGES = {0: "首页", 1: "环境", 4: "9030 命令", 6: "8045 命令",
                  11: "高级", 12: "解锁"}

_runtime = None


@dataclass(frozen=True)
class AppState:
    page: int = 0
    auth: bool = False
    home: HOME.HomeState = field(default_factory=HOME.init_state)
    env: ENV.EnvState = field(default_factory=ENV.init_state)
    osconfig: OSCONFIG.ConfigState = field(default_factory=OSCONFIG.init_state)
    mmpc: UDP.UdpState = field(default_factory=lambda: UDP.init_state(UDP.MMPC))
    liss: UDP.UdpState = field(default_factory=lambda: UDP.init_state(UDP.LISS))
    advanced: ADVANCED.AdvancedState = field(default_factory=ADVANCED.init_state)
    unlock: UNLOCK.UnlockState = field(default_factory=UNLOCK.init_state)
    notice: str = ""


def build_state(page=0):
    if not 0 <= int(page) < len(TAB_SPECS):
        page = 0
    return AppState(page=int(page))


def _placeholder(title):
    xt = xent.get()
    return xt.column(
        xt.text(title, fontsize=24, fontweight="semi_bold"),
        xt.infobar("迁移中",
                   message="该页面将在后续批次迁移到 xenthon（Fluent 原生主题）。",
                   severity="informational", open=True, closable=False),
        xt.text("当前已迁移：首页、环境（设备列表 / OsEasy 配置）、9030 命令、8045 命令、高级、解锁。",
                fontsize=12, textwrap=True),
        gap=16, items="start", grow=1, p=24,
    )


def _page_view(state):
    index = state.page
    if index == 0:
        return HOME.view(state.home)
    if index == 1:
        return ENV.view(state.env, state.osconfig, state.auth)
    if index == 4:
        return UDP.view(UDP.MMPC, state.mmpc, state.auth)
    if index == 6:
        return UDP.view(UDP.LISS, state.liss, state.auth)
    if index == 11:
        return ADVANCED.view(state.advanced)
    if index == 12:
        return UNLOCK.view(state.unlock)
    title = TAB_SPECS[index][2] if 0 <= index < len(TAB_SPECS) else "页面"
    return _placeholder(title)


def view(state):
    xt = xent.get()
    body = _page_view(state)
    if state.notice:
        body = xt.column(
            xt.infobar("提示", message=state.notice, severity="error",
                       open=True, closable=True, on_close="dismiss_notice"),
            body,
            gap=8, items="stretch", grow=1,
        )
    items = [(xt.NavKind.ITEM, NAV_ICONS[index] if index < len(NAV_ICONS) else None,
              spec[2]) for index, spec in enumerate(TAB_SPECS)]
    return xt.nav(
        body,
        items=items, sel=state.page, display=xt.NavPaneMode.LEFT,
        titlebar=xt.NavTitleBar.TALL, back_button="collapsed",
        title=TITLE, settings_visible=False, grow=1,
        on_select=lambda i: ("nav", i),
    )


def update(state, msg):
    try:
        return _update(state, msg)
    except Exception as exc:          # noqa: BLE001 - 单次事件失败不能拖垮整个窗口
        traceback.print_exc()
        return replace(state, notice="操作失败：%s" % exc)


def _update(state, msg):
    global _runtime
    if _runtime is None:
        _runtime = AppRuntime()
    key = msg[0] if isinstance(msg, tuple) and msg else ""
    if key == "nav":
        index = int(msg[1])
        if 0 <= index < len(TAB_SPECS):
            return replace(state, page=index, notice="")
        return state
    if key == "auth":
        return replace(state, auth=bool(msg[1]))
    if key == "dismiss_notice":
        return replace(state, notice="")
    if key == "boot":
        state = replace(state, home=HOME.boot(state.home, _runtime))
        state = replace(state, osconfig=OSCONFIG.handle(
            state.osconfig, ("osconfig", "refresh_service"), _runtime, state.auth))
        return state
    if key == "home":
        return replace(state, home=HOME.handle(state.home, msg, _runtime))
    if key == "env":
        return replace(state, env=ENV.handle(state.env, msg, _runtime, state.auth))
    if key == "osconfig":
        return replace(state, osconfig=OSCONFIG.handle(
            state.osconfig, msg, _runtime, state.auth))
    if key == "mmpc":
        return replace(state, mmpc=UDP.handle(state.mmpc, msg, _runtime, state.auth,
                                             cfg=UDP.MMPC))
    if key == "liss":
        return replace(state, liss=UDP.handle(state.liss, msg, _runtime, state.auth,
                                             cfg=UDP.LISS))
    if key == "advanced":
        return replace(state, advanced=ADVANCED.handle(state.advanced, msg, _runtime,
                                                       state.auth))
    if key == "unlock":
        return replace(state, unlock=UNLOCK.handle(state.unlock, msg, _runtime,
                                                   state.auth))
    return state


def _boot_post():
    """等 xenthon 运行时就绪后投递 boot；只用于启动后的首次状态读取。"""
    deadline = time.time() + 60.0
    while time.time() < deadline:
        if xent.post(("boot",)):
            return
        time.sleep(0.05)


def _window_size():
    try:
        width, height = str(ui.WINDOW_SIZE).lower().split("x", 1)
        return max(800, int(width)), max(600, int(height))
    except Exception:          # noqa: BLE001
        return 1360, 860


def _tab_index(value):
    text = str(value or "").strip()
    if text.isdigit():
        return int(text)
    for index, spec in enumerate(TAB_SPECS):
        if text and text in (spec[0], spec[2]):
            return index
    return 0


def main(argv=None):
    """启动 xenthon Fluent GUI。"""
    global _runtime
    argv = list(sys.argv[1:] if argv is None else argv)
    try:
        xt = xent.get()
    except Exception as exc:          # noqa: BLE001
        if sys.stderr is not None:
            sys.stderr.write("xenthon GUI 启动失败：%s\n" % exc)
        return 2
    page = 0
    if "--tab" in argv:
        pos = argv.index("--tab")
        if pos + 1 < len(argv):
            page = _tab_index(argv[pos + 1])
    state = build_state(page)
    _runtime = AppRuntime()
    threading.Thread(target=_boot_post, name="xent-boot", daemon=True).start()
    width, height = _window_size()
    hot = "--hot" in argv
    try:
        code = xt.run(state, update, view, title=TITLE, width=width, height=height,
                      theme=xt.Theme.SYSTEM, backdrop=xt.Backdrop.MICA, hot=hot)
    finally:
        try:
            ADVANCED.shutdown()
            UNLOCK.shutdown()
        except Exception:          # noqa: BLE001
            pass
        _runtime.stop()
    return int(code or 0)


__all__ = ["AppState", "build_state", "update", "view", "main"]
