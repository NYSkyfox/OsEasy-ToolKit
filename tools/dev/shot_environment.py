#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""截图：环境页 → 设备列表（演示两个网段、教师机缓存与分组设备，不触发真实扫描）。"""
from __future__ import annotations

import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.app.gui.theme import palette as PAL
from oseasy_toolkit.features.environment import devices as ENV
from oseasy_toolkit.features.home import status as HOME


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def main():
    os.environ.setdefault("OSEASY_NO_DPI", "1")
    ENV.detect_subnets = lambda *a, **k: ["192.168.1.0/24", "192.168.2.0/24"]
    HOME.cache_put("teachers", {
        "count": 2, "ips": ["192.168.1.200", "192.168.2.200"],
        "channels": [2, 3], "masks": [4, 8], "at": time.time(),
        "text": "2 台教师机：192.168.1.200，192.168.2.200",
        "items": [
            {"ip": "192.168.1.200", "channels": [2], "masks": [4]},
            {"ip": "192.168.2.200", "channels": [3], "masks": [8]},
        ],
    })
    app = ToolKitApp()
    try:
        app.home.refresh = lambda *a, **k: None
        app.nb.select(app.environment)
        env = app.environment
        page = env.devices
        page._order = ["192.168.1.0/24", "192.168.2.0/24"]
        page._groups = {
            "192.168.1.0/24": {
                "cidr": "192.168.1.0/24", "error": "", "pending": False,
                "scanned": True, "stopped": False,
                "devices": [
                    {"ip": "192.168.1.1", "mac": "02:00:4C:4F:4F:01",
                     "rtt_ms": 0.0, "label": "在线（未识别）",
                     "detail": "icmp 应答；网关"},
                    {"ip": "192.168.1.21", "mac": "02:00:4C:4F:4F:21",
                     "rtt_ms": 0.0, "label": "Os-Easy 终端",
                     "detail": "9030 应答 vdi；8045 应答 success"},
                    {"ip": "192.168.1.22", "mac": "02:00:4C:4F:4F:22",
                     "rtt_ms": 0.0, "label": "Os-Easy 终端",
                     "detail": "9030 应答 non-vdi；9003 端口开放"},
                    {"ip": "192.168.1.200", "mac": "02:00:4C:4F:4F:C8",
                     "rtt_ms": 0.0, "label": "Os-Easy 终端",
                     "detail": "9030 应答 non-vdi；8045 应答 success",
                     "mmpc": "non-vdi"},
                ],
            },
            "192.168.2.0/24": {
                "cidr": "192.168.2.0/24", "error": "", "pending": False,
                "scanned": True, "stopped": False,
                "devices": [
                    {"ip": "192.168.2.1", "mac": "02:00:4C:4F:50:01",
                     "rtt_ms": 0.0, "label": "在线（未识别）",
                     "detail": "icmp 应答；网关"},
                    {"ip": "192.168.2.31", "mac": "02:00:4C:4F:50:31",
                     "rtt_ms": 0.0, "label": "Os-Easy 终端",
                     "detail": "9030 应答 vdi；9003 端口开放"},
                    {"ip": "192.168.2.32", "mac": "02:00:4C:4F:50:32",
                     "rtt_ms": 0.0, "label": "在线（未识别）",
                     "detail": "icmp 应答"},
                    {"ip": "192.168.2.200", "mac": "02:00:4C:4F:50:C8",
                     "rtt_ms": 0.0, "label": "Os-Easy 终端",
                     "detail": "9030 应答 non-vdi；8045 应答 success",
                     "mmpc": "non-vdi"},
                ],
            },
        }
        page._set_state("扫描完成：2 个网段，共 8 台设备", PAL.ONLINE)
        page._render_groups()
        page._update_actions()
        pump(app, 0.5)
        from shot_util import grab
        out = os.path.join(ROOT, "docs", "assets", "images",
                           "screenshot-environment.png")
        grab(app, out)
        print("saved", out)
        # 第二张：列表模式 + 选中教师机，右侧显示设备详情与 MMPC 状态
        page.v_view.set("list")
        page._on_view_changed()
        rec = next(one for one in page._groups["192.168.1.0/24"]["devices"]
                   if one.get("ip") == "192.168.1.200")
        page._select_device("192.168.1.0/24", rec)
        pump(app, 0.3)
        out2 = os.path.join(ROOT, "docs", "assets", "images",
                            "screenshot-environment-device.png")
        grab(app, out2)
        print("saved", out2)
    finally:
        app.destroy()
    return 0


if __name__ == "__main__":
    sys.exit(main())
