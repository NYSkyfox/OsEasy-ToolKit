# -*- coding: utf-8 -*-
"""生成 Agent 页截图（需 DISPLAY / xvfb-run）：假 Agent 在线状态。"""
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))

from fixtures.fake_agent import FakeAgent  # noqa: E402
from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.features import agent as A

OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "screenshot-agent.png"))


def pump(app, seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.update()
        time.sleep(0.02)


app = ToolKitApp()
root = tempfile.mkdtemp()
with open(os.path.join(root, "report.xlsx"), "wb") as fh:
    fh.write(b"r" * 48213)
with open(os.path.join(root, "notes.txt"), "wb") as fh:
    fh.write(b"n" * 1204)
os.makedirs(os.path.join(root, "Temp"))
os.makedirs(os.path.join(root, "Update"))
try:
    listener = A.AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    fake = FakeAgent(root, greeting="HELLO LAB\\student|1|LAB-PC007").connect(
        "127.0.0.1", listener.port)
    listener.wait(5)
    tab = app.mmpc
    app.nb.select(tab)          # 先切外层页：9030 命令/Agent
    tab.nb.select(tab.agent_tab)  # 再切内层子页：SYSTEM Agent
    tab.v_auth.set(True)
    tab.v_ahost.set("10.13.0.57")
    tab.v_mode.set("Python")        # 截图展示 Python 模式
    tab._mode_changed()
    tab._agent_ready(listener.agent)
    pump(app, 1.5)
    tab.v_cmd.set("whoami")
    tab._exec()
    pump(app, 1.0)
    tab.v_remote_path.set("C:\\Windows\\Temp")
    tab._refresh()
    pump(app, 1.0)
    pump(app, 0.5)
    from PIL import ImageGrab
    ImageGrab.grab().save(OUT)
    print("saved", OUT)

    # 第二张：文件浏览子页
    files_out = os.environ.get("SHOT_OUT_FILES",
                               os.path.join(ROOT, "docs", "screenshot-agent-files.png"))
    tab.agent_nb.select(tab.agent_files_tab)
    tab.v_remote_path.set("C:\\Windows\\Temp")
    tab._refresh()
    pump(app, 1.2)
    ImageGrab.grab().save(files_out)
    print("saved", files_out)

    # 第三张：会话日志子页（同一个假会话，日志里有握手/命令/文件三段的记录）
    log_out = os.environ.get("SHOT_OUT_LOG",
                             os.path.join(ROOT, "docs", "screenshot-agent-log.png"))
    tab.agent_panel.agent_nb.select(tab.agent_panel.log_page)
    pump(app, 1.0)
    ImageGrab.grab().save(log_out)
    print("saved", log_out)
    listener.stop()
    fake.stop()
finally:
    app.destroy()