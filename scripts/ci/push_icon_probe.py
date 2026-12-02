#!/usr/bin/env python3
# -*- coding: utf-8 -*-
'''推送图标探针（脚本 + 工作流 + core/png 与 platform/win/shell_icons）到 NYskyfox/Os-Easy。'''
from __future__ import annotations

import base64
import json
import os
import sys
import urllib.error
import urllib.request

API = 'https://api.github.com'
REPO = os.environ.get('REPO', 'NYskyfox/Os-Easy')
BRANCH = os.environ.get('BRANCH', 'main')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SOURCES = (
    ('scripts/ci/icon_probe.py', 'ci/icon_probe.py'),
    ('.github/workflows/win-icon-probe.yml', '.github/workflows/win-icon-probe.yml'),
    ('oseasy_toolkit/core/png.py', 'toolkit/oseasy_toolkit/core/png.py'),
    ('oseasy_toolkit/core/__init__.py', 'toolkit/oseasy_toolkit/core/__init__.py'),
    ('oseasy_toolkit/platform/win/shell_icons.py',
     'toolkit/oseasy_toolkit/platform/win/shell_icons.py'),
    ('oseasy_toolkit/platform/win/__init__.py', 'toolkit/oseasy_toolkit/platform/win/__init__.py'),
    ('oseasy_toolkit/platform/__init__.py', 'toolkit/oseasy_toolkit/platform/__init__.py'),
    ('oseasy_toolkit/__init__.py', 'toolkit/oseasy_toolkit/__init__.py'),
)


def api(method, path, token, payload=None):
    data = json.dumps(payload).encode('utf-8') if payload is not None else None
    request = urllib.request.Request(API + path, data=data, method=method)
    request.add_header('Authorization', 'Bearer ' + token)
    request.add_header('Accept', 'application/vnd.github+json')
    if data is not None:
        request.add_header('Content-Type', 'application/json')
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            body = response.read().decode('utf-8')
            return json.loads(body) if body.strip() else {}
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode('utf-8', 'replace')[:300]
        raise SystemExit('API %s %s 失败：HTTP %s %s' % (method, path, exc.code, detail))


def main():
    token = os.environ.get('GITHUB_TOKEN', '')
    if not token:
        raise SystemExit('缺少 GITHUB_TOKEN')
    head = api('GET', '/repos/%s/git/ref/heads/%s' % (REPO, BRANCH), token)
    commit_sha = head['object']['sha']
    base_tree = api('GET', '/repos/%s/git/commits/%s' % (REPO, commit_sha), token)['tree']['sha']
    entries = []
    for local, remote in SOURCES:
        path = os.path.join(ROOT, local)
        if not os.path.isfile(path):
            raise SystemExit('缺文件：%s' % local)
        with open(path, 'rb') as handle:
            raw = handle.read()
        blob = api('POST', '/repos/%s/git/blobs' % REPO, token,
                   {'content': base64.b64encode(raw).decode('ascii'),
                    'encoding': 'base64'})
        entries.append({'path': remote, 'mode': '100644', 'type': 'blob',
                        'sha': blob['sha']})
        print('  blob %s %s' % (blob['sha'][:10], remote))
    tree = api('POST', '/repos/%s/git/trees' % REPO, token,
               {'base_tree': base_tree, 'tree': entries})
    new_commit = api('POST', '/repos/%s/git/commits' % REPO, token,
                     {'message': 'ci: shell 图标真机探针（SHGetFileInfo→PNG 全链路）',
                      'tree': tree['sha'], 'parents': [commit_sha]})
    api('PATCH', '/repos/%s/git/refs/heads/%s' % (REPO, BRANCH), token,
        {'sha': new_commit['sha'], 'force': False})
    print('已推送 %s' % new_commit['sha'][:10])
    print('提交页：https://github.com/%s/commit/%s' % (REPO, new_commit['sha']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
