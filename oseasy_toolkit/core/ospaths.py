# -*- coding: utf-8 -*-
"""Os-Easy 安装位置的**探测逻辑**（值在 config/oseasy.py）。

分工：目录候选、文件名都在 config/oseasy.py（那是厂商事实表）；本模块只做
「哪一个真的存在」这种运行期判断，供补丁页、找教师 core.conf、播放器 ffmpeg 复用。

客观事实：教学系统的服务端/客户端都是 **32 位程序**，默认安装在
Program Files (x86) 下；运维口语里说的「装在 Program Files」指的就是那里。
64 位安装与 D: 盘安装是少数派，只作后备候选，不排到候选表前面，
否则现场探测会先命中错误目录。

历史遗留：这里的路径以前写成单反斜杠字面量（`\P`、`\O` 会被 Python 当成转义），
实际值是 C:Program Files (x86)Os-Easy… 这种畸形串。现在统一从 config 取，
并由 tests/smoke.py 断言不含控制字符。
"""
from __future__ import annotations

import os

from oseasy_toolkit.config import oseasy

#: 安装目录的最后一级（厂商目录 Os-Easy 之下）
INSTALL_DIRNAME = oseasy.INSTALL_DIRNAME

#: 厂商目录名
VENDOR_DIRNAME = oseasy.VENDOR_DIRNAME

#: 配置目录名：core.conf 在安装目录的这个子目录里（不是根目录）
SKIN_DIRNAME = oseasy.SKIN_DIRNAME

#: 配置文件名
CORE_CONF_NAME = oseasy.CORE_CONF_NAME

#: 候选安装目录；顺序即优先级，第一个是默认值
DEFAULT_INSTALL_DIRS = oseasy.DEFAULT_INSTALL_DIRS

#: 界面/CLI 未显式指定时的默认目录（32 位默认安装位置）
PREFERRED_INSTALL_DIR = oseasy.PREFERRED_INSTALL_DIR


def install_dir_choices():
    """候选目录元组，供下拉框/提示复用。"""
    return DEFAULT_INSTALL_DIRS


def existing_install_dir(candidates=None, isdir=None):
    """返回第一个真实存在的安装目录；一个都不存在时返回空串。

    isdir 可注入（默认 os.path.isdir），便于在其它平台上做确定性测试。
    """
    probe = os.path.isdir if isdir is None else isdir
    for path in (DEFAULT_INSTALL_DIRS if candidates is None else candidates):
        if probe(path):
            return path
    return ""


_install_cache = {"dir": None, "source": ""}


def remember_install_dir(path, source=""):
    """记住启动时检测到的安装目录，供 ffmpeg 等组件复用。"""
    base = (path or "").rstrip("\\/")
    _install_cache["dir"] = base
    _install_cache["source"] = source or ""
    return base


def cached_install_dir(isdir=None):
    """返回缓存的安装目录；尚未检测时按候选目录探测一次并记住结果。"""
    if _install_cache["dir"] is not None:
        return _install_cache["dir"]
    base = existing_install_dir(isdir=isdir)
    return remember_install_dir(base, "候选目录" if base else "")


def install_dir_source():
    """缓存里的安装目录是怎么来的（服务/进程/候选目录/空）。"""
    return _install_cache["source"]


def clear_install_cache():
    """清掉安装目录缓存（测试与「刷新」时用）。"""
    _install_cache["dir"] = None
    _install_cache["source"] = ""


def default_install_dir():
    """默认目录：即使目标机尚未安装也返回首选路径（界面预填用，绝不返回空）。"""
    return oseasy.default_install_dir()


def core_conf_candidates(install_dir):
    """core.conf 的候选路径，按优先级：<dir>/skin/core.conf → <dir>/core.conf。

    客观事实：厂商安装包里配置文件在 skin/ 子目录下（见 teacher_finder 的注释与
    真实样本）。旧代码直接取 <dir>/core.conf，在真机上永远指向不存在的文件。
    """
    base = (install_dir or "").rstrip("\\/")
    if not base:
        return ()
    return (os.path.join(base, SKIN_DIRNAME, CORE_CONF_NAME),
            os.path.join(base, CORE_CONF_NAME))


def core_conf_path(install_dir, isfile=None):
    """返回实际存在的 core.conf；都不存在时返回首选（skin/ 下的那个）路径。"""
    probe = os.path.isfile if isfile is None else isfile
    cands = core_conf_candidates(install_dir)
    for path in cands:
        if probe(path):
            return path
    return cands[0] if cands else ""


__all__ = ["INSTALL_DIRNAME", "VENDOR_DIRNAME", "SKIN_DIRNAME", "CORE_CONF_NAME",
           "DEFAULT_INSTALL_DIRS", "PREFERRED_INSTALL_DIR", "install_dir_choices",
           "existing_install_dir", "remember_install_dir", "cached_install_dir",
           "install_dir_source", "clear_install_cache", "default_install_dir",
           "core_conf_candidates", "core_conf_path"]
