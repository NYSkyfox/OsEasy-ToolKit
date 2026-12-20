# -*- coding: utf-8 -*-
"""生成「抓包」页截图（需 DISPLAY / xvfb-run）。

真开一次 listen 抓包，往 7777/7778/8040 打几个典型 Os-Easy 报文，让表格里
出现带识别结果的真实数据行，再截图。
"""
import json
import os
import socket
import struct
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)

from oseasy_toolkit.app.gui.app import ToolKitApp

OUT = os.path.join(ROOT, "docs", "assets", "images", "screenshot-capture.png")

app = ToolKitApp()
app.update()
app.nb.select(app.capture)
app.update()

tab = app.capture
tab.v_mode.set("listen（免管理员，只收广播/组播）")
tab.v_ports.set("7777,7778,8040")
# 演示用：IP 过滤留空（填了会把回环来的演示包全挡掉）
tab.v_hosts.set("")
# 演示身份：用文档里的占位网段。抓包页在 listen 模式下会把「本机地址」显示在目的列，
# 组播组也按本机网段推导——不换掉就会把构建机的真实地址印进公开截图。
from oseasy_toolkit.features.capture import live as _live
_orig_primary_ip = _live.primary_ip
_live.primary_ip = lambda *a, **k: "10.13.0.66"
tab.v_out.set(os.path.join(tempfile.gettempdir(), "oseasy-demo", "probe.log"))
tab.v_upload.set(False)          # 截图时关掉上传（界面上本来也不再有默认地址）
tab._start()

for _ in range(10):
    app.update()
    time.sleep(0.05)

tab.v_out.set("probe.log")       # 截图里不出现构建机的绝对路径

tx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
try:
    # 7777 频道广播
    tx.sendto(json.dumps({"msg_id": "teacherip", "channel": 2,
                          "teacher_ip": "10.13.0.200"}).encode(), ("127.0.0.1", 7777))
    # 7778 屏幕帧（16B 头 + Annex-B）
    body = b'{"apps": ["cmd.exe", "notepad.exe"], "enable": true}'
    hdr = (b"\xAB\xCD" + struct.pack(">H", 0) + struct.pack("<HHHH", 3, 1920, 1080, 42)
           + struct.pack("<HH", 1920, 1080))
    tx.sendto(hdr + b"\x00\x00\x00\x01\x65FRAMEDATA", ("127.0.0.1", 7778))
    # 8040 管控（cmdType=500）
    tx.sendto(struct.pack("<IIII", 500, 1, 2, len(body)) + body, ("127.0.0.1", 8040))
    tx.sendto(json.dumps({"msg_id": "teacherip", "channel": 2,
                          "teacher_ip": "10.13.0.200"}).encode(), ("127.0.0.1", 7777))
finally:
    tx.close()

deadline = time.time() + 6
while time.time() < deadline and len(tab.tree.get_children()) < 4:
    app.update()
    time.sleep(0.05)
for _ in range(20):
    app.update()
    time.sleep(0.05)

try:
    from PIL import ImageGrab
    from shot_util import grab
    grab(app, OUT)
    print("saved", OUT, "rows=%d" % len(tab.tree.get_children()))
except Exception as exc:
    print("screenshot failed:", exc)
finally:
    tab.shutdown()
    app.destroy()
