# -*- coding: utf-8 -*-
"""远端执行：任务、部署包、执行方（1.30.0）。

这里的「远端」用一个把 Windows 风格路径映射到本地临时目录的假 Agent 来扮演：
它真的会执行命令、真的会解压、真的会跑一份 main.py —— 所以这条用例覆盖的是
「部署 → 任务 → 执行 → 取结果 → 校验 nonce」整条链路，而不是打桩断言。
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

from oseasy_toolkit.features.remote import deploy as DEPLOY
from oseasy_toolkit.features.remote import task as TASK
from oseasy_toolkit.features.remote.executor import Executor


class _LocalAgent(object):
    """把远端路径映射到本地目录，并用真实子进程执行命令的假 Agent。"""

    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.host = "FAKE-PC"

    def _local(self, remote):
        path = str(remote or "").replace("\\", "/")
        root = self.root.replace("\\", "/").rstrip("/")
        # 已经是本根目录下的真实路径：原样返回。
        # 缺这一步时，"C:\\...\\Temp\\oe_rt" 会被再拼一次根目录，Windows 上直接撞
        # 260 字符路径上限（Linux 上只是多一层不存在的目录）。
        if path == root or path.startswith(root + "/"):
            return path
        if path[:2].upper() == "C:":
            path = root + path[2:]
        return path

    def exec_cmd(self, cmd):
        text = str(cmd or "")
        real_root = self.root
        # %TEMP% 是部署器问「往哪放」的入口：假目标机给出自己的根目录
        if "echo %TEMP%" in text:
            return self.root + "\n"
        # 命令里的路径是 Windows 写法；在这个假目标机上换成 POSIX 再跑。
        # C: 盘（含 C:\\Windows\\Temp）整体映射到 self.root。
        real = text.replace("\\", "/")
        real = real.replace("C:/Windows/Temp", self.root + "/_wintemp")
        real = real.replace("C:/", self.root + "/")
        # 这台「假目标机」只有 python3：把命令里的 python 调用换掉，
        # 相当于 Windows 上 python 就在 PATH 里（真实场景）。
        if shutil.which("python") is None:
            real = real.replace("python -c", "python3 -c")
            real = real.replace('python "', 'python3 "')
        proc = subprocess.run(real, shell=True, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, cwd=self.root)
        return proc.stdout.decode("utf-8", "replace")

    def put_file(self, local, remote, progress=None, cancel=None):
        dst = self._local(remote)
        parent = os.path.dirname(dst)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        if str(remote).endswith("oe_task.json"):
            # 真实目标机是 Windows，cwd 直接可用；这台假目标机要把 cwd 换成本地路径
            import json
            with open(local, "r", encoding="utf-8") as fh:
                task = json.load(fh)
            if task.get("cwd"):
                task["cwd"] = self._local(task["cwd"])
            with open(local, "w", encoding="utf-8") as fh:
                json.dump(task, fh, ensure_ascii=False, indent=2)
        shutil.copyfile(local, dst)
        return os.path.getsize(dst)

    def stat(self, remote):
        path = self._local(remote)
        if not os.path.exists(path):
            from oseasy_toolkit.features.agent.client import AgentError
            raise AgentError("not found: " + str(remote))
        return {"path": str(remote), "size": 0 if os.path.isdir(path)
                else os.path.getsize(path), "ticks": 0,
                "dir": os.path.isdir(path)}

    def download(self, remote, local, size=None, progress=None, cancel=None,
                 verify=True):
        shutil.copyfile(self._local(remote), local)
        return os.path.getsize(local)


def test_remote_task_roundtrip():
    """任务 JSON 能被远端执行并产出结果（用 selftest 这条最快的 CLI）。"""
    task = TASK.make_task(["selftest"])
    assert task["kind"] == "toolkit-cli" and task["argv"] == ["selftest"], task
    res = TASK.run_task(task, on_log=lambda *a, **k: None)
    assert res["rc"] == 0, (res["rc"], res["stderr"][-300:])
    assert "selftest OK" in res["stdout"], res["stdout"][-200:]
    assert res["elapsed_ms"] >= 0


def test_remote_bundle_contents():
    """精简包必须含 main.py 与包的源码，且不含测试/文档（体积要能走反连通道）。"""
    data = DEPLOY.bundle_bytes("9.9.9")
    assert data[:2] == b"PK", data[:2]
    import io as _io
    import zipfile
    names = zipfile.ZipFile(_io.BytesIO(data)).namelist()
    assert "main.py" in names, names[:5]
    assert "oseasy_toolkit/features/remote/task.py" in names
    assert DEPLOY.VER_NAME in names
    assert not any(one.startswith(("tests/", "docs/")) for one in names), names[:5]
    assert len(data) < 8 * 1024 * 1024, len(data)


def test_remote_executor_local():
    """执行方在本机模式：跑同一份 CLI，返回 rc/stdout/where。"""
    ex = Executor()
    assert ex.describe() == "本机"
    res = ex.run(["selftest"])
    assert res["rc"] == 0 and "selftest OK" in res["stdout"], res
    assert res["where"] == "本机"


def test_remote_executor_over_agent():
    """完整链路：部署 → 上传任务 → 远端 remote-run → 取回结果 → nonce 校验。"""
    root = tempfile.mkdtemp(prefix="oe_remote_")
    agent = _LocalAgent(root)
    ex = Executor().set_remote(agent, "FAKE-PC")
    assert ex.remote and ex.describe().startswith("远端")
    logs = []
    res = ex.run(["selftest"], on_log=lambda t, tag="info": logs.append(t))
    assert res["rc"] == 0, (res["rc"], res["stderr"][-400:], logs[-5:])
    assert "selftest OK" in res["stdout"], res["stdout"][-300:]
    assert any("上传工具箱精简包" in one for one in logs), logs[:5]
    # 部署产物确实落在「目标机」上：main.py + 版本标记
    base = os.path.join(root, DEPLOY.REMOTE_SUBDIR)
    assert os.path.isfile(os.path.join(base, "main.py")), base
    assert os.path.isfile(os.path.join(base, DEPLOY.VER_NAME)), base
    # 第二次复用它，不再上传（日志里应出现「直接复用」）
    logs2 = []
    res2 = ex.run(["selftest"], on_log=lambda t, tag="info": logs2.append(t))
    assert res2["rc"] == 0
    assert any("直接复用" in one for one in logs2), logs2[:5]

