# -*- coding: utf-8 -*-
"""「其他」页（1.34.0 拆包）：广播画面直连 + 本机 IP 配置。

页面分两块：上面「广播画面直连」占满主区域（可自动监听并拉起播放器），
下面「本机 IP」压成紧凑几行（座位号 → IP → 掩码/网关/DNS）。右侧日志纵贯两行。

为什么拆：两个功能互不相干，原来塞在一个 1031 行的类里，改投屏要读网络配置的代码。
现在 common 放常量与小工具，cast / net 各一个混入类，tab.py 只做装配。

包这一层保持与原模块同名的导出（含 _cast_timing/_brief/_exe_hint），
老调用方 `from ...pages import other as OTHER` 不用改。
"""
from oseasy_toolkit.app.gui.pages.other.common import (  # noqa: F401
    KIND_TIPS, PATCH_ASK, SCHEME_DIRECT, SCHEME_LABELS, SCHEME_TS,
    STALL_SECONDS, WATCH_INTERVAL, _brief, _cast_timing, _exe_hint)
from oseasy_toolkit.app.gui.pages.other.tab import OtherTab

__all__ = ["OtherTab", "KIND_TIPS", "PATCH_ASK", "SCHEME_DIRECT",
           "SCHEME_LABELS", "SCHEME_TS", "STALL_SECONDS", "WATCH_INTERVAL",
           "_brief", "_cast_timing", "_exe_hint"]
