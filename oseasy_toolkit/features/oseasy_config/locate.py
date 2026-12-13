# -*- coding: utf-8 -*-
"""安装目录定位：先问服务，再问进程，最后才认「未知」（1.43.1）。

为什么要多级：本工具经常跑在**不是**默认安装路径的机器上（换盘、绿色部署、只装了
学生端没装完整套件）。固定目录列表猜不到，但服务与进程一定知道自己在哪：

1. 服务优先：`sc qc <名字>` 的 BINARY_PATH_NAME 就是厂商自己注册的落地位置；
   从 MMPC 开始问，问不到再问名单里的其它服务；
2. 进程其次：服务一个都没有（服务未注册、权限不足、被停用），就看 OsEasy 进程的
   镜像路径，取同目录；
3. 都没有：返回未知，由界面写「未知」，不做猜测。

纯 IO 但无副作用；服务查询与进程枚举都可注入，非 Windows 上也能确定性测试。
"""
from __future__ import annotations

import os
import re

from oseasy_toolkit.config import oseasy as CONF
from oseasy_toolkit.platform import psapi as PSAPI
from oseasy_toolkit.platform.win import scm as SCM

#: 先问这些服务的落地位置（顺序即优先级）
SERVICES = (CONF.SERVICE_MMPC,
            "OsEasyMMPC", "MMPCServer", "MPCService")

#: 服务都没有时看这些进程的镜像路径（顺序即优先级）
PROCESSES = (CONF.EXE_MMPC, CONF.EXE_STUDENT, CONF.EXE_TEACHER,
             CONF.EXE_MULTICLIENT, CONF.EXE_SCREENRENDER)

UNKNOWN = "未知"


def dir_of_exe(path):
    """可执行文件路径 -> 所在目录。容忍引号、`\\??\\` 前缀与启动参数。"""
    text = (path or "").strip().strip('"')
    if not text:
        return ""
    if text.startswith("\\??\\"):
        text = text[4:]
    match = re.match(r'"([^"]+\.exe)"', text, re.I) or \
        re.match(r"(.+?\.exe)", text, re.I)
    if match:
        text = match.group(1).strip('"')
    folder = os.path.dirname(text)
    return folder if folder and folder != text else ""


def from_services(names=SERVICES, query=None):
    """按名字顺序问服务的落地位置；返回 {"dir", "source"}，都没有时 dir 为空。"""
    query = query or SCM.binary_path
    for name in names:
        folder = dir_of_exe(query(name))
        if folder:
            return {"dir": folder, "source": "服务 %s" % name}
    return {"dir": "", "source": ""}


def from_processes(names=PROCESSES, image_paths=None):
    """按名字顺序在进程镜像路径里找同名 exe，取所在目录。"""
    # 内置 psutil 可用时不必再走 ctypes；两者给的形状一致（{pid: 路径}）
    table = image_paths() if image_paths is not None else PSAPI.exe_map()
    paths = [path for path in (table or {}).values() if path]
    for name in names:
        for path in paths:
            if os.path.basename(str(path)).lower() == name.lower():
                folder = dir_of_exe(path)
                if folder:
                    return {"dir": folder, "source": "进程 %s" % name}
    return {"dir": "", "source": ""}


def locate(sc_query=None, image_paths=None, services=SERVICES, names=PROCESSES):
    """三级定位：服务 -> 进程 -> 未知。返回 {"dir", "source"}。"""
    found = from_services(services, sc_query)
    if found.get("dir"):
        return found
    found = from_processes(names, image_paths)
    if found.get("dir"):
        return found
    return {"dir": "", "source": UNKNOWN}


__all__ = ["SERVICES", "PROCESSES", "UNKNOWN", "dir_of_exe", "from_services",
           "from_processes", "locate"]
