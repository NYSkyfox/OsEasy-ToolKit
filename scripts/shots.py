#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 截图生成 / 新鲜度检查（一条命令管全部）。

用法::

    python3 scripts/shots.py            # 重拍全部截图并写入清单
    python3 scripts/shots.py --check    # 只检查：截图是否还跟当前界面一致
    python3 scripts/shots.py -k patch   # 只重拍名字匹配的几张（调试用）

为什么需要它：界面上动了控件，`docs/*.png` 就会比程序旧，读者看到的是幻想图。
这里把「界面源码 + 截图脚本」的指纹记进 `docs/.shots.json`，`--check` 与之比对；
`tests/smoke.py` 会调它，所以忘了重拍会直接让门禁变红。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
MANIFEST = os.path.join(DOCS, ".shots.json")
XVFB_ARGS = ["-a", "-s", "-screen 0 1500x950x24"]

#: (名字, 脚本, 输出图片)。顺序即生成顺序。
#: 顺序 = README「界面总览」的顺序（外层页签从左到右，页内子页签各占一条）。
SHOTS = (
    # ---- 9003 教师 ----
    ("teacher", "shot_pages.py", "screenshot-teacher.png"),
    # ---- 9003 学生 ----
    ("student", "shot_student.py", "screenshot-student.png"),
    # ---- 9030 命令/Agent（子页签：9030 命令 → SYSTEM Agent）----
    ("9030", "shot_pages.py", "screenshot-9030.png"),
    ("agent", "shot_agent.py", "screenshot-agent.png"),
    ("agent-files", "shot_agent.py", "screenshot-agent-files.png"),
    ("agent-log", "shot_agent.py", "screenshot-agent-log.png"),
    ("agent-multi", "shot_agent.py", "screenshot-agent-multi.png"),
    # ---- 8045 LissHelper ----
    ("8045", "shot_pages.py", "screenshot-8045.png"),
    # ---- ARP 二层 ----
    ("arp", "shot_arp.py", "screenshot-arp.png"),
    ("arp-both", "shot_arp_both.py", "screenshot-arp-both.png"),
    # ---- 补丁（子页签：内存 → 文件 → 备份 → 密码 → 假截图 → 广播窗口化）----
    ("patch-memory", "shot_memory.py", "screenshot-patch-memory.png"),
    ("patch", "shot_patch.py", "screenshot-patch.png"),
    ("patch-backup", "shot_patch_backup.py", "screenshot-patch-backup.png"),
    # ---- OsEasy 配置（补丁之后）----
    ("oseasy_config", "shot_oseasy_config.py", "screenshot-oseasy-config.png"),
    ("oseasy_config", "shot_oseasy_config_service.py", "screenshot-oseasy-config-service.png"),
    ("patch-fakescreen", "shot_patch_fakescreen.py", "screenshot-patch-fakescreen.png"),
    ("patch-broadcast", "shot_broadcast.py", "screenshot-patch-broadcast.png"),
    # ---- 抓包 / 高级 / 解锁 / 其他 ----
    ("capture", "shot_capture.py", "screenshot-capture.png"),
    ("advanced", "shot_advanced.py", "screenshot-advanced.png"),
    ("unlock", "shot_unlock.py", "screenshot-unlock.png"),
    ("mount", "shot_mount.py", "screenshot-mount.png"),
    ("other", "shot_other.py", "screenshot-other.png"),
    # ---- 对话框（不是页签，附在扫描小节）----
    ("scan", "shot_scan.py", "screenshot-scan.png"),
)

#: 参与指纹的路径（相对仓库根）
#: 9030/8045 页的「命令表 + 触发条件」直接渲染 domain/commands 里的文字，
#: 只哈希 app/gui 会让「改了命令目录、截图没重拍」逃过门禁。
#: config/ 也进指纹：标题、配色、状态栏与悬停文案都由它决定，改了它截图就过期了
FINGERPRINT_DIRS = ("oseasy_toolkit/app/gui", "oseasy_toolkit/domain/commands",
                    "oseasy_toolkit/config")
FINGERPRINT_GLOBS = ("tools/dev",)


def _iter_fingerprint_files():
    for rel in FINGERPRINT_DIRS:
        base = os.path.join(ROOT, rel)
        for dirpath, _dirs, files in os.walk(base):
            for name in sorted(files):
                if name.endswith(".py"):
                    yield os.path.join(dirpath, name)
    dev = os.path.join(ROOT, "tools", "dev")
    for name in sorted(os.listdir(dev)):
        if name.startswith("shot_") and name.endswith(".py"):
            yield os.path.join(dev, name)


def fingerprint():
    """界面源码 + 截图脚本的内容指纹（与 mtime 无关，git checkout 也不会误判）。"""
    h = hashlib.sha256()
    for path in sorted(_iter_fingerprint_files()):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        h.update(rel.encode("utf-8"))
        with open(path, "rb") as fh:
            h.update(hashlib.sha256(fh.read()).digest())
    return h.hexdigest()


def load_manifest():
    try:
        with open(MANIFEST, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_manifest(fp):
    data = {
        "fingerprint": fp,
        "images": [name for _k, _s, name in SHOTS],
    }
    with open(MANIFEST, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def missing_images():
    return [n for _k, _s, n in SHOTS if not os.path.isfile(os.path.join(DOCS, n))]


def check(verbose=True):
    """返回问题列表；空列表表示截图与当前界面一致。"""
    problems = []
    miss = missing_images()
    if miss:
        problems.append("缺图片: %s" % ", ".join(miss))
    data = load_manifest()
    if not data:
        problems.append("没有 docs/.shots.json（先跑 python3 scripts/shots.py）")
    elif data.get("fingerprint") != fingerprint():
        problems.append("界面源码/截图脚本已改动，截图过期（重跑 python3 scripts/shots.py）")
    if verbose:
        for item in problems:
            print("  !! " + item)
        if not problems:
            print("截图与界面一致（%d 张）" % len(SHOTS))
    return problems


def run_one(script):
    cmd = ["xvfb-run"] + XVFB_ARGS + [sys.executable, os.path.join(ROOT, "tools", "dev", script)]
    # 截图时不起悬停提示：xvfb 指针固定停在 (0,0)，底栏会显示那一个控件的说明，
    # 每张图各不相同；统一显示「就绪 · 主题 · Python」更好读（功能见 README §61）。
    env = dict(os.environ, OSEASY_SCREENSHOT="1")
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)
    tail = (proc.stdout or "").strip().splitlines()[-1:] or [(proc.stderr or "").strip()[-160:]]
    return proc.returncode == 0, (tail[0] if tail else "")


def build(only=None):
    done, scripts = [], []
    for key, script, image in SHOTS:
        if only and only not in key and only not in image:
            continue
        if script not in scripts:
            ok, note = run_one(script)
            scripts.append(script)
            print("[%s] %s %s" % ("ok" if ok else "FAIL", script, note))
            if not ok:
                return 1
        done.append(image)
    save_manifest(fingerprint())
    print("已生成 %d 张；清单写入 %s" % (len(done), os.path.relpath(MANIFEST, ROOT)))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="README 截图生成 / 检查")
    ap.add_argument("--check", action="store_true", help="只检查新鲜度")
    ap.add_argument("-k", "--only", default="", help="只处理名字匹配的截图")
    args = ap.parse_args(argv)
    if args.check:
        return 1 if check() else 0
    return build(args.only)


if __name__ == "__main__":
    sys.exit(main())