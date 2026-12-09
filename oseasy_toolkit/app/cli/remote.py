# -*- coding: utf-8 -*-
"""CLI：remote-run（在目标机上执行一条工具箱 CLI 任务，1.30.0）。

这个子命令是「远端执行」的落地端：工具箱被投放到目标机后，由它读任务文件、
起子进程跑真正的功能，再把 rc/stdout/stderr 写成结果文件。
"""
from __future__ import annotations

import os

from oseasy_toolkit.app.cli.shared import _log
from oseasy_toolkit.features.remote import task as TASK


def cmd_remote_run(args):
    """执行任务文件并写结果；退出码 = 子进程退出码（0 表示功能本身成功）。"""
    path = args.task
    if not path or not os.path.isfile(path):
        _log("找不到任务文件：%r" % (path,), "err")
        return 2
    try:
        task = TASK.read_json(path)
    except Exception as exc:            # noqa: BLE001
        _log("任务文件不是合法 JSON：%s" % exc, "err")
        return 2
    result = TASK.run_task(task, on_log=_log)
    out = args.out or os.path.join(os.path.dirname(os.path.abspath(path)),
                                   TASK.RESULT_FILE)
    try:
        TASK.write_json(out, result)
    except Exception as exc:            # noqa: BLE001
        _log("写结果文件失败：%s" % exc, "err")
        return 2
    _log("结果已写入 %s" % out, "info")
    return 0 if result.get("rc") == 0 else 1


__all__ = ["cmd_remote_run"]

