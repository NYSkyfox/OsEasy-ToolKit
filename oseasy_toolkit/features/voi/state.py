# -*- coding: utf-8 -*-
"""VOI 状态聚合：首页一行摘要 + 页面整块快照。

首页要的是「一句话 + 不许耗时」：只读 OS 信息与客户端目录，驱动不在就直接写「未安装」。
页面要的是「能不能改、改到哪、补丁打了没、日志在哪」：把客户端目录、设备、服务、策略
配置、补丁状态、日志清单一次给全。两个入口分开，避免首页为了补一行字去扫日志目录。
"""
from __future__ import annotations

from oseasy_toolkit.domain import voi_os
from oseasy_toolkit.features.voi import logs
from oseasy_toolkit.features.voi import patch
from oseasy_toolkit.features.voi import policy
from oseasy_toolkit.features.voi import restore
from oseasy_toolkit.platform.win import elevate
from oseasy_toolkit.platform.win import voi_ctl

__all__ = ["snapshot", "summary", "mode_row"]


def summary(base=""):
    """首页用的一行摘要。返回 dict(ok/text/mode/count/edit/error)。

    「未安装」和「装了但驱动没就绪」必须分开：前者是机器不是 VOI 客户端，后者是服务没起，
    处理方式完全不同，首页那一格要能一眼分辨。
    """
    out = {"ok": False, "text": "", "mode": "", "count": 0, "edit": False,
           "error": "", "client_dir": ""}
    base = base or voi_ctl.client_dir()
    out["client_dir"] = base
    info = restore.read(base)
    if info["ok"]:
        parsed = info["info"]
        out["ok"] = True
        out["count"] = parsed.get("count", 0)
        first = (parsed.get("disks") or [{}])[0]
        out["mode"] = first.get("mode", "")
        out["edit"] = bool(parsed.get("edit_mode"))
        text = voi_os.describe(parsed)
        out["text"] = text
        return out
    if base:
        out["text"] = "读不到（%s）" % (info.get("error") or "驱动未就绪")
    else:
        out["text"] = "未安装 VOI 客户端"
    out["error"] = info.get("error") or ""
    return out


def mode_row(base=""):
    """首页「OsEasy 安装与版本」卡片里那一行要显示什么。"""
    info = summary(base)
    if info["ok"]:
        text = info["text"]
        if info["edit"]:
            text += " · 编辑模式"
        if info["count"] > 1:
            text += "（%d 盘）" % info["count"]
        return text
    return info["text"]


def snapshot(base=""):
    """页面用的整块快照（一次采集，页面自己决定怎么摆）。"""
    root = base or voi_ctl.client_dir()
    out = {"base": root, "privilege": "", "device": {}, "restore": {},
           "info": {}, "services": [], "policy": {}, "patch": {}, "logs": []}
    try:
        out["privilege"] = elevate.privilege()
    except Exception as exc:                          # noqa: BLE001 - 探测性质
        out["privilege"] = "%s: %s" % (type(exc).__name__, exc)
    ok, msg = voi_ctl.probe()
    out["device"] = {"ok": ok, "msg": msg}
    info = restore.read(root)
    out["restore"] = {"ok": info["ok"], "error": info["error"],
                       "size": len(info["raw"])}
    out["info"] = info["info"]
    out["services"] = voi_ctl.service_states()
    addr = policy.server_addr(root)
    ports, ports_err = voi_ctl.read_json(voi_ctl.client_file("ports.json", root))
    out["policy"] = {"addr": addr, "pending": policy.pending_restore(root),
                     "ports": ports or {}, "ports_error": ports_err}
    out["patch"] = patch.status(patch.default_path(root))
    out["logs"] = logs.log_files(root)
    return out
