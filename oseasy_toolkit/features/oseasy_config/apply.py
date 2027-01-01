# -*- coding: utf-8 -*-
"""把界面上的一组配置值落到 core.conf。

行为对齐官方配置工具（见 docs/oseasy/analysis/os-easy-config-tool.md §3）：
  写 11 个键 → 按键 ASCII 升序排 → 重算 /MD5/ → 原子落盘。
有意不复刻它的副作用（静默装系统补丁、无条件杀 15 个进程、置 Limit 时装管控组件）——
那些单独做成用户明确点的按钮，见 gui/pages/oseasy_config。
"""
from __future__ import annotations

import os

from oseasy_toolkit.features.oseasy_config import schema
from oseasy_toolkit.features.oseasy_config.conf import CoreConf


def collect(values, current):
    """算出要写的键值（官方门控 + 联动），返回 (pairs, errors)。"""
    errors = schema.validate(values)
    if errors:
        return [], errors
    return schema.plan(values, current), []

def apply_values(conf, values, sort_keys=True):
    """改内存里的 CoreConf（不落盘）。返回 (changes, errors)。"""
    pairs, errors = collect(values, dict(conf.items()))
    if errors:
        return [], errors
    changes = []
    for key, val in pairs:
        if conf.set(key, val):
            changes.append((key, val))
    if sort_keys:
        conf.sort_keys()
    return changes, []

def read_teaside(install_dir):
    """读 <安装目录>/TeaSide.ini 的 [TeaSide] Flag —— 本机角色标记。

    语义按官方 `GetPrivateProfileIntW(L"TeaSide", L"Flag", 0, "TeaSide.ini")`：
    1 = 教师端；其余（含缺失/非数字）= 学生端。节名与键名都不区分大小写，值按十进制解析，
    解析失败取默认 0。返回 (flag:int, 说明)。

    注意：该值只在 **MMPC 服务启动时读一次**（见 features/oseasy_config/service.py），
    所以改完 TeaSide.ini 不重启服务，本机角色不会变。
    """
    path = os.path.join(install_dir or "", "TeaSide.ini")
    if not install_dir or not os.path.isfile(path):
        return 0, "未找到 TeaSide.ini（按学生端处理）"
    try:
        text = open(path, "rb").read().decode("gbk", "surrogateescape")
    except Exception as exc:                       # noqa: BLE001 - 只影响展示
        return 0, "读取 TeaSide.ini 失败: %s" % exc
    in_sec = False
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith(";") or s.startswith("#"):
            continue
        if s.startswith("[") and s.endswith("]"):
            in_sec = (s[1:-1].strip().lower() == "teaside")
            continue
        if not in_sec or "=" not in s:
            continue
        key, val = s.split("=", 1)
        if key.strip().lower() != "flag":
            continue
        try:
            return int(val.strip(), 10), path
        except ValueError:
            return 0, "%s（Flag 值非数字，按 0 处理）" % path
    return 0, "%s（无 Flag 键，按 0 处理）" % path


def write_teaside(install_dir, flag="0"):
    """写 <安装目录>/TeaSide.ini 的 [TeaSide] Flag（官方保存后必做）。

    语义：把本机标记为「学生端」（教师端是另一个值，官方这个 exe 不写）。
    只改这一个键，其它节/键原样保留；样例里的内容就是 `[TeaSide]\r\nFlag=0`。
    返回 (是否写入, 说明)。
    """
    path = os.path.join(install_dir, "TeaSide.ini")
    lines = []
    if os.path.isfile(path):
        text = open(path, "rb").read().decode("gbk", "surrogateescape")
        lines = [ln[:-1] if ln.endswith("\r") else ln for ln in text.split("\n")]
        while lines and lines[-1] == "":
            lines.pop()
    out, in_sec, done = [], False, False
    for ln in lines:
        s = ln.strip()
        if s.startswith("[") and s.endswith("]"):
            in_sec = (s.lower() == "[teaside]")
        elif in_sec and "=" in s and s.split("=", 1)[0].strip().lower() == "flag":
            out.append("Flag=%s" % flag)
            done = True
            continue
        out.append(ln)
    if not any(ln.strip().lower() == "[teaside]" for ln in out):
        if out:
            out.append("")
        out.append("[TeaSide]")
        out.append("Flag=%s" % flag)
        done = True
    elif not done:
        idx = [i for i, ln in enumerate(out) if ln.strip().lower() == "[teaside]"][0]
        out.insert(idx + 1, "Flag=%s" % flag)
    data = ("\r\n".join(out) + "\r\n").encode("gbk", "surrogateescape")
    if os.path.isfile(path) and open(path, "rb").read() == data:
        return False, "TeaSide.ini 已是 Flag=%s" % flag
    tmp = path + ".tmp"
    with open(tmp, "wb") as fp:
        fp.write(data)
        fp.flush()
        os.fsync(fp.fileno())
    os.replace(tmp, path)
    return True, "已写 %s（[TeaSide] Flag=%s）" % (path, flag)


def save_conf(path, values, sort_keys=True, backup=True, resign=True,
              tea_side=False):
    """读盘 → 改键 → 重签 → 原子写回。返回结果字典（ok/changes/errors/sig）。"""
    conf = CoreConf.load(path)
    changes, errors = apply_values(conf, values, sort_keys=sort_keys)
    if errors:
        return {"ok": False, "changes": [], "errors": errors, "sig": None}
    sig = conf.save(path, resign=resign, backup=backup)
    note = ""
    if tea_side:
        _wrote, note = write_teaside(os.path.dirname(os.path.abspath(path)))
    return {"ok": True, "changes": changes, "errors": [], "sig": sig,
            "teaside": note}


__all__ = ["collect", "apply_values", "read_teaside", "save_conf", "write_teaside"]