# -*- coding: utf-8 -*-
"""执行方（Executor）：同一个 run(argv)，本机跑还是远端跑由顶部全局栏决定（1.30.0）。

为什么以「main.py 的 argv」为唯一契约：工具箱每条功能都有 CLI 子命令，远端跑同一份
代码就等价于「在那边点了一次同样的功能」，不需要为每个功能写一份远端实现。

两条路径：
  本机：子进程跑 [sys.executable, main.py] + argv（cwd=仓库根）
  远端：确保目标机有工具箱 → 上传任务 JSON → 远端跑 main.py remote-run →
        取回结果 JSON（rc/stdout/stderr），产物文件按需再 GETB
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import uuid

from oseasy_toolkit.features.remote import deploy as DEPLOY
from oseasy_toolkit.features.remote import task as TASK


#: 按目标串行：任务/结果文件都是固定名（oe_task.json / oe_result.json），
#: 同一目标并发跑两条必然串台（A 读到 B 的结果）
_LOCKS = {}
_LOCKS_GUARD = threading.Lock()


def _target_lock(key):
    with _LOCKS_GUARD:
        lock = _LOCKS.get(key)
        if lock is None:
            lock = _LOCKS[key] = threading.Lock()
        return lock


class Executor(object):
    """本机 / 远端执行方。线程安全性：由调用方保证（页面都走后台任务）。"""

    def __init__(self, app=None, on_log=None):
        self.app = app
        self.on_log = on_log
        self.agent = None
        self.label = ""

    # ------------------------------------------------------------------ 状态
    @property
    def remote(self):
        return self.agent is not None

    def describe(self):
        return ("远端：" + self.label) if self.remote else "本机"

    def set_remote(self, agent, label=""):
        self.agent = agent
        self.label = label or (getattr(agent, "host", "") or "远端")
        return self

    def clear(self):
        self.agent = None
        self.label = ""

    # ------------------------------------------------------------------ 执行
    def run(self, argv, on_log=None, timeout_s=None):
        """同步执行；返回 {"rc","stdout","stderr","elapsed_ms","where"}。"""
        say = on_log or self.on_log or (lambda text, tag="info": None)
        argv = [str(one) for one in (argv or [])]
        if not argv:
            return {"rc": -1, "stdout": "", "stderr": "没有要执行的参数",
                    "elapsed_ms": 0, "where": self.describe()}
        if not self.remote:
            res = self._local(argv, say, timeout_s)
        else:
            res = self._remote(argv, say, timeout_s)
        res["where"] = self.describe()
        return res

    def run_async(self, argv, on_done=None, on_log=None, timeout_s=None):
        """后台执行（远端模式下的默认用法）：结果回主线程交给 on_done。

        页面只关心「发出去了没有 + 远端说了什么」，不需要同步等待；
        远端一次 CLI 可能跑几十秒，同步等会冻界面。
        """
        import threading

        def work():
            return self.run(argv, on_log=on_log, timeout_s=timeout_s)

        def runner():
            try:
                res = work()
            except Exception as exc:            # noqa: BLE001
                res = {"rc": -99, "stdout": "", "stderr": str(exc),
                       "elapsed_ms": 0, "where": self.describe()}
            if on_done is not None:
                try:
                    on_done(res)
                except Exception:               # noqa: BLE001
                    pass
            return res

        threading.Thread(target=runner, name="remote-exec", daemon=True).start()
        return True


    def _local(self, argv, say, timeout_s):
        timeout = int(timeout_s or TASK.DEFAULT_TIMEOUT_S)
        say("本机执行：main.py " + " ".join(argv), "info")
        task = TASK.make_task(argv, timeout_s=timeout)
        return TASK.run_task(task, on_log=say)

    def _remote(self, argv, say, timeout_s):
        """远端执行：同一目标按串行，避免任务/结果文件互相覆盖。"""
        key = self.label or (getattr(self.agent, "host", "") or "remote")
        lock = _target_lock(key)
        if not lock.acquire(blocking=False):
            return {"rc": -5, "stdout": "",
                    "stderr": "该目标上还有一条远端命令在跑（同一目标串行执行），稍后重试",
                    "elapsed_ms": 0}
        try:
            return self._remote_once(argv, say, timeout_s)
        finally:
            lock.release()

    def _remote_once(self, argv, say, timeout_s):
        agent = self.agent
        version = self._version()
        py = self._python_exe(agent)
        prepared = DEPLOY.ensure(agent, version=version, on_log=say, python=py)
        if not prepared.get("ok"):
            return {"rc": -2, "stdout": "",
                    "stderr": "远端部署失败：%s" % prepared.get("note", ""),
                    "elapsed_ms": 0}
        base = prepared["dir"]
        nonce = uuid.uuid4().hex
        task = TASK.make_task(argv, nonce=nonce, version=version,
                              cwd=base, timeout_s=timeout_s)
        local_task = os.path.join(DEPLOY._cache_dir(), TASK.TASK_FILE)
        TASK.write_json(local_task, task)
        remote_task = base + "\\" + TASK.TASK_FILE
        remote_out = base + "\\" + TASK.RESULT_FILE
        # 结果文件是固定名：先删掉上一次的。否则本次若在写结果前崩掉，
        # 取回的就是上一轮的旧文件（nonce 校验是事后补救，读到的已经是错的那份）。
        try:
            agent.op("RM", remote_out)
        except Exception:                   # noqa: BLE001 - 老脚本可能没有 RM
            pass
        agent.put_file(local_task, remote_task)
        cmd = ('%s "%s" remote-run "%s" --out "%s"'
               % (py, prepared["main"], remote_task, remote_out))
        say("远端命令：%s" % cmd, "dim")
        # 远端一次 CLI 最长 900 秒；客户端默认 30 秒 socket 超时会被误判断线，
        # 这里按任务超时给足等待时间（Agent.exec_cmd 会恢复原超时）。
        wait_s = float(timeout_s or TASK.DEFAULT_TIMEOUT_S) + 60.0
        try:
            out = agent.exec_cmd(cmd, timeout=wait_s)
        except TypeError:
            out = agent.exec_cmd(cmd)
        if (out or "").strip():
            say((out or "").strip(), "dim")
        local_out = os.path.join(DEPLOY._cache_dir(), TASK.RESULT_FILE)
        try:
            entry = agent.stat(remote_out)
            agent.download(remote_out, local_out, size=entry["size"])
            result = TASK.read_json(local_out)
        except Exception as exc:            # noqa: BLE001
            return {"rc": -3, "stdout": (out or ""),
                    "stderr": "取回结果失败：%s" % exc, "elapsed_ms": 0}
        if result.get("nonce") != nonce:
            return {"rc": -4, "stdout": "", "stderr": "结果 nonce 不匹配（可能被串话）",
                    "elapsed_ms": 0}
        say("远端返回 rc=%s，用时 %s ms"
            % (result.get("rc"), result.get("elapsed_ms")), "done"
            if result.get("rc") == 0 else "err")
        return result

    # ------------------------------------------------------------------ 细节
    def _version(self):
        try:
            from oseasy_toolkit.config.version_info import VERSION
            return VERSION
        except Exception:                   # noqa: BLE001
            return ""

    def _python_exe(self, agent):
        """目标机的 python 命令：按解释器偏好，最后兜底 py -3。"""
        try:
            if self.app is not None:
                from oseasy_toolkit.features.preferences import settings as prefs
                exe = (prefs.get("py_exe", "") or "").strip()
                if exe:
                    return '"%s"' % exe.strip('"')
        except Exception:                   # noqa: BLE001
            pass
        return "python"


__all__ = ["Executor"]
