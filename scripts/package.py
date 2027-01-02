# -*- coding: utf-8 -*-
"""打两种 zip 交付包。

用法:
    python3 scripts/package.py                 # 同时生成下面两种
    python3 scripts/package.py --out /tmp/x.zip
    python3 scripts/package.py --list          # 只列出完整包的文件
    python3 scripts/package.py --list-core     # 只列出精简包的文件
    python3 scripts/package.py --no-latest     # 不生成 latest
    python3 scripts/package.py --no-versioned  # 不生成带版本号的完整包

两种包的区别:
  ● 完整包  dist/OsEasy-ToolKit-v<版本>-<时间>.zip
      源码 + 文档 + 测试 + 工具脚本，用于归档与交付留痕。
  ● 精简包  dist/OsEasy-ToolKit-latest.zip
      只放运行所需的代码：oseasy_toolkit/ + main.py
      + pyproject.toml + BUILD-INFO.txt。不含 docs（截图很占地方）、
      tests、tools、scripts、README。日常拷给别人跑就用这个，体积小得多。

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
                ".vitepress", "venv", ".venv", "env", ".tox",
                "sample-src", "samples"}
EXCLUDE_SUFFIX = (".pyc", ".pyo", ".bak", ".orig", ".tmp", ".log", ".zip")
EXCLUDE_FILES = {".DS_Store", "Thumbs.db", "BUILD-INFO.txt"}  # 包内这份由 build_info() 现生成

# 精简包（latest）的收录白名单：只有跑起来需要的东西
CORE_DIRS = ("oseasy_toolkit",)
CORE_FILES = ("main.py", "pyproject.toml")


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


def iter_core_files():
    """精简包：只收 CORE_DIRS 下的源码与 CORE_FILES 里的入口文件。"""
    for rel in iter_files():
        if rel in CORE_FILES:
            yield rel
            continue
        if rel.split("/", 1)[0] in CORE_DIRS:
            yield rel


def build_info(ver, files, core=False):
    lines = ["包名: %s" % TOP,
             "版本: %s" % ver,
             "打包时间: %s" % time.strftime("%Y-%m-%d %H:%M:%S"),
             "文件数: %d" % len(files),
             "运行要求: Python 3.8+，GUI 需 tkinter",
             "入口: python3 main.py（无参=GUI）/ python3 main.py <子命令>（CLI）",
             "兼容: python3 -m oseasy_toolkit 仍可用"]
    if core:
        lines += ["包类型: 精简包（仅运行所需代码；文档/测试/工具脚本见带版本号的完整包）",
                  "自检: python3 main.py --selftest"]
    else:
        lines += ["包类型: 完整包（源码 + 文档 + 测试 + 工具脚本）",
                  "自检: python3 tests/smoke.py"]
    lines.append("")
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


def write_zip(path, ver, files, core=False):
    """写一个 zip 并返回字节数。core=True 表示精简包（BUILD-INFO 会标注）。"""
    if os.path.exists(path):
        os.remove(path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        zf.writestr(TOP + "/BUILD-INFO.txt", build_info(ver, files, core))
        for rel in files:
            zf.write(os.path.join(ROOT, rel), TOP + "/" + rel)
    return os.path.getsize(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description="打包 OsEasy-ToolKit 交付 zip")
    ap.add_argument("--out", help="输出 zip 路径（指定时只打这一个，按完整包内容）")
    ap.add_argument("--list", action="store_true", help="只列出完整包将打包的文件")
    ap.add_argument("--list-core", action="store_true", help="只列出精简包将打包的文件")
    ap.add_argument("--no-latest", action="store_true", help="不生成 latest 精简包")
    ap.add_argument("--no-versioned", action="store_true", help="不生成带版本号的完整包")
    args = ap.parse_args(argv)

    ver = project_version()
    files = list(iter_files())
    core_files = list(iter_core_files())

    if args.list or args.list_core:
        rows = core_files if args.list_core else files
        for rel in rows:
            print(rel)
        print("--- 共 %d 个文件（不含 BUILD-INFO.txt）" % len(rows))
        return 0

    dist = os.path.join(ROOT, "dist")
    os.makedirs(dist, exist_ok=True)
    results = []

    if args.out:
        out = os.path.abspath(args.out)
        os.makedirs(os.path.dirname(out) or dist, exist_ok=True)
        results.append(("完整包", out, len(files), write_zip(out, ver, files, core=False)))
    else:
        if not args.no_versioned:
            out = os.path.join(dist, "OsEasy-ToolKit-v%s-%s.zip"
                               % (ver, time.strftime("%Y%m%d-%H%M")))
            results.append(("完整包", out, len(files),
                            write_zip(out, ver, files, core=False)))
        if not args.no_latest:
            latest = os.path.join(dist, "OsEasy-ToolKit-latest.zip")
            results.append(("精简包", latest, len(core_files),
                            write_zip(latest, ver, core_files, core=True)))

    print("版本: %s" % ver)
    for kind, path, count, size in results:
        digest = sha256_of(path)
        with open(path + ".sha256", "w", encoding="utf-8") as fh:
            fh.write("%s  %s\n" % (digest, os.path.basename(path)))
        print("---")
        print("%s: %s" % (kind, path))
        print("  文件: %d 个（不含 BUILD-INFO.txt）" % count)
        print("  大小: %.1f KB" % (size / 1024.0))
        print("  SHA256: %s" % digest)
    return 0

if __name__ == "__main__":
    sys.exit(main())
