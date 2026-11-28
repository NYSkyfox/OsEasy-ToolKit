# -*- coding: utf-8 -*-
"""界面偏好持久化（非敏感、非核心状态）。

只存"下次打开还要用"的小东西，比如 SYSTEM Agent 的 Python 解释器路径。
与扫描缓存共用 ~/.oseasy_toolkit 目录（OSEASY_CACHE_DIR 可覆盖），但独立文件：
清扫描缓存不应该顺手把偏好也清掉。

读写失败一律静默降级为空 dict —— 偏好丢了不影响任何功能，不能因此抛异常。
"""
from __future__ import annotations

import json
import os
import tempfile

from oseasy_toolkit.features.discovery.scan_cache import cache_dir

FILENAME = "prefs.json"


def pref_path():
    return os.path.join(cache_dir(), FILENAME)


def load():
    """读取偏好；不存在/损坏/非 dict 时返回空 dict。"""
    try:
        with open(pref_path(), "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(data):
    """原子写入；返回是否成功（失败不抛）。"""
    path = pref_path()
    folder = os.path.dirname(path)
    try:
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        fd, tmp = tempfile.mkstemp(dir=folder or ".", prefix=".prefs_", text=True)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, indent=1)
            os.replace(tmp, path)
        except Exception:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    except OSError:
        return False
    return True


def get(key, default=None):
    return load().get(key, default)


def put(key, value):
    data = load()
    data[key] = value
    return save(data)


__all__ = ["FILENAME", "pref_path", "load", "save", "get", "put"]