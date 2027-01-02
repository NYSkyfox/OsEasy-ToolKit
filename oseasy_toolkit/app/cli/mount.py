# -*- coding: utf-8 -*-
"""mount：把网络驱动器挂到本机（远端挂载落地端，1.33.0）。

只有「管理共享」（admin_share）能在目标机上独立完成——它是一条 net use。
smb_share / webdav 要先在目标机建临时共享、起 WebDAV 端点、动 WebClient 注册表，
那是"本机跑的一整套流程"（依赖 Agent 通道），不属于远端能做的事，这里直接说清。
"""
from __future__ import annotations

import json

from oseasy_toolkit.domain import netdrive
from oseasy_toolkit.features.mount.service import MountService


def cmd_mount(args):
    service = MountService(agent=None, on_log=lambda text, tag="info": print(text))
    if getattr(args, "unmount", False):
        ok, note = service.unmount()
        print(note)
        if getattr(args, "json", False):
            print(json.dumps({"ok": bool(ok), "note": note}, ensure_ascii=False))
        return 0 if ok else 1
    method = getattr(args, "method", "admin_share")
    if method != "admin_share":
        print("方案 %s 要本机 Agent（建临时共享 / 起 WebDAV 端点 / 改 WebClient），"
              "不能在远端执行；请在目标机上直接运行工具箱的「挂载」页" % method)
        return 2
    target = (getattr(args, "target", "") or "").strip()
    if not target:
        print("需要 --target：目标机地址，如 10.13.0.5")
        return 2
    target_drive = (getattr(args, "target_drive", "")
                    or netdrive.DEFAULT_TARGET_DRIVE)
    ok, note = service.mount(method, target, getattr(args, "drive", "Z:"),
                             user=getattr(args, "user", ""),
                             password=getattr(args, "password", ""),
                             target_drive=target_drive)
    print(note)
    if getattr(args, "json", False):
        print(json.dumps({"ok": bool(ok), "note": note,
                          "drive": getattr(args, "drive", ""),
                          "target_drive": netdrive.normal_target_drive(target_drive)
                                          or target_drive},
                         ensure_ascii=False))
    return 0 if ok else 1


__all__ = ["cmd_mount"]
