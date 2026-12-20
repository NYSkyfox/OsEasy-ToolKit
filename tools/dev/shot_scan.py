# -*- coding: utf-8 -*-
"""生成扫描对话框截图（需 DISPLAY / xvfb-run）。"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.app.gui.dialog.scan import ScanDialog

OUT = os.environ.get(
    "SHOT_OUT", os.path.join(ROOT, "docs", "assets", "images", "screenshot-scan.png"))

app = ToolKitApp()
app.update()
dlg = ScanDialog(app, on_use=lambda hosts: None, title="扫描局域网 → 9030 批量")
# 网段框默认取本机网段，替换成演示网段，避免把构建机的真实 /24 印进截图
dlg.v_cidr.set("192.168.1.0/24")
dlg.load_demo([
    {"ip": "192.168.1.1", "mac": "AA:BB:CC:00:00:01", "rtt_ms": 0.8, "kind": "online",
     "mmpc": None, "liss": None, "ports": {}, "detail": "网关"},
    {"ip": "192.168.1.23", "mac": "AA:BB:CC:00:00:17", "rtt_ms": 1.4, "kind": "os-easy",
     "mmpc": "non-vdi", "liss": "failed", "ports": {"9003": "open"},
     "detail": "9030:non-vdi / 8045:failed / 9003 open"},
    {"ip": "192.168.1.31", "mac": "AA:BB:CC:00:00:1F", "rtt_ms": 2.1, "kind": "os-easy",
     "mmpc": "vdi", "liss": None, "ports": {}, "detail": "9030:vdi"},
    {"ip": "192.168.1.44", "mac": "AA:BB:CC:00:00:2C", "rtt_ms": None, "kind": "arp",
     "mmpc": None, "liss": None, "ports": {}, "detail": "仅 ARP（可能屏蔽 ICMP）"},
    {"ip": "192.168.1.57", "mac": "AA:BB:CC:00:00:39", "rtt_ms": 1.0, "kind": "os-easy",
     "mmpc": None, "liss": "success", "ports": {}, "detail": "8045:success"},
    {"ip": "192.168.1.88", "mac": "AA:BB:CC:00:00:58", "rtt_ms": 5.2, "kind": "online",
     "mmpc": None, "liss": None, "ports": {}, "detail": ""},
])
dlg._select_os_easy()
for _ in range(20):
    app.update()
    time.sleep(0.05)
try:
    from PIL import ImageGrab
    dlg.update_idletasks()
    x, y = dlg.winfo_rootx(), dlg.winfo_rooty()
    w, h = dlg.winfo_width(), dlg.winfo_height()
    ImageGrab.grab(bbox=(x, y, x + w, y + h)).save(OUT)  # 只截对话框本身
    print("saved", OUT)
except Exception as exc:
    print("screenshot failed:", exc)
app.destroy()