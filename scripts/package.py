# -*- coding: utf-8 -*-
"""把整个项目打成 zip 交付包。

用法:
    python3 scripts/package.py                 # 输出 dist/OsEasy-ToolKit-v<ver>-<时间>.zip
    python3 scripts/package.py --out /tmp/x.zip
    python3 scripts/package.py --list          # 只列出将被打包的文件

打包规则：只收录源码/文档/测试，排除缓存、备份、虚拟环境与历史产物；
包内统一放在 OsEasy-ToolKit/ 顶层目录下，解压后 python3 main.py 直接启动 GUI。
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP = "OsEasy-ToolKit"

EXCLUDE_DIRS = {"__pycache__", ".pytest_cache", ".mypy_cache", ".git",
                ".idea", ".vscode", "dist", "build", "node_modules",
                "venv", ".venv", "env", ".tox"}
EXCLUDE_SUFFIX = (".pyc", ".pyo", ".bak", ".orig", ".tmp", ".log", ".zip")
EXCLUDE_FILES = {".DS_Store", "Thumbs.db"}


def project_version():
    """从 pyproject.toml 里取版本号（不依赖 tomllib，兼容 3.8）。"""
    try:
        text = open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()
    except OSError:
        return "0.0.0"
    m = re.search(r'^\s*version\s*=\s*"([^"]+)"', text, re.M)
    return m.group(1) if m else "0.0.0"


def iter_files():
    """按稳定顺序产出待打包文件（相对路径）。"""
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = sorted(d for d in dirs if d not in EXCLUDE_DIRS)
        for name in sorted(files):
            if name in EXCLUDE_FILES or name.lower().endswith(EXCLUDE_SUFFIX):
                continue
            rel = os.path.relpath(os.path.join(base, name), ROOT)
            yield rel.replace(os.sep, "/")


def build_info(ver, files):
    lines = ["包名: %s" % TOP,
             "版本: %s" % ver,
             "打包时间: %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
             "文件数: %d" % len(files),
             "运行要求: Python 3.8+，GUI 需 tkinter",
             "入口: python3 main.py（无参=GUI）/ python3 main.py <子命令>（CLI）",
             "兼容: python3 run_gui.py、python3 -m oseasy_toolkit 仍可用",
             "自检: python3 tests/smoke.py",
             ""]
    return ("\n".join(lines)).encode("utf-8")


def sha256_of(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            blk = fh.read(chunk)
            if not blk:
                break
            h.update(blk)
    return h.hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser(description="打包 OsEasy-ToolKit 交付 zip")
    ap.add_argument("--out", help="输出 zip 路径")
    ap.add_argument("--list", action="store_true", help="只列出将打包的文件")
    args = ap.parse_args(argv)

    ver = project_version()
    files = list(iter_files())
    if args.list:
        for rel in files:
            print(rel)
        print("--- 共 %d 个文件" % len(files))
        return 0

    out = args.out or os.path.join(ROOT, "dist", "OsEasy-ToolKit-v%s-%s.zip"
                                   % (ver, time.strftime("%Y%m%d-%H%M")))
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    if os.path.exists(out):
        os.remove(out)

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr(TOP + "/BUILD-INFO.txt", build_info(ver, files))
        for rel in files:
            zf.write(os.path.join(ROOT, rel), TOP + "/" + rel)

    size = os.path.getsize(out)
    digest = sha256_of(out)
    sig = out + ".sha256"
    with open(sig, "w", encoding="utf-8") as fh:
        fh.write("%s  %s\n" % (digest, os.path.basename(out)))

    # 稳定名字副本：下载链接不用跟着时间戳变（--out 指定路径时不生成）
    latest = None
    if not args.out:
        latest = os.path.join(os.path.dirname(out), "OsEasy-ToolKit-latest.zip")
        shutil.copyfile(out, latest)

    print("版本: %s" % ver)
    print("文件: %d 个（不含 BUILD-INFO.txt）" % len(files))
    print("输出: %s" % out)
    print("大小: %.1f KB" % (size / 1024.0))
    print("SHA256: %s" % digest)
    print("校验文件: %s" % sig)
    if latest:
        print("稳定副本: %s" % latest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
