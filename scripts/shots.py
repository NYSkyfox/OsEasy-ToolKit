#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""README 截图生成 / 新鲜度检查（只重拍改动到的那几页）。

用法::

    python3 scripts/shots.py            # 只重拍`过期`的（改了哪页就重拍哪页）
    python3 scripts/shots.py --all      # 全部重拍（大改动 / 换主题后用）
    python3 scripts/shots.py --check    # 只检查：哪些图过期了
    python3 scripts/shots.py -k patch   # 名字匹配的几张（调试用）
    python3 scripts/shots.py --adopt    # 不重拍，把当前截图认作最新（迁移/手工修图后）

为什么需要它：界面上动了控件，docs/assets/images/*.png 就会比程序旧，读者看到的是幻想图。
这里把「界面源码 + 截图脚本」的指纹记进 docs/.shots.json，--check 与之比对；
tests/smoke.py 会调它，所以忘了重拍会直接让门禁变红。

为什么按脚本分组（1.28.12）：以前整包一个指纹，改任意一页 23 张全过期、全量重拍要四分钟。
现在每个截图脚本只对三样东西负责 —— 它自己、公共部分（界面壳层 + config）、它负责的页面目录；
改了 pages/patch 只有补丁那几张过期。没有截图为它负责的页面文件算「公共」（改了全过期），
宁可多拍几张，也不要让改动悄悄逃过门禁。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
IMAGES = os.path.join(DOCS, "assets", "images")
MANIFEST = os.path.join(DOCS, ".shots.json")
XVFB_ARGS = ["-a", "-s", "-screen 0 1500x950x24"]
#: 版本 3：保留分组来源指纹，另存每张 PNG 的内容摘要。
MANIFEST_VERSION = 3

#: (名字, 脚本, 输出图片)。顺序即生成顺序。
#: 顺序 = README「界面总览」的顺序（外层页签从左到右，页内子页签各占一条）。
SHOTS = (
    # ---- 首页 ----
    ("home", "shot_home.py", "screenshot-home.png"),
    # ---- 环境（设备列表）----
    ("environment", "shot_environment.py", "screenshot-environment.png"),
    ("environment-device", "shot_environment.py",
     "screenshot-environment-device.png"),
    # ---- 9003 教师（外层 7 个页签 + 高级设置 3 个内页签 + 列表视图）----
    ("teacher", "shot_teacher.py", "screenshot-teacher.png"),
    ("teacher-broadcast", "shot_teacher.py", "screenshot-teacher-broadcast.png"),
    ("teacher-interact", "shot_teacher.py", "screenshot-teacher-interact.png"),
    ("teacher-assist", "shot_teacher.py", "screenshot-teacher-assist.png"),
    ("teacher-discipline", "shot_teacher.py", "screenshot-teacher-discipline.png"),
    ("teacher-exam", "shot_teacher.py", "screenshot-teacher-exam.png"),
    ("teacher-advanced-policy", "shot_teacher.py",
     "screenshot-teacher-advanced-policy.png"),
    ("teacher-advanced-server", "shot_teacher.py",
     "screenshot-teacher-advanced-server.png"),
    ("teacher-advanced-custom", "shot_teacher.py",
     "screenshot-teacher-advanced-custom.png"),
    ("teacher-list", "shot_teacher.py", "screenshot-teacher-list.png"),
    ("teacher-dialog-remote-command", "shot_teacher.py",
     "screenshot-teacher-dialog-remote-command.png"),
    ("teacher-dialog-lock", "shot_teacher.py",
     "screenshot-teacher-dialog-lock.png"),
    ("teacher-dialog-session", "shot_teacher.py",
     "screenshot-teacher-dialog-session.png"),
    ("teacher-dialog-broadcast", "shot_teacher.py",
     "screenshot-teacher-dialog-broadcast.png"),
    ("teacher-dialog-area", "shot_teacher.py",
     "screenshot-teacher-dialog-area.png"),
    ("teacher-dialog-demo", "shot_teacher.py",
     "screenshot-teacher-dialog-demo.png"),
    ("teacher-dialog-rebroadcast", "shot_teacher.py",
     "screenshot-teacher-dialog-rebroadcast.png"),
    ("teacher-dialog-watch", "shot_teacher.py",
     "screenshot-teacher-dialog-watch.png"),
    ("teacher-dialog-drum", "shot_teacher.py",
     "screenshot-teacher-dialog-drum.png"),
    ("teacher-dialog-answer", "shot_teacher.py",
     "screenshot-teacher-dialog-answer.png"),
    ("teacher-dialog-music", "shot_teacher.py",
     "screenshot-teacher-dialog-music.png"),
    ("teacher-dialog-callsign", "shot_teacher.py",
     "screenshot-teacher-dialog-callsign.png"),
    ("teacher-dialog-fixed", "shot_teacher.py",
     "screenshot-teacher-dialog-fixed.png"),
    ("teacher-dialog-shutdown", "shot_teacher.py",
     "screenshot-teacher-dialog-shutdown.png"),
    ("teacher-dialog-restart", "shot_teacher.py",
     "screenshot-teacher-dialog-restart.png"),
    ("teacher-dialog-homework", "shot_teacher.py",
     "screenshot-teacher-dialog-homework.png"),
    ("teacher-dialog-exam", "shot_teacher.py",
     "screenshot-teacher-dialog-exam.png"),
    ("teacher-dialog-exam-send", "shot_teacher.py",
     "screenshot-teacher-dialog-exam-send.png"),
    ("teacher-dialog-whiteboard", "shot_teacher.py",
     "screenshot-teacher-dialog-whiteboard.png"),
    ("teacher-dialog-record", "shot_teacher.py",
     "screenshot-teacher-dialog-record.png"),
    ("teacher-dialog-playback", "shot_teacher.py",
     "screenshot-teacher-dialog-playback.png"),
    # ---- 9003 学生 ----
    ("student", "shot_student.py", "screenshot-student.png"),
    ("student-dialog-chat", "shot_student.py",
     "screenshot-student-dialog-chat.png"),
    ("student-dialog-whiteboard", "shot_student.py",
     "screenshot-student-dialog-whiteboard.png"),
    ("student-dialog-submit", "shot_student.py",
     "screenshot-student-dialog-submit.png"),
    ("student-dialog-ranking", "shot_student.py",
     "screenshot-student-dialog-ranking.png"),
    ("student-dialog-record", "shot_student.py",
     "screenshot-student-dialog-record.png"),
    ("student-dialog-settings", "shot_student.py",
     "screenshot-student-dialog-settings.png"),
    ("student-dialog-about", "shot_student.py",
     "screenshot-student-dialog-about.png"),
    # ---- OsEasy 配置（伪教师端之后、9030 之前）----
    ("oseasy_config", "shot_oseasy_config.py", "screenshot-oseasy-config.png"),
    ("oseasy_config", "shot_oseasy_config_service.py",
     "screenshot-oseasy-config-service.png"),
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
    ("patch-fakescreen", "shot_patch_fakescreen.py", "screenshot-patch-fakescreen.png"),
    ("patch-broadcast", "shot_broadcast.py", "screenshot-patch-broadcast.png"),
    ("patch-ffmpeg", "shot_patch_ffmpeg.py", "screenshot-patch-ffmpeg.png"),
    # ---- VOI 还原 ----
    ("voi", "shot_voi.py", "screenshot-voi.png"),
    ("voi-mode", "shot_voi.py", "screenshot-voi-mode.png"),
    # ---- 抓包 / 高级 / 解锁 / 其他 ----
    ("capture", "shot_capture.py", "screenshot-capture.png"),
    ("advanced", "shot_advanced.py", "screenshot-advanced.png"),
    ("unlock", "shot_unlock.py", "screenshot-unlock.png"),
    ("mount", "shot_mount.py", "screenshot-mount.png"),
    ("other", "shot_other.py", "screenshot-other.png"),
    # ---- 对话框（不是页签，附在扫描小节）----
    ("scan", "shot_scan.py", "screenshot-scan.png"),
)

#: 界面源码根、页面目录、截图脚本目录（拼字符串，避免各平台分隔符差异）
UI_ROOT = "oseasy_toolkit/app/gui/"
PAGE_ROOT = UI_ROOT + "pages/"
DEV_PREFIX = "tools/dev/"
#: 9030/8045 页直接渲染命令目录里的文字，改命令表这几张就必须重拍
COMMANDS_PREFIX = "oseasy_toolkit/domain/commands"

#: 脚本 → 它负责的页面（相对 pages/）：可以写目录名，也可以写单文件（xxx.py）
GROUP_PAGES = {
    "shot_home.py": ("home",),
    "shot_environment.py": ("environment",),
    "shot_pages.py": ("mmpc9030", "liss8045.py"),
    "shot_teacher.py": ("teacher.py",),
    "shot_student.py": ("student.py",),
    "shot_agent.py": ("mmpc9030", "remote"),
    "shot_arp.py": ("arp",),
    "shot_arp_both.py": ("arp",),
    "shot_memory.py": ("patch",),
    "shot_patch.py": ("patch",),
    "shot_patch_backup.py": ("patch",),
    "shot_patch_fakescreen.py": ("patch",),
    "shot_broadcast.py": ("patch",),
    "shot_patch_ffmpeg.py": ("patch",),
    "shot_oseasy_config.py": ("environment", "oseasy_config"),
    "shot_oseasy_config_service.py": ("environment", "oseasy_config"),
    "shot_voi.py": ("voi",),
    "shot_capture.py": ("capture.py",),
    "shot_advanced.py": ("advanced.py",),
    "shot_unlock.py": ("unlock",),
    "shot_mount.py": ("mount",),
    "shot_other.py": ("other",),
    "shot_scan.py": (),          # 扫描对话框由页面打开，靠公共部分兜住
}

#: 脚本 → 额外负责的非页面目录（命令表只在渲染它的那几张里算）
GROUP_EXTRA = {
    "shot_pages.py": (COMMANDS_PREFIX,),
}

#: 明确按「公共」处理、不算漏配的页面文件（多页共用 / 包初始化）
PAGE_PUBLIC = ("__init__.py", "base_udp.py", "shared.py")

#: 不参与指纹的文件（相对仓库根）：版本号在任何一张截图里都看不见
#: （无 WM 的 xvfb 不画标题栏，「关于」框也不在截图清单里），改它不该触发重拍
EXCLUDE_FILES = ("oseasy_toolkit/config/version_info.py",)


# ---------------------------------------------------------------- 文件集合
def _iter_fingerprint_files():
    """参与指纹的全部文件：界面源码、命令目录、config、截图脚本（去掉 EXCLUDE_FILES）。"""
    paths = []
    for rel in (UI_ROOT, COMMANDS_PREFIX, "oseasy_toolkit/config"):
        base = os.path.join(ROOT, rel)
        for dirpath, _dirs, files in os.walk(base):
            for name in sorted(files):
                if name.endswith(".py"):
                    paths.append(os.path.join(dirpath, name))
    dev = os.path.join(ROOT, "tools", "dev")
    for name in sorted(os.listdir(dev)):
        if name.startswith("shot_") and name.endswith(".py"):
            paths.append(os.path.join(dev, name))
    for path in paths:
        if _rel(path) in EXCLUDE_FILES:
            continue
        yield path


def _rel(path):
    return os.path.relpath(path, ROOT).replace(os.sep, "/")


def _under(rest, spec):
    """rest 是否落在 spec 里：spec 是目录名就按前缀，是 xxx.py 就按全等。"""
    if spec.endswith(".py"):
        return rest == spec
    return rest == spec or rest.startswith(spec + "/")


def _claimed_any(rest):
    """有没有哪个脚本认领这段页面文件。"""
    for specs in GROUP_PAGES.values():
        if any(_under(rest, spec) for spec in specs):
            return True
    return False


def unclaimed_pages():
    """pages/ 下既没被脚本认领、又不在 PAGE_PUBLIC 的文件（新增页面时该来配一下）。"""
    found = []
    base = os.path.join(ROOT, PAGE_ROOT)
    for dirpath, _dirs, files in os.walk(base):
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            rest = _rel(os.path.join(dirpath, name))[len(PAGE_ROOT):]
            if rest in PAGE_PUBLIC or _claimed_any(rest):
                continue
            found.append(rest)
    return found


def _belongs(rel, script, pages, extra):
    """这份文件算不算这个截图脚本的责任范围。"""
    if rel.startswith(DEV_PREFIX):
        return rel == DEV_PREFIX + script          # 别的脚本不动我们的指纹
    if rel.startswith(COMMANDS_PREFIX):
        return any(rel.startswith(item) for item in extra)
    if rel.startswith(PAGE_ROOT):
        rest = rel[len(PAGE_ROOT):]
        if rest in PAGE_PUBLIC or not _claimed_any(rest):
            return True                            # 没有截图为它负责：保守算公共
        return any(_under(rest, spec) for spec in pages)
    return True                                    # 壳层 + config：公共


# ---------------------------------------------------------------- 指纹
def groups():
    """脚本 → 它产出的图片名（顺序按 SHOTS）。"""
    out = {}
    for _key, script, image in SHOTS:
        out.setdefault(script, []).append(image)
    return out


def group_fingerprint(script):
    """某个截图脚本的责任范围指纹：它自己 + 公共部分 + 它负责的页面。"""
    pages = GROUP_PAGES.get(script, ())
    extra = GROUP_EXTRA.get(script, ())
    digest = hashlib.sha256()
    for path in sorted(_iter_fingerprint_files()):
        rel = _rel(path)
        if not _belongs(rel, script, pages, extra):
            continue
        digest.update(rel.encode("utf-8"))
        with open(path, "rb") as handle:
            digest.update(hashlib.sha256(handle.read()).digest())
    return digest.hexdigest()


def fingerprint():
    """整棵树一个指纹（人看的参考值；门禁按 group_fingerprint 判）。"""
    digest = hashlib.sha256()
    for path in sorted(_iter_fingerprint_files()):
        digest.update(_rel(path).encode("utf-8"))
        with open(path, "rb") as handle:
            digest.update(hashlib.sha256(handle.read()).digest())
    return digest.hexdigest()


def load_manifest():
    try:
        with open(MANIFEST, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def image_digest(image):
    with open(os.path.join(IMAGES, image), "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def save_manifest(scripts=None):
    """写清单：只更新给定脚本的指纹，其余保持原样（它们这次没重拍）。"""
    data = load_manifest()
    saved = dict(data["groups"]) if isinstance(data.get("groups"), dict) else {}
    hashes = dict(data["sha256"]) if isinstance(data.get("sha256"), dict) else {}
    grouped = groups()
    for script in (scripts if scripts is not None else grouped):
        saved[script] = group_fingerprint(script)
        for image in grouped[script]:
            hashes[image] = image_digest(image)
    out = {
        "version": MANIFEST_VERSION,
        "sha256": {name: hashes[name] for _, _, name in SHOTS if name in hashes},
        "fingerprint": fingerprint(),          # 参考值，不参与判定
        "groups": dict((script, saved[script]) for script in groups()
                       if script in saved),
        "images": [image for _key, _script, image in SHOTS],
    }
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(MANIFEST))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(out, handle, ensure_ascii=False, indent=1)
            handle.write("\n")
        os.replace(tmp, MANIFEST)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def stale_groups():
    """哪些截图脚本的输入变了（清单里没有的也算）。"""
    data = load_manifest()
    saved = data.get("groups")
    hashes = data.get("sha256")
    if (data.get("version") != MANIFEST_VERSION or not isinstance(saved, dict)
            or not isinstance(hashes, dict)):
        return list(groups())
    stale = []
    for script, images in groups().items():
        try:
            changed = any(hashes.get(image) != image_digest(image) for image in images)
        except OSError:
            changed = True
        if changed or saved.get(script) != group_fingerprint(script):
            stale.append(script)
    return stale


def stale_images():
    """过期的图片名（按 SHOTS 顺序）。"""
    stale = set(stale_groups())
    return [image for _key, script, image in SHOTS if script in stale]


def missing_images():
    return [image for _key, _script, image in SHOTS
            if not os.path.isfile(os.path.join(IMAGES, image))]


# ---------------------------------------------------------------- 检查 / 生成
def check(verbose=True):
    """检查来源和文件完整性，不代表界面渲染正确。"""
    problems = []
    missing = missing_images()
    if missing:
        problems.append("缺图片: %s" % ", ".join(missing))
    data = load_manifest()
    if not data:
        problems.append("没有 docs/.shots.json（先跑 python3 scripts/shots.py --all）")
    elif not data.get("groups"):
        problems.append("清单是旧格式（没有分组指纹）：跑一次 "
                        "python3 scripts/shots.py --adopt 认下当前截图")
    else:
        stale = stale_groups()
        if stale:
            names = []
            for script in stale:
                names.extend(groups()[script])
            problems.append("截图过期（%d 张，来自 %s）：%s —— 跑 python3 scripts/shots.py "
                            "只重拍这些" % (len(names), ", ".join(stale), ", ".join(names)))
    if verbose:
        for item in problems:
            print("  !! " + item)
        if not problems:
            print("截图来源与文件摘要匹配（%d 张，未验证渲染）" % len(SHOTS))
    return problems


def run_one(script):
    cmd = ["xvfb-run"] + XVFB_ARGS + [sys.executable,
                                      os.path.join(ROOT, "tools", "dev", script)]
    # 截图时不起悬停提示：xvfb 指针固定停在 (0,0)，底栏会显示那一个控件的说明，
    # 每张图各不相同；统一显示「就绪 · 主题 · Python」更好读（功能见 docs/development/CHANGELOG.md 的 1.23.0 条目）。
    env = dict(os.environ, OSEASY_SCREENSHOT="1")
    proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, env=env)
    tail = (proc.stdout or "").strip().splitlines()[-1:] or [(
        proc.stderr or "").strip()[-160:]]
    return proc.returncode == 0, (tail[0] if tail else "")


def build(only=None, everything=False):
    """重拍截图：默认只跑过期的；--all 全跑；-k 再按名字过滤。"""
    stale = set() if everything else set(stale_groups())
    redone, images = [], []
    for script, script_images in groups().items():
        if only:
            if not any(only in key or only in image
                       for key, one_script, image in SHOTS
                       if one_script == script):
                continue
        elif not everything and script not in stale:
            continue
        ok, note = run_one(script)
        print("[%s] %s %s" % ("ok" if ok else "FAIL", script, note))
        if not ok:
            return 1
        redone.append(script)
        images.extend(script_images)
    save_manifest(redone)
    if redone:
        print("已重拍 %d 张（%d 个脚本）；清单写入 %s"
              % (len(images), len(redone), os.path.relpath(MANIFEST, ROOT)))
    else:
        print("没有过期截图，无需重拍（要全量重拍加 --all）")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="README 截图生成 / 检查")
    ap.add_argument("--check", action="store_true", help="只检查新鲜度")
    ap.add_argument("--all", action="store_true", help="全部重拍（默认只拍过期的）")
    ap.add_argument("--adopt", action="store_true",
                    help="不重拍，把当前截图认作最新（清单迁移 / 手工修图后用）")
    ap.add_argument("-k", "--only", default="", help="只处理名字匹配的截图")
    args = ap.parse_args(argv)
    if args.check:
        return 1 if check() else 0
    if args.adopt:
        save_manifest()
        print("已把当前 %d 张截图认作最新；清单写入 %s"
              % (len(SHOTS), os.path.relpath(MANIFEST, ROOT)))
        return 0
    return build(args.only, everything=args.all)


if __name__ == "__main__":
    sys.exit(main())
