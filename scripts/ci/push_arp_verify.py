#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 ARP 验证用的代码与工作流推到 github.com/NYskyfox/Os-Easy（只新增文件）。

为什么用 Git Trees API 而不是 clone：那个仓库里 `samples/` 有 330MB，为新增两百个小文件去全量
克隆既慢又没必要。这里一次 POST 把内容合成一棵树、挂到当前 HEAD 上，再快进 ref ——
原子、可预期，也不会碰到仓库里已有的任何文件。

用法（令牌从环境变量读，不写进文件、不打印）：

    GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py --dry-run
    GITHUB_TOKEN=*** python3 scripts/ci/push_arp_verify.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"
REPO = os.environ.get("REPO", "NYskyfox/Os-Easy")
BRANCH = os.environ.get("BRANCH", "main")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

#: 要推送的本地路径 → 仓库内路径（`toolkit/` 前缀避免和仓库已有的 `tools/` 撞名）
SOURCES = (
    ("main.py", "toolkit/main.py"),
    ("tools/ci_win_arp.py", "toolkit/tools/ci_win_arp.py"),
    (".github/workflows/win-arp-verify.yml", ".github/workflows/win-arp-verify.yml"),
    ("scripts/ci/oenetlimit_restart.ps1", "ci/oenetlimit_restart.ps1"),
    (".github/workflows/win-oenetlimit-restart.yml",
     ".github/workflows/win-oenetlimit-restart.yml"),
    ("scripts/ci/easyusbflt_stop.ps1", "ci/easyusbflt_stop.ps1"),
    (".github/workflows/win-easyusbflt-stop.yml",
     ".github/workflows/win-easyusbflt-stop.yml"),
    ("scripts/ci/force_unload.ps1", "ci/force_unload.ps1"),
    ("scripts/ci/unload_inner.ps1", "ci/unload_inner.ps1"),
    ("scripts/ci/oenetlimit_reopen.ps1", "ci/oenetlimit_reopen.ps1"),
    (".github/workflows/win-oenetlimit-reopen.yml",
     ".github/workflows/win-oenetlimit-reopen.yml"),
    (".github/workflows/win-easyusbflt-force-unload.yml",
     ".github/workflows/win-easyusbflt-force-unload.yml"),
)

COMMIT_MESSAGE = ("ci: 新增 Windows ARP 二层验证工作流 + 运行时快照\n\n"
                  "工作流在 windows-latest 上验证：场景计划/二层帧、GetAdaptersAddresses 网卡枚举、"
                  "Npcap 解包 + sc create/start（不重启）、发帧/收帧/扫描。")


def collect():
    """收集要推送的文件：显式清单 + 整个 oseasy_toolkit 包（跳过 __pycache__）。"""
    files = {}
    for local, remote in SOURCES:
        path = os.path.join(ROOT, local)
        if not os.path.isfile(path):
            raise SystemExit("缺文件：%s" % local)
        files[remote] = path
    package = os.path.join(ROOT, "oseasy_toolkit")
    for base, dirs, names in os.walk(package):
        dirs[:] = [one for one in dirs if one != "__pycache__"]
        for name in sorted(names):
            if not name.endswith(".py"):
                continue
            full = os.path.join(base, name)
            rel = os.path.relpath(full, ROOT).replace(os.sep, "/")
            files["toolkit/" + rel] = full
    return files


def api(method, path, token, payload=None):
    url = API + path
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Authorization", "Bearer " + token)
    request.add_header("Accept", "application/vnd.github+json")
    if data is not None:
        request.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read().decode("utf-8")
            return json.loads(body) if body.strip() else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:400]
        raise SystemExit("API %s %s 失败：HTTP %s %s" % (method, path, exc.code, detail))


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true", help="只统计，不提交")
    parser.add_argument("--message", default=COMMIT_MESSAGE)
    args = parser.parse_args(argv)

    files = collect()
    total = sum(os.path.getsize(path) for path in files.values())
    print("待推送 %d 个文件，共 %.1f KB" % (len(files), total / 1024.0))
    if args.dry_run:
        for remote in sorted(files)[:8]:
            print("  %s" % remote)
        print("  …（共 %d 个）" % len(files))
        return 0

    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        raise SystemExit("缺少 GITHUB_TOKEN")

    head = api("GET", "/repos/%s/git/ref/heads/%s" % (REPO, BRANCH), token)
    commit_sha = head["object"]["sha"]
    commit = api("GET", "/repos/%s/git/commits/%s" % (REPO, commit_sha), token)
    base_tree = commit["tree"]["sha"]
    print("HEAD %s  基线树 %s" % (commit_sha[:10], base_tree[:10]))

    entries = []
    for remote, path in sorted(files.items()):
        with open(path, "r", encoding="utf-8") as handle:
            entries.append({"path": remote, "mode": "100644", "type": "blob",
                            "content": handle.read()})
    tree = api("POST", "/repos/%s/git/trees" % REPO, token,
               {"base_tree": base_tree, "tree": entries})
    print("新树 %s（%d 项）" % (tree["sha"][:10], len(entries)))

    new_commit = api("POST", "/repos/%s/git/commits" % REPO, token,
                     {"message": args.message, "tree": tree["sha"],
                      "parents": [commit_sha]})
    print("新提交 %s" % new_commit["sha"][:10])

    api("PATCH", "/repos/%s/git/refs/heads/%s" % (REPO, BRANCH), token,
        {"sha": new_commit["sha"], "force": False})
    print("已推送到 %s@%s" % (REPO, BRANCH))
    print("提交页：https://github.com/%s/commit/%s" % (REPO, new_commit["sha"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
