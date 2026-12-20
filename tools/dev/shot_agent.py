# -*- coding: utf-8 -*-
"""生成 Agent 页截图（需 DISPLAY / xvfb-run）：假 Agent 在线 + 多目标并存。"""
import io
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

def _desktop_png(width=1920, height=1080):
    """合成一张「远程桌面」：深色壁纸 + 一个窗口 + 任务栏。

    假 Agent 的 SHOT 只回 1x1 的 TINY_PNG，直接拍进概览页就是一个点；截图是给人看
    「远程桌面长什么样」的，所以这里临时替掉它的应答（只影响截图脚本，不动夹具）。
    """
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (width, height), "#16283c")
    d = ImageDraw.Draw(img)
    d.rectangle([80, 60, 1000, 720], fill="#242a31", outline="#4a5560")
    d.rectangle([80, 60, 1000, 104], fill="#2f3a45")
    for i, w in enumerate((260, 420, 330, 380)):
        d.rectangle([120, 150 + i * 90, 120 + w, 200 + i * 90], fill="#39434d")
    d.rectangle([0, height - 56, width, height], fill="#0b0f14")
    d.rectangle([width - 260, 0, width, height - 56], fill="#1e2833")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


_DESKTOP_PNG = _desktop_png()


def _shot(self, _rest):
    self._blob("SHOT", _DESKTOP_PNG)
    return True


FakeAgent._cmd_shot = _shot        # 只在本截图脚本里生效
BS = chr(92)
OUT = os.environ.get("SHOT_OUT", os.path.join(ROOT, "docs", "assets", "images", "screenshot-agent.png"))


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
    fake = FakeAgent(root, greeting="HELLO LAB" + BS + "student|1|LAB-PC007").connect(
        "127.0.0.1", listener.port)
    listener.wait(5)
    tab = app.mmpc
    app.nb.select(tab)             # 先切外层页：9030 命令/Agent
    tab.nb.select(tab.agent_tab)   # 再切内层子页：SYSTEM Agent
    tab.v_auth.set(True)
    tab.v_ahost.set("10.13.0.57")
    tab.v_mode.set("Python")       # 截图展示 Python 模式
    tab._mode_changed()
    # 目标名写进列表行（真实流程里由投放时填的目标 IP 决定）
    _panel = tab.agent_panel
    _panel._view.host = "10.13.0.57"
    _panel._view._actual_ports = (8080, 4444)
    _panel._view._local_ip = "10.13.0.99"      # 概览页「本机地址」一栏
    _panel._sync_row(_panel._view)
    tab._agent_ready(listener.agent)
    pump(app, 1.5)

    def clean_log(target=None):
        """把会话日志重写成几行有代表性的记录（截图不该混进夹具的调试痕迹）。"""
        page = (target or tab.agent_panel).log_page
        page.clear()
        tab.alog("Agent 在线：LAB" + BS + "student|1|LAB-PC007（Windows 10 x64 · SYSTEM）",
                 "done")
        tab.alog("执行 whoami → lab" + BS + "student", "info")
        tab.alog("文件浏览：4 项（双击进入；Ctrl/Shift 多选）", "info")
        pump(app, 0.2)

    from shot_util import grab
    # 第一张：信息概览 —— 1.28.3 起的默认页。连上目标后自动读 INFO / PWD，
    # 不必先开终端；这一张就是「刚投完还没敲命令」时用户看到的样子。
    pump(app, 0.8)
    _panel.page_tabs.select(_panel.overview_page)
    pump(app, 0.4)
    grab(app, OUT)
    print("saved", OUT)

    # 终端：截图要展示一条执行结果 + 右侧落下来的会话日志
    tab.v_cmd.set("whoami")
    tab._exec()
    pump(app, 1.0)
    clean_log()

    # 第二张：文件浏览子页
    files_out = os.environ.get("SHOT_OUT_FILES",
                               os.path.join(ROOT, "docs", "assets", "images", "screenshot-agent-files.png"))
    _panel.ensure_page("files")
    tab.agent_nb.select(tab.agent_panel.files_page)
    tab.v_remote_path.set("C:" + BS + "Windows" + BS + "Temp")
    tab.agent_panel.files_page.refresh()
    pump(app, 1.2)
    # 上线时会另有一次 refresh(initial=True)（走 pwd），它的回包可能晚到并把路径改回去；
    # 截图前反复刷到「列表对应的就是路径框里的目录」为止，避免小字前缀对不上路径框。
    tab.agent_panel.files_page.refresh()
    pump(app, 1.2)
    # 假 Agent 只服务它自己的根目录（列表来自 pwd），所以路径框要以实际列出的目录为准，
    # 否则截图会出现「路径框写 C:\Windows\Temp、列表却是 C:\」的自相矛盾。
    tab.v_remote_path.set(tab.agent_panel.files_page._cur_path)
    pump(app, 0.3)
    clean_log()
    grab(app, files_out)
    print("saved", files_out)

    # 第三张：会话日志子页（同一个假会话，日志里有握手/命令/文件三段的记录）
    log_out = os.environ.get("SHOT_OUT_LOG",
                             os.path.join(ROOT, "docs", "assets", "images", "screenshot-agent-log.png"))
    # 会话日志是底部常驻面板（不再是一个页签）：回到命令终端，
    # 把日志面板拉大，让这张图专注展示日志内容。
    _panel.ensure_page("cmd")
    tab.agent_nb.select(tab.agent_panel.cmd_page)
    pump(app, 0.3)
    try:
        total = tab.agent_panel.split.winfo_height()
        tab.agent_panel.split.sashpos(0, int(total * 0.42))
    except Exception:      # noqa: BLE001 - 布局没完成时忽略，截图仍能出
        pass
    pump(app, 1.0)
    grab(app, log_out)
    print("saved", log_out)

    # 第四张：多目标并存（1.28.0）—— 左侧两台同时在线，右侧是第二台的终端
    root2 = tempfile.mkdtemp()
    with open(os.path.join(root2, "座位表.xlsx"), "wb") as fh:
        fh.write(b"s" * 16384)
    with open(os.path.join(root2, "student.ini"), "wb") as fh:
        fh.write(b"i" * 512)
    l2 = A.AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    fake2 = FakeAgent(root2, greeting="HELLO LAB" + BS + "student|2|LAB-PC021").connect(
        "127.0.0.1", l2.port)
    l2.wait(5)
    _panel._new_target("10.13.0.58")
    pump(app, 0.4)
    second = _panel._view
    second._actual_ports = (8081, 4445)
    second._local_ip = "10.13.0.99"
    _panel._sync_row(second)
    _panel._agent_ready(l2.agent)
    pump(app, 1.5)
    multi_out = os.environ.get(
        "SHOT_OUT_MULTI",
        os.path.join(ROOT, "docs", "assets", "images", "screenshot-agent-multi.png"))
    tab.v_ahost.set("10.13.0.58")      # 输入框对齐当前选中的目标
    tab.v_cmd.set("whoami")
    tab._exec()
    pump(app, 1.0)
    second.log_page.clear()
    tab.alog("目标 10.13.0.58 已上线（HELLO LAB" + BS + "student|2|LAB-PC021）", "done")
    tab.alog("服务就绪：脚本 HTTP 8081 / 反连 4445", "info")
    tab.alog("执行 whoami → lab" + BS + "student", "info")
    pump(app, 0.4)
    grab(app, multi_out)
    print("saved", multi_out)

    listener.stop()
    fake.stop()
    l2.stop()
    fake2.stop()
finally:
    app.destroy()
