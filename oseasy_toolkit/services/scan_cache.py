# -*- coding: utf-8 -*-
"""局域网扫描结果缓存：把上一次扫描结果落盘，下次打开扫描页直接读取。

设计原则：
  * 只缓存展示数据，不缓存任何凭据；
  * 文件损坏 / 版本不符 / 缺字段时静默忽略，不阻塞界面；
  * 路径可用环境变量 OSEASY_CACHE_DIR 覆盖（便于测试与便携部署）。
"""
from __future__ import annotations

import errno
import json
import os
import tempfile
import time

CACHE_VERSION = 2
FILENAME = "scan_cache.json"
PARAM_KEYS = ("cidr", "mode", "timeout", "workers")


def cache_dir():
    d = os.environ.get("OSEASY_CACHE_DIR")
    if d:
        return d
    return os.path.join(os.path.expanduser("~"), ".oseasy_toolkit")


def cache_path():
    return os.path.join(cache_dir(), FILENAME)


def _atomic_write(path, text):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    fd, tmp = tempfile.mkstemp(dir=folder or ".", prefix=".scan_cache_", text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def load():
    """读取缓存；不存在 / 损坏 / 版本不符时返回 None。"""
    try:
        with open(cache_path(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get("version") != CACHE_VERSION:
        return None
    rows = data.get("rows")
    if not isinstance(rows, list):
        return None
    clean = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        ip = row.get("ip")
        if not isinstance(ip, str) or not ip:
            continue
        rec = dict(row)
        rec.setdefault("mac", None)
        rec.setdefault("rtt_ms", None)
        rec.setdefault("kind", "online")
        rec.setdefault("label", "")
        rec.setdefault("evidence", [])
        rec.setdefault("detail", "")
        rec.setdefault("ports", {})
        rec.setdefault("mmpc", None)
        rec.setdefault("liss", None)
        rec.setdefault("confidence", "")
        if not isinstance(rec["evidence"], list):
            rec["evidence"] = []
        if not isinstance(rec["ports"], dict):
            rec["ports"] = {}
        clean.append(rec)
    data["rows"] = clean
    data["count"] = len(clean)
    return data


def save(rows, cidr="", mode="", timeout=0.7, workers=64, extra=None):
    """保存一次扫描结果；返回写盘路径（失败抛 OSError，由调用方兜底）。"""
    data = {
        "version": CACHE_VERSION,
        "ts": int(time.time()),
        "saved_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "cidr": cidr or "",
        "mode": mode or "",
        "timeout": timeout,
        "workers": workers,
        "count": len(rows),
        "rows": rows,
    }
    if extra:
        data.update(extra)
    path = cache_path()
    _atomic_write(path, json.dumps(data, ensure_ascii=False, indent=1))
    return path


def clear():
    """删除缓存文件；返回是否「已保证没有缓存」。

    文件本来就不存在时也算成功（目标状态已达成），其它 OSError（权限/占用）返回 False。
    """
    try:
        os.unlink(cache_path())
    except OSError as exc:
        return exc.errno == errno.ENOENT
    return True


def settings():
    """上次使用的扫描参数；无缓存返回空 dict。"""
    data = load()
    if not data:
        return {}
    return dict((k, data[k]) for k in PARAM_KEYS if data.get(k))


def describe(data):
    """一行人类可读摘要，用于状态栏。"""
    if not data:
        return ""
    return "%s 扫描 %d 台（%s / %s）" % (
        data.get("saved_at", "?"), data.get("count", 0),
        data.get("cidr") or "?", data.get("mode") or "?")
