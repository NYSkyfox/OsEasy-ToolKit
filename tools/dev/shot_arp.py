# -*- coding: utf-8 -*-
"""生成ARP 二层页截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

# 演示身份：整页的网卡 / 网关 / 邻居表都换成本文档使用的占位网段。
# 否则截图会把构建机的真实 IP、掩码、网关与 MAC 一起印进公开仓库。
from oseasy_toolkit.features.discovery import arp as _ARP

IFACE = {"name": "以太网", "mac": "02:00:4C:4F:4F:50", "ip": "10.13.0.66", "prefix": 24,
         "gateway": "10.13.0.1", "device": "eth0", "up": True, "virtual": False,
         "system": "linux"}
NEIGHBORS = [
    {"ip": "10.13.0.57", "mac": "02:00:4C:4F:4F:51", "iface": "以太网"},
    {"ip": "10.13.0.58", "mac": "02:00:4C:4F:4F:52", "iface": "以太网"},
    {"ip": "10.13.0.59", "mac": "02:00:4C:4F:4F:53", "iface": "以太网"},
]
_ARP._linux_ifaces = lambda *a, **k: [dict(IFACE)]
_ARP.default_iface = lambda *a, **k: IFACE["name"]
_ARP.neighbors = lambda iface=None: [dict(row) for row in NEIGHBORS]
_ARP.mac_of = lambda ip, iface=None: {"10.13.0.1": "02:00:4C:4F:4F:5F"}.get(
    (ip or "").strip(), "")

SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "assets", "images", "screenshot-arp.png"))

def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


def grab(path):
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, path)
    print("saved", path)

app = ToolKitApp()
try:
    app.nb.select(app.arp)
    pump(app, 1.0)
    # 现在打开页面不再自动加载局域网机器：截图里手动加载演示邻居，顺便展示复选框
    app.arp.target._merge([{"ip": row["ip"], "mac": row["mac"]} for row in NEIGHBORS])
    pump(app, 0.3)
    grab(OUT)
finally:
    app.destroy()