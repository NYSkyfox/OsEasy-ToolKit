# -*- coding: utf-8 -*-
"""把工具箱「完整体」投到目标机，并在目标机上解压成可执行的 CLI（1.30.0）。

为什么投完整体而不是逐功能脚本：远端跑的是同一份代码，行为/文案/边界与本地完全
一致，功能增加也不用再写一份远端实现（PS/PY 双脚本分叉的教训）。

落地位置：目标机 %TEMP%\oe_rt\
  oe_bundle.zip   本次上传的精简包（只含 main.py + oseasy_toolkit）
  main.py         解压产物
  oseasy_toolkit\
  oe_ver.txt      已部署的版本号（与本地不同就重投）
"""
from __future__ import annotations

import io
import os
import zipfile

REMOTE_SUBDIR = "oe_rt"
BUNDLE_NAME = "oe_bundle.zip"
VER_NAME = "oe_ver.txt"

#: 打进精简包的顶层条目
INCLUDE_TOP = ("main.py", "oseasy_toolkit")
#: 不打进去的（体积/无害化）
SKIP_DIRS = {"__pycache__"}


def _root():
    from oseasy_toolkit.features.remote.task import repo_root
    return repo_root()


def bundle_bytes(version=""):
    """生成精简包（main.py + oseasy_toolkit 的 .py 文件）。体积约几百 KB。"""
    buf = io.BytesIO()
    root = _root()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for top in INCLUDE_TOP:
            path = os.path.join(root, top)
            if os.path.isfile(path):
                zf.write(path, top)
                continue
            for dirpath, dirs, files in os.walk(path):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for name in files:
                    if not name.endswith(".py"):
                        continue
                    full = os.path.join(dirpath, name)
                    rel = os.path.relpath(full, root).replace("\\", "/")
                    zf.write(full, rel)
        zf.writestr(VER_NAME, str(version or ""))
    return buf.getvalue()


def remote_base(agent):
    """目标机上的部署目录（%TEMP%\\oe_rt），取不到 TEMP 时退回 C:\\Windows\\Temp。"""
    temp = ""
    try:
        lines = [one.strip() for one in (agent.exec_cmd("echo %TEMP%") or "").splitlines()
                 if one.strip()]
        temp = lines[-1] if lines else ""
    except Exception:                       # noqa: BLE001
        temp = ""
    if not temp or "%" in temp:
        temp = "C:\\Windows\\Temp"
    return temp.rstrip("\\") + "\\" + REMOTE_SUBDIR


def deployed_version(agent, base):
    """目标机上的已部署版本；没部署过返回空串。"""
    path = base + "\\" + VER_NAME
    try:
        entry = agent.stat(path)
    except Exception:                       # noqa: BLE001
        return ""
    if entry.get("dir") or not entry.get("size"):
        return ""
    local = os.path.join(_cache_dir(), "oe_ver.txt")
    try:
        agent.download(path, local, size=entry["size"])
        with open(local, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read().strip()
    except Exception:                       # noqa: BLE001
        return ""


def _cache_dir():
    base = os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp"
    path = os.path.join(base, "oseasy_remote_cache")
    if not os.path.isdir(path):
        os.makedirs(path, exist_ok=True)
    return path


def _extract_cmd(zip_path, target_dir, python=""):
    """解压命令：优先用配置的目标机解释器，再退回 python / python3 / py -3。

    为什么优先配置的解释器：Agent 以 SYSTEM 身份运行，PATH 里往往没有用户安装的
    python；只写裸 python 会解压失败，表现为「压缩包已上传，但没有后续」。
    """
    code = ("import zipfile;"
            "zipfile.ZipFile(r'%s').extractall(r'%s')" % (zip_path, target_dir))
    names = []
    if python:
        names.append(str(python).strip())
    for name in ("python", "python3", "py -3"):
        if name not in names:
            names.append(name)
    return " || ".join(['%s -c "%s"' % (name, code) for name in names])


def ensure(agent, version="", on_log=None, python=""):
    """确保目标机上有可执行的工具箱；返回 {"ok","dir","main","version","note"}。"""
    say = on_log or (lambda text, tag="info": None)
    base = remote_base(agent)
    have = deployed_version(agent, base)
    if have and have == str(version):
        say("目标机已有工具箱 %s（%s），直接复用" % (have, base), "info")
        return {"ok": True, "dir": base, "main": base + "\\main.py",
                "version": have, "note": "reused"}
    data = bundle_bytes(version)
    zip_path = base + "\\" + BUNDLE_NAME
    say("上传工具箱精简包 %d 字节 → %s" % (len(data), zip_path), "info")
    local = os.path.join(_cache_dir(), BUNDLE_NAME)
    with open(local, "wb") as fh:
        fh.write(data)
    agent.put_file(local, zip_path)
    out = (agent.exec_cmd(_extract_cmd(zip_path, base, python=python)) or "").strip()
    if not out:
        say("解压命令没有输出（可能 python 不在 PATH）", "warn")
    else:
        say("解压输出：%s" % out[:200], "dim")
    entry = None
    try:
        entry = agent.stat(base + "\\main.py")
    except Exception:                       # noqa: BLE001
        entry = None
    if not entry or entry.get("dir"):
        detail = ("；解压输出：%s" % out[:160]) if out else ""
        return {"ok": False, "dir": base, "main": base + "\\main.py",
                "version": "",
                "note": "解压后找不到 main.py（目标机缺 python？）" + detail}
    return {"ok": True, "dir": base, "main": base + "\\main.py",
            "version": str(version or ""), "note": "deployed"}


__all__ = ["BUNDLE_NAME", "REMOTE_SUBDIR", "VER_NAME", "bundle_bytes",
           "deployed_version", "ensure", "remote_base"]

