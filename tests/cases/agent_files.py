# -*- coding: utf-8 -*-
"""SYSTEM Agent 的文件层：传输、护栏、图标与远端路径。

与 cases/agent.py 的分工：那边验「连接怎么建立、多目标怎么并存」，这边验
「连上之后文件怎么搬」。两块的准备动作不同（前者要监听与假 Agent，后者只要
一个假 Client），放在一个文件里会互相淹没。
"""
from __future__ import annotations

import ast
import os
import socket
import subprocess
import sys
import threading
import time
from cases._shared import *  # noqa: F401,F403

from cases._shared import *  # noqa: F401,F403

def test_agent_file_ops():
    """Agent 文件操作：失败必须报错，目录下载必须递归（不再产出 0 字节空文件）。"""
    import shutil
    import tempfile
    import threading

    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.files import (
        THIS_PC, _explain, is_drive_root, norm_remote)
    from oseasy_toolkit.features.agent import templates as TPS
    from oseasy_toolkit.features.agent.client import MAX_DEPTH, Agent, AgentError

    # ① 生成的目标端脚本：删除/改名/复制必须 -ErrorAction Stop + 事后 Test-Path 复核。
    #    旧版没有 Stop，PowerShell 默认 ErrorAction=Continue，部分失败只往错误流打一行，
    #    脚本照样 Send OK —— 这就是「点了删除什么都没发生，也没有任何提示」的根因。
    script = TPS.build_agent_script("10.0.0.1", 4444).decode("utf-8")
    assert script.count("-ErrorAction Stop") >= 6, script.count("-ErrorAction Stop")
    for op in ("MKDIR", "RM", "REN", "CP"):
        assert op in script, op
    assert "Test-Path -LiteralPath" in script
    for word in ("新建目录失败", "删除失败", "改名/移动失败", "复制失败"):
        assert word in script, word
    # DRIVES：PS 用 DriveInfo、PY 用盘符探测，两版模板都要能列磁盘
    from oseasy_toolkit.features.agent import templates_py as TPY
    assert "DRIVES" in script and "DriveInfo" in script
    assert "DRIVES" in TPY.build_py_script("10.0.0.1", 4444).decode("utf-8")

    # ② op()：应答不是 OK 就抛错（以前原样返回，调用方无条件写「已完成」）
    class _Fake(object):
        def __init__(self, reply):
            self.lock = threading.Lock()
            self.reply = reply
            self.sent = []

        def _send(self, line):
            self.sent.append(line)

        def _line(self):
            return self.reply

        # op() 用到 Agent 的两个静态工具：base64 编码与 ERR 行解析
        _b64 = staticmethod(Agent._b64)
        _err = staticmethod(Agent._err)

    fake = _Fake("OK")
    assert Agent.op(fake, "RM", "C:/tmp/x") == "OK"
    assert fake.sent and fake.sent[0].startswith("RM ")
    for bad in ("", "RMOK", "OKAY?"):
        try:
            Agent.op(_Fake(bad), "RM", "x")
        except AgentError:
            pass
        else:
            raise AssertionError("非 OK 应答没有报错: %r" % bad)

    # ③ download_dir：递归建目录、按文件下载、总字节正确
    tree = {
        "C:/data": [{"name": "a.txt", "size": 3, "ticks": 0, "dir": False},
                    {"name": "sub", "size": 0, "ticks": 0, "dir": True}],
        "C:/data/sub": [{"name": "b.bin", "size": 5, "ticks": 0, "dir": False}],
    }

    class _TreeAgent(object):
        def __init__(self):
            self.downloads = []

        def ls(self, path):
            # 远端路径是 Windows 反斜杠，测试表用正斜杠写：归一后再查
            return list(tree.get(path.replace(chr(92), '/'), []))

        def download(self, remote, local, size=None, progress=None, cancel=None,
                     verify=True):
            self.downloads.append((remote, local, size))
            parent = os.path.dirname(local)
            if parent and not os.path.isdir(parent):
                os.makedirs(parent)
            with open(local, "wb") as fh:
                fh.write(b"x" * (size or 0))
            if progress:
                progress(size or 0, size or 0)
            return size or 0

    fake_tree = _TreeAgent()
    local_root = tempfile.mkdtemp(prefix="oseasy_dir_")
    try:
        count, total = Agent.download_dir(fake_tree, "C:/data", local_root)
        assert (count, total) == (2, 8), (count, total)
        names = sorted(os.path.basename(one[1]) for one in fake_tree.downloads)
        assert names == ["a.txt", "b.bin"], names
        assert os.path.isfile(os.path.join(local_root, "sub", "b.bin"))
        assert os.path.getsize(os.path.join(local_root, "a.txt")) == 3
    finally:
        shutil.rmtree(local_root, ignore_errors=True)
    assert MAX_DEPTH >= 8

    # ④ 环保护：A→B→A 这种 junction 不会无限展开
    loop = {
        "C:/loop": [{"name": "back", "size": 0, "ticks": 0, "dir": True}],
        "C:/loop/back": [{"name": "up", "size": 0, "ticks": 0, "dir": True}],
    }

    class _LoopAgent(_TreeAgent):
        def ls(self, path):
            return list(loop.get(path.replace(chr(92), '/'), []))

    out = tempfile.mkdtemp(prefix="oseasy_loop_")
    try:
        assert Agent.download_dir(_LoopAgent(), "C:/loop", out) == (0, 0)
    finally:
        shutil.rmtree(out, ignore_errors=True)

    # ⑤ 远端报错翻人话：认得出来就补一句怎么办，认不出来原样放行（绝不吞）
    assert "没有权限" in _explain("拒绝访问。")
    assert "被占用" in _explain("The process cannot access the file because it is "
                              "being used by another process.")
    assert "路径不存在" in _explain("Cannot find path C:/nope")
    assert _explain("SomeWeirdError") == "SomeWeirdError"
    assert _explain("") == "未知原因"
    assert norm_remote("C:/Windows/") == "C:" + chr(92) + "Windows"
    # 「此电脑」虚拟根与盘根判定：最上级是虚拟目录，盘根再往上是它
    assert THIS_PC == "此电脑"
    assert norm_remote(THIS_PC) == THIS_PC
    assert is_drive_root("C:" + chr(92)) and is_drive_root("c:/")
    assert not is_drive_root("C:" + chr(92) + "Windows")

    # ⑥ 老版本 Agent（协议 3，没有 DRIVES）：按版本门控直接降级，LS/PWD 仍可用
    import base64 as _b64
    if os.path.join(ROOT, "tests") not in sys.path:
        sys.path.insert(0, os.path.join(ROOT, "tests"))
    from fixtures.fake_agent import FakeAgent
    from oseasy_toolkit.features.agent import AgentListener
    listener = AgentListener("127.0.0.1", 0, accept_timeout=5).start()
    root = tempfile.mkdtemp(prefix="oseasy_old_")
    old = FakeAgent(root, greeting="HELLO3 " + _b64.b64encode(
        b"3|u|1|OLD").decode("ascii"), drives=None).connect(
            "127.0.0.1", listener.port)
    try:
        assert listener.wait(5), "老版本假 Agent 未连入"
        old_agent = listener.agent
        assert old_agent.version == 3
        try:
            old_agent.drives()
        except AgentError as exc:
            assert "不支持" in str(exc), str(exc)
        else:
            raise AssertionError("老版本 Agent 不应支持 DRIVES")
        assert old_agent.pwd().startswith("C:")
        assert isinstance(old_agent.ls("C:" + chr(92)), list)
        old_agent.bye()
    finally:
        listener.stop()
        old.stop()
        shutil.rmtree(root, ignore_errors=True)






def test_agent_python_script_ops():
    """端到端：真的把 Python 版 Agent 跑起来，验证四个文件操作的语义。

    PS 版与 Python 版是两份独立实现，改一边很容易漏另一边（1.23.2 就只改了 PS）。
    这里起一个回环监听，把 build_py_script 生成的脚本当子进程跑起来连回来，
    再用同一个 Agent 客户端调 op()，两边行为必须一致：成功回 OK、失败回 ERR。
    """
    import shutil
    import socket as _socket
    import subprocess
    import sys as _sys
    import tempfile

    from oseasy_toolkit.features.agent import AgentSession
    from oseasy_toolkit.features.agent.client import AgentError
    from oseasy_toolkit.features.agent.templates_py import build_py_script

    sess = AgentSession(bind="127.0.0.1", accept_timeout=10,
                        on_log=lambda *a, **k: None)
    ports = sess.start("127.0.0.1")
    work = tempfile.mkdtemp(prefix="oseasy_agent_py_")
    script = os.path.join(work, "agent.py")
    proc = None
    try:
        with open(script, "wb") as fh:
            fh.write(build_py_script("127.0.0.1", ports["rev"]))
        proc = subprocess.Popen([_sys.executable, script], cwd=work,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        assert sess.wait(10), "Python 版 Agent 没有回连"
        agent = sess.agent
        assert agent is not None
        # DRIVES：Python 模板回传可用磁盘根（非 Windows 回文件系统根）
        roots = agent.drives()
        assert isinstance(roots, list) and roots, roots

        base = os.path.join(work, "data")
        # ① MKDIR 成功
        assert agent.op("MKDIR", base) == "OK"
        assert os.path.isdir(base)
        # ② 建文件、CP、REN
        src = os.path.join(base, "a.txt")
        with open(src, "w") as fh:
            fh.write("hello")
        assert agent.op("CP", src, os.path.join(base, "b.txt")) == "OK"
        assert os.path.isfile(os.path.join(base, "b.txt"))
        assert agent.op("REN", os.path.join(base, "b.txt"),
                        os.path.join(base, "c.txt")) == "OK"
        assert os.path.isfile(os.path.join(base, "c.txt"))
        # ③ RM 成功
        assert agent.op("RM", os.path.join(base, "c.txt")) == "OK"
        assert not os.path.exists(os.path.join(base, "c.txt"))

        # ④ 关键回归：删一个**不存在**的路径必须报错。
        #    旧版两个分支都不进，直接回 OK —— 什么都没删也说成功。
        missing = os.path.join(base, "nope.txt")
        try:
            agent.op("RM", missing)
        except AgentError as exc:
            assert "路径不存在" in str(exc) or "删除失败" in str(exc), str(exc)
        else:
            raise AssertionError("删除不存在的路径居然返回成功")

        # ⑤ 目录递归删除（含只读文件）：与 PS 的 -Recurse -Force 对齐
        deep = os.path.join(base, "sub")
        assert agent.op("MKDIR", deep) == "OK"
        locked = os.path.join(deep, "ro.txt")
        with open(locked, "w") as fh:
            fh.write("x")
        os.chmod(locked, 0o444)
        assert agent.op("RM", deep) == "OK", "只读文件挡不住递归删除"
        assert not os.path.exists(deep)


        # ⑦ 上一层的语义：客户端逐级上退，每一步都要能被 Python 版 LS 回答。
        #    remote_parent 是共享层（PS/Python 两种模式同一份），这里验证的是
        #    「它算出来的路径，Python 模板真的能用」——模板本身没有父目录逻辑。
        sub = os.path.join(base, "sub1", "sub2")
        assert agent.op("MKDIR", sub) == "OK"
        names = [one["name"] for one in agent.ls(sub)]
        assert names == [], names
        # 逐级上退：sub2 -> sub1 -> data，每一级都能列出目录
        up = sub
        for _ in range(2):
            up = os.path.dirname(up)
            assert os.path.isdir(up), up
            assert isinstance(agent.ls(up), list)
        assert os.path.normcase(up) == os.path.normcase(base)
        # 目录的 STAT 必须报 dir=True（客户端靠它判断「能不能进」）
        assert agent.stat(base)["dir"] is True
        # 不存在的目录：LS 必须报错，而不是回一个空列表（否则界面会显示"空目录"）
        try:
            agent.ls(os.path.join(base, "no_such_dir"))
        except AgentError as exc:
            assert "not a directory" in str(exc) or "not found" in str(exc), str(exc)
        else:
            raise AssertionError("LS 一个不存在的目录居然成功")
        # ⑥ 目录下载：只在 Windows 上跑。remote_join 用反斜杠拼远端路径（远端永远是
        #    Windows），在 Linux 上把本地路径当远端根传进去会得到 \tmp\... 这种畸形路径——
        #    那是测试写法的问题，不是产品问题，所以非 Windows 跳过；递归逻辑本身由
        #    test_agent_file_ops 里的假 Agent 覆盖。
        if _sys.platform == "win32":
            with open(os.path.join(base, "1.bin"), "wb") as fh:
                fh.write(b"123")
            with open(os.path.join(base, "2.bin"), "wb") as fh:
                fh.write(b"45678")
            dest = os.path.join(work, "got")
            count, total = agent.download_dir(base, dest)
            assert (count, total) == (2, 8), (count, total)
            assert os.path.getsize(os.path.join(dest, "2.bin")) == 5
    finally:
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(5)
            except Exception:
                pass
        sess.stop()
        shutil.rmtree(work, ignore_errors=True)






def test_agent_download_guards():
    """下载护栏：远端大小变化要报错（不能静默给截断文件）、子目录读不到要跳过并记账。

    两条都是「看起来成功、实际数据不对」的类型，最难被用户发现，所以单独锁住。
    """
    import shutil
    import tempfile

    from oseasy_toolkit.features.agent.client import Agent, AgentError

    class _Changing(object):
        """远端文件在下载途中变大：快照 size=5，实际下完是 5，真实大小 9。"""

        def stat(self, path):
            # 界面给的快照是 5（调用方显式传 size=5），此刻远端实际已是 9
            return {"path": path, "size": 9, "ticks": 0, "dir": False}

        def get_chunk(self, path, offset, length):
            return b"x" * min(length, 5 - offset)

        def size_of(self, path):
            return self.stat(path)["size"]

    work = tempfile.mkdtemp(prefix="oseasy_dlchk_")
    try:
        target = os.path.join(work, "grow.bin")
        agent = _Changing()
        try:
            Agent.download(agent, "C:/grow.bin", target, size=5)
        except AgentError as exc:
            assert "发生变化" in str(exc), str(exc)
        else:
            raise AssertionError("远端变大却没报错（会给出截断文件）")
        assert not os.path.exists(target), "复核失败时必须删掉半成品"

        # verify=False 时不做复核（目录下载用这条路，几千个文件不该翻倍往返）
        agent2 = _Changing()
        agent2.stat = lambda path: {"path": path, "size": 5, "ticks": 0,
                                   "dir": False}
        got = Agent.download(agent2, "C:/x.bin", target, size=5, verify=False)
        assert got == 5 and os.path.isfile(target)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    # 子目录读不到：跳过、继续下载其余部分、把跳过的目录记在 last_skipped
    tree = {
        "C:/root": [{"name": "ok.txt", "size": 2, "ticks": 0, "dir": False},
                    {"name": "denied", "size": 0, "ticks": 0, "dir": True}],
    }

    class _Partial(object):
        def __init__(self):
            self.last_skipped = []

        def ls(self, path):
            key = path.replace(chr(92), "/")
            if key == "C:/root/denied":
                raise AgentError("拒绝访问")
            return list(tree.get(key, []))

        def download(self, remote, local, size=None, progress=None, cancel=None,
                     verify=True):
            with open(local, "wb") as fh:
                fh.write(b"y" * (size or 0))
            return size or 0

    out = tempfile.mkdtemp(prefix="oseasy_partial_")
    try:
        count, total = Agent.download_dir(_Partial(), "C:/root", out)
        assert (count, total) == (1, 2), (count, total)
        assert os.path.isfile(os.path.join(out, "ok.txt"))
    finally:
        shutil.rmtree(out, ignore_errors=True)






def test_icon_pipeline():
    """图标管线：PNG 编码器正确、类型键映射正确、非 Windows 优雅退化。

    真机链路（SHGetFileInfoW → GetIconInfo → GetDIBits → PNG）只能在 Windows 上验，
    由 .github/workflows/win-icon-probe.yml 负责；这里锁住不依赖平台的部分。
    """
    import struct
    import zlib

    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.icons import _key_of
    from oseasy_toolkit.core import png
    from oseasy_toolkit.platform.win import shell_icons

    # ① 编码器：签名 / IHDR / IDAT 可解回原像素
    pixels = bytes((255, 0, 0, 255, 0, 255, 0, 128,
                    0, 0, 255, 0, 9, 9, 9, 255))
    data = png.encode_rgba(2, 2, pixels)
    assert data[:8] == png.SIGNATURE
    pos, idat, dims = 8, b"", None
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            dims = struct.unpack(">II", payload[:8])
        elif kind == b"IDAT":
            idat += payload
        pos += 12 + length
    assert dims == (2, 2), dims
    raw = zlib.decompress(idat)
    # 每行前面有 1 个 filter 字节（0 = None）：一行的字节数 = 宽*4 + 1
    assert len(raw) == 2 * (2 * 4 + 1), len(raw)
    assert raw[0] == 0 and raw[9] == 0, (raw[0], raw[9])
    assert raw[1:5] == bytes((255, 0, 0, 255))        # 第 1 行第 1 像素
    assert raw[5:9] == bytes((0, 255, 0, 128))        # 第 1 行第 2 像素
    assert raw[10:14] == bytes((0, 0, 255, 0))        # 第 2 行第 1 像素（全透明）
    # 非法输入必须抛错（图标坏掉可以退化成没图标，但不能画出花屏）
    for bad in ((0, 2, b""), (2, 2, b"abc"), (-1, 1, b"")):
        try:
            png.encode_rgba(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError("非法输入没有报错: %r" % (bad,))

    # ② 类型键：目录单独一个键，扩展名小写，开头的点不算扩展名
    assert _key_of({"name": "a.TXT"}) == ".txt"
    assert _key_of({"name": "noext"}) == ""
    assert _key_of({"name": ".gitignore"}) == ""
    assert _key_of({"name": "dir", "dir": True}) == shell_icons.DIR_KEY
    assert _key_of({}) == ""

    # ③ 非 Windows 上必须「能用但没有图标」，不能抛异常
    if sys.platform != "win32":
        assert shell_icons.available() is False
        assert shell_icons.icon_png(".txt") == b""
        assert shell_icons.small_icon_size() >= 1







def test_folder_icon_strategy():
    """目录图标不能传空路径：真机上空路径会让 shell 返回盘符图标。

    GitHub windows-latest 实测（run 47136641725）：
      "" + DIRECTORY        -> 404 字节、65 色、yellow_ratio 0.0（盘符/Logo 图标）
      "C:" + 反斜杠 + DIRECTORY -> 完全相同的 404/65/0.0（说明空路径等价于盘根）
      "folder" + DIRECTORY  -> 604 字节、148 色、yellow_ratio 1.0（黄色文件夹）
      C:\\Windows 真实目录   -> 604/148/1.0
    所以这里锁住两件事：**不给目录传空路径**、**DIR_KEY 走 folder_icon_png**。
    """
    from oseasy_toolkit.platform.win import shell_icons

    # ① 候选路径表里不能有空串（空串就是这次的 bug 源头）
    assert shell_icons.FOLDER_PATHS, "文件夹图标的候选路径不能为空"
    for key in shell_icons.FOLDER_PATHS:
        assert key and key.strip(), repr(key)

    # ② 记下 folder_icon_png 实际传下去的每一个路径，必须都非空
    calls = []
    real_for = shell_icons.icon_png_for

    def spy(path, is_dir=False, use_attributes=True):
        calls.append({"path": path, "is_dir": is_dir, "attr": use_attributes})
        return b"PNG"

    shell_icons.icon_png_for = spy
    try:
        data = shell_icons.folder_icon_png()
    finally:
        shell_icons.icon_png_for = real_for
    assert data == b"PNG"
    assert calls, "没有尝试任何路径"
    for one in calls:
        assert one["path"].strip(), "给目录传了空路径（会拿到盘符图标）: %r" % one
        assert one["is_dir"] is True, one

    # ③ DIR_KEY 必须走 folder_icon_png，而不是通用文件那条路
    shell_icons.clear_cache()
    hits = []
    real_folder = shell_icons.folder_icon_png
    shell_icons.folder_icon_png = lambda: hits.append(1) or b"DIRPNG"
    try:
        assert shell_icons.icon_png(shell_icons.DIR_KEY) == b"DIRPNG"
    finally:
        shell_icons.folder_icon_png = real_folder
        shell_icons.clear_cache()
    assert hits, "DIR_KEY 没有走 folder_icon_png"

    # ④ 文件那条路仍要带 USEFILEATTRIBUTES（不碰磁盘，远端文件本机不存在）
    file_calls = []

    def spy_file(path, is_dir=False, use_attributes=True):
        file_calls.append((path, is_dir, use_attributes))
        return b"F"

    shell_icons.icon_png_for = spy_file
    try:
        shell_icons.clear_cache()
        assert shell_icons.icon_png(".txt") == b"F"
    finally:
        shell_icons.icon_png_for = real_for
        shell_icons.clear_cache()
    assert file_calls == [("x.txt", False, True)], file_calls






def test_remote_parent_boundary():
    """「上一级」的边界：盘根与 UNC 共享都要停下来，且再点不变（幂等）。

    现场问题：文件浏览里连点「上一层」，UNC 路径会越过共享退成单个反斜杠，
    而单个反斜杠不是合法远端路径——PowerShell 当它是「当前驱动器根」，
    于是从目标共享目录莫名掉到 C 盘根，并且再也回不去。
    """
    from oseasy_toolkit.features.agent.paths import remote_parent

    bs = chr(92)
    drive = "C:" + bs
    unc = bs * 2 + "10.13.0.5" + bs + "C$"

    # ① 盘符路径：逐级向上，最终停在盘根
    path = "C:" + bs + "Windows" + bs + "Temp"
    walked = [path]
    for _ in range(8):
        nxt = remote_parent(walked[-1])
        walked.append(nxt)
        if nxt == walked[-2]:
            break
    assert walked[-1] == drive, walked
    assert remote_parent(drive) == drive, "盘根必须幂等"
    assert walked.count(drive) >= 2, walked

    # ② UNC：共享就是边界，绝不能退到 host 或单个反斜杠
    path = unc + bs + "Windows" + bs + "System32"
    walked = [path]
    for _ in range(8):
        nxt = remote_parent(walked[-1])
        walked.append(nxt)
        if nxt == walked[-2]:
            break
    assert walked[-1] == unc, walked
    assert remote_parent(unc) == unc, "共享层必须幂等"
    for step in walked:
        assert step.startswith(bs * 2) or step == bs, step
        assert step != bs, "退到了单个反斜杠（旧 bug）: %s" % walked

    # ③ 共享根下的第一层，一步就回到共享
    assert remote_parent(unc + bs + "data") == unc
    # ④ 空/根输入不炸
    assert remote_parent("") == bs
    assert remote_parent(bs) == bs
    # ⑤ 正斜杠写法等价（远端是 Windows，但用户可能粘 / 分隔的路径）
    assert remote_parent("C:/Windows/System32") == "C:" + bs + "Windows"







def test_path_logic_is_shared():
    """路径逻辑必须只有一份：两种模式（PS / Python）共用客户端那套。

    为什么锁这条：Agent 有两份独立的目标端实现，历史上多次出现「改了 PS 忘了
    Python」。路径拼接/上一级这类逻辑一旦被抄进模板，两种模式的行为就会重新分叉。
    本测试断言 remote_parent 在全仓库只有 paths.py 一个定义，且两个模板都没有碰它。
    """
    import io as _io

    pkg = os.path.join(ROOT, "oseasy_toolkit")
    definitions = []
    for base, _dirs, files in os.walk(pkg):
        for name in files:
            if not name.endswith(".py"):
                continue
            path = os.path.join(base, name)
            try:
                text = _io.open(path, encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            if "def remote_parent(" in text:
                definitions.append(os.path.relpath(path, ROOT).replace(os.sep, "/"))
    assert definitions == ["oseasy_toolkit/features/agent/paths.py"], definitions

    # 两个目标端模板都不许自己算父目录
    for name in ("templates.py", "templates_py.py"):
        path = os.path.join(pkg, "features", "agent", name)
        text = _io.open(path, encoding="utf-8").read()
        assert "remote_parent" not in text, "%s 不该碰父目录逻辑" % name

    # GUI 是唯一调用方（两种模式都走它）
    gui_path = os.path.join(pkg, "app", "gui", "pages", "mmpc9030", "agent",
                            "files.py")
    gui = _io.open(gui_path, encoding="utf-8").read()
    assert "S.remote_parent(" in gui, "文件浏览页应调用共享的 remote_parent"


def test_agent_multi_session_ports():
    """多目标同时投放：自动端口必须互不相同；手填端口被占用要自动让开。

    这条守的是实机 bug：自动端口曾经优先 8080/4444，而 Windows 的 SO_REUSEADDR
    允许抢占已监听的端口，于是第二台设备绑到了同一个端口 —— 只有一台能连上。
    """
    import socket

    from oseasy_toolkit.features.agent.session import AgentSession

    logs = []
    sessions = []
    try:
        for _index in range(3):
            sess = AgentSession(bind="127.0.0.1", accept_timeout=5,
                                on_log=lambda text, tag="info": logs.append(text))
            sess.start("127.0.0.1")
            sessions.append(sess)
        ports = [(one.http_port, one.rev_port) for one in sessions]
        flat = [port for pair in ports for port in pair]
        assert len(set(flat)) == len(flat), ("端口撞了", ports)
        # 脚本里嵌的必须是真实反连端口（先绑定、后生成，才可能一致）
        scripts = [one.script_srv.routes.get(one.script_path, b"") for one in sessions]
        for sess, body in zip(sessions, scripts):
            assert str(sess.rev_port).encode() in body, (sess.rev_port, body[:200])
    finally:
        for one in sessions:
            one.stop()

    # 手填端口被占：换一个系统端口继续，并在日志里说明
    blocker = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    blocker.bind(("127.0.0.1", 0))
    blocker.listen(1)
    busy = blocker.getsockname()[1]
    logs = []
    sess = AgentSession(bind="127.0.0.1", rev_port=busy, accept_timeout=5,
                        on_log=lambda text, tag="info": logs.append(text))
    try:
        ports = sess.start("127.0.0.1")
        assert ports["rev"] != busy, ports
        assert any("被占用" in one for one in logs), logs
    finally:
        sess.stop()
        blocker.close()


def test_dropfiles_queue_behaviour():
    """拖放：路径只进队列、由 Tk 侧取走；非 Windows 明确不可用。

    实机 bug 是「拖文件进来直接闪退」：旧实现窗口过程里直接调 widget.after()，
    等于在 Tk 自己的消息循环中途再进 Tcl，进程被 Tcl abort 掉。现在窗口过程只入队。
    """
    from oseasy_toolkit.platform.win import dropfiles

    drops = dropfiles.DropQueue()
    assert drops.take() == []
    assert drops.put(["C:" + chr(92) + "a.txt"]) == 1
    assert drops.put([None, ""]) == 0          # 空路径不进队列
    assert drops.take() == ["C:" + chr(92) + "a.txt"]
    assert drops.take() == []
    drops.put(["x", "y"])
    drops.put(["z"])
    assert drops.take() == ["x", "y", "z"]     # 积压一次取走

    # 轮询间隔、统计项都要在（诊断闪退时靠它判断是不是拖放触发的）
    assert dropfiles.POLL_MS >= 50
    stats = dropfiles.stats()
    assert set(stats) >= {"drops", "paths", "errors", "last_error"}, stats

    if __import__("sys").platform != "win32":
        class _Widget(object):
            def winfo_toplevel(self):
                return self

            def winfo_id(self):
                return 1

        assert dropfiles.available() is False
        assert dropfiles.enable(_Widget(), lambda paths: None) is False
        assert dropfiles.disable(_Widget()) is False
