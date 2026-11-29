#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把解锁对比实验（脚本 + 两个工作流 + 驱动/DLL 载荷）推到 NYskyfox/Os-Easy。

与 push_arp_verify.py 的区别：这里有二进制（.sys/.dll），所以走 **Blobs API + base64**，
再用返回的 sha 组树；纯文本也一并走 blob，省得两套逻辑。

    GITHUB_TOKEN=*** python3 scripts/ci/push_unlock_probe.py --dry-run
    GITHUB_TOKEN=*** python3 scripts/ci/push_unlock_probe.py
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.request

API = "https://api.github.com"
REPO = os.environ.get("REPO", "NYskyfox/Os-Easy")
BRANCH = os.environ.get("BRANCH", "main")

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAMPLES = os.environ.get("OSEASY_SAMPLES", "/opt/dockers/ghidra/ghidra/samples/os-easy")

#: 本地路径 → 仓库内路径
SOURCES = (
    ("scripts/ci/unlock_probe.py", "ci/unlock_probe.py"),
    (".github/workflows/win-unlock-ioctl.yml", ".github/workflows/win-unlock-ioctl.yml"),
    (".github/workflows/win-unlock-vendor.yml", ".github/workflows/win-unlock-vendor.yml"),
    (os.path.join(SAMPLES, "OeNetLimit.sys"), "ci/payload/OeNetLimit.sys"),
    (os.path.join(SAMPLES, "x64", "OeNetlimit.dll"), "ci/payload/OeNetlimit.dll"),
    (os.path.join(SAMPLES, "easyusbflt.sys"), "ci/payload/easyusbflt.sys"),
    (os.path.join(SAMPLES, "x64", "easyusbctrl.dll"), "ci/payload/easyusbctrl.dll"),
)

COMMIT_MESSAGE = ("ci: 解锁方案对比（直连 IOCTL vs 原厂 DLL）\n\n"
                  "两个工作流分别在 windows-latest 上装卸 OeNetLimit 驱动，"
                  "用真实外网探测判断关网/开网是否生效；USB 走 IOCTL 与 easyusbctrl.dll 两路。")


def api(method, path, token, payload=None):
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(API + path, data=data, method=method)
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


def read_bytes(path):
    if not os.path.isfile(path):
        raise SystemExit("缺文件：%s" % path)
    with open(path, "rb") as handle:
        return handle.read()


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--message", default=COMMIT_MESSAGE)
    args = parser.parse_args(argv)

    blobs = []
    total = 0
    for local, remote in SOURCES:
        raw = read_bytes(local)
        total += len(raw)
        blobs.append((remote, raw))
    print("待推送 %d 个文件，共 %.1f KB" % (len(blobs), total / 1024.0))
    for remote, raw in blobs:
        print("  %-46s %8d B" % (remote, len(raw)))
    if args.dry_run:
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
    for remote, raw in blobs:
        blob = api("POST", "/repos/%s/git/blobs" % REPO, token,
                   {"content": base64.b64encode(raw).decode("ascii"),
                    "encoding": "base64"})
        entries.append({"path": remote, "mode": "100644", "type": "blob",
                        "sha": blob["sha"]})
        print("  blob %s %s" % (blob["sha"][:10], remote))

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
