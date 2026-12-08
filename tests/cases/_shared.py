# -*- coding: utf-8 -*-
"""跨主题共用的小工具：假 UDP 回显、ARP 邻居解析、挂载用例包装。

三个模块（protocol / catalog / scanning）都要发一条报文并收回应答，ARP 与 GUI
侧都要挑本机网卡，所以这几个 helper 提到这里，避免复制三份。
"""
from __future__ import annotations

from __future__ import annotations
import ast
import os
import socket
import subprocess
import sys
import threading
import time

#: 仓库根（本文件在 tests/cases/ 下，往上三层）
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
SAMPLE = os.environ.get("OSESAMPLE", "/opt/dockers/ghidra/ghidra/samples/os-easy")

__all__ = ["ROOT", "SAMPLE", "_udp_echo", "_own_nodes",
           "_mount_domain", "_mount_webdav", "_mount_probe",
           "_mount_service_webdav", "_mount_webclient_policy",
           "_mount_webdav_prefix"]





def _udp_echo(port, reply, host="127.0.0.1"):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((host, port))
    sock.settimeout(6)
    out = {"data": None}

    def run():
        try:
            data, peer = sock.recvfrom(4096)
            out["data"] = data
            sock.sendto(reply, peer)
        except OSError:
            pass
        finally:
            sock.close()
    th = threading.Thread(target=run, daemon=True)
    th.start()
    return out, th




def _own_nodes(owner, ast_mod):
    """owner 自身作用域的节点（不深入嵌套函数/类）。"""
    out = []
    stack = list(ast_mod.iter_child_nodes(owner))
    while stack:
        node = stack.pop()
        out.append(node)
        if isinstance(node, (ast_mod.FunctionDef, ast_mod.AsyncFunctionDef, ast_mod.ClassDef)):
            continue
        stack.extend(ast_mod.iter_child_nodes(node))
    return out




def _mount_domain():
    import mount_cases
    mount_cases.test_netdrive_domain()




def _mount_webdav():
    import mount_cases
    mount_cases.test_webdav_endpoint()




def _mount_probe():
    import mount_cases
    mount_cases.test_mount_service_probe()




def _mount_service_webdav():
    import mount_cases
    mount_cases.test_mount_service_webdav()




def _mount_webclient_policy():
    import mount_cases
    mount_cases.test_mount_webclient_and_policy()




def _mount_webdav_prefix():
    import mount_cases
    mount_cases.test_mount_webdav_prefix_and_proxy()
