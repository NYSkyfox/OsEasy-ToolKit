# -*- coding: utf-8 -*-
"""Os-Easy 安装位置的单一来源（补丁页目录、找教师 core.conf、播放器 ffmpeg 都取这里）。

客观事实：教学系统的服务端/客户端都是 **32 位程序**，默认安装在

    C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system

运维口语里说的"装在 Program Files"指的就是这个目录 —— 32 位进程看到的
Program Files 本来就是 (x86)。64 位安装与 D: 盘安装是少数派，只作后备候选，
不要把它们排在候选表前面，否则现场探测会先命中错误目录。

本模块只描述"位置"，不含任何读写逻辑；需要现场探测就用 existing_install_dir()。
"""
from __future__ import annotations

import os

#: 安装目录的最后一级（厂商目录 Os-Easy 之下）
INSTALL_DIRNAME = "os-easy multicast teaching system"

#: 厂商目录名
VENDOR_DIRNAME = "Os-Easy"

#: 配置目录名：core.conf 在安装目录的这个子目录里（不是根目录）
SKIN_DIRNAME = "skin"

#: 配置文件名
CORE_CONF_NAME = "core.conf"

#: 候选安装目录；顺序即优先级，第一个是默认值
DEFAULT_INSTALL_DIRS = (
    "C:\Program Files (x86)\Os-Easy\os-easy multicast teaching system",
    "C:\Program Files\Os-Easy\os-easy multicast teaching system",
    "D:\Os-Easy\os-easy multicast teaching system",
)

#: 界面/CLI 未显式指定时的默认目录（32 位默认安装位置）
PREFERRED_INSTALL_DIR = DEFAULT_INSTALL_DIRS[0]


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


def default_install_dir():
    """默认目录：即使目标机尚未安装也返回首选路径（界面预填用，绝不返回空）。"""
    return PREFERRED_INSTALL_DIR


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
