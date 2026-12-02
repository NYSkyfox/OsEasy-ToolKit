# -*- coding: utf-8 -*-
"""下载页渲染：扫描发行包目录 → 生成 Material 3 页面 HTML（纯函数，无副作用）。

两个消费者共用这一份渲染逻辑：
  * scripts/site.py       —— 导出静态 dist/index.html（留档、或想用 nginx 直接托管时用）；
  * scripts/dl_server.py  —— 起 HTTP 服务动态渲染（IP:port 直连 + nginx 反代都指向它）。

渲染是纯函数：给定目录内容与模板，输出字符串。不写文件、不起线程、不碰网络，
所以能被单测直接调用，也不会因为「页面生成失败」把服务搞挂。
"""
from __future__ import annotations

import hashlib
import html
import io
import json
import os
import re
import time

#: 版本号 + 构建时间戳：OsEasy-ToolKit-v1.24.0-20261202-2347.zip
NAME_RE = re.compile(r"^(?P<base>[A-Za-z0-9_.-]+?)-v(?P<ver>\d+(?:\.\d+)*)"
                     r"-(?P<stamp>\d{8}-\d{4})\.zip$")
#: 固定链接（永远指向最新构建）
LATEST_NAME = "OsEasy-ToolKit-latest.zip"
#: 主表里直接列出的条数；其余收进 <details>
HEAD_LIMIT = 8


def human_size(num):
    """1536 -> 1.5 KB。下载站上人们靠这个判断「要不要等」。"""
    num = float(num or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024 or unit == "GB":
            return ("%d B" % num) if unit == "B" else ("%.1f %s" % (num, unit))
        num /= 1024.0
    return "%.1f GB" % num


def parse_name(name):
    """文件名 -> (版本, 时间戳, 排序键)；不像发布包返回 None。"""
    hit = NAME_RE.match(name)
    if not hit:
        return None
    ver = hit.group("ver")
    return ver, hit.group("stamp"), tuple(int(part) for part in ver.split("."))


def sha256_of(path, cache=None):
    """文件 SHA-256；(大小, mtime) 做缓存键，避免每次渲染重算上百 MB。"""
    stat = os.stat(path)
    key = "%d:%d" % (stat.st_size, int(stat.st_mtime))
    name = os.path.basename(path)
    if cache is not None:
        hit = cache.get(name)
        if isinstance(hit, dict) and hit.get("key") == key and hit.get("sha256"):
            return hit["sha256"]
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    value = digest.hexdigest()
    if cache is not None:
        cache[name] = {"key": key, "sha256": value}
    return value


def scan(dist, cache=None):
    """返回 (发布包列表, 固定链接条目)。列表按版本/时间倒序。"""
    rows, latest_link = [], None
    try:
        names = sorted(os.listdir(dist))
    except OSError:
        return rows, latest_link
    for name in names:
        if not name.lower().endswith(".zip") or name.startswith("."):
            continue
        path = os.path.join(dist, name)
        if not os.path.isfile(path):
            continue
        try:
            stat = os.stat(path)
            item = {"name": name, "size": stat.st_size,
                    "mtime": time.strftime("%Y-%m-%d %H:%M",
                                           time.localtime(stat.st_mtime)),
                    "sha256": sha256_of(path, cache)}
        except OSError:
            continue                # 正在被替换的文件：这轮先跳过
        parsed = parse_name(name)
        if name == LATEST_NAME:
            item.update({"version": "", "key": (0,)})
            latest_link = item
            continue
        if parsed is None:
            # 早期归档（pre-restructure-* 之类）：可下载，但不冒充"版本"
            item.update({"version": "归档", "key": (-1,), "archived": True})
        else:
            item.update({"version": parsed[0], "stamp": parsed[1], "key": parsed[2]})
        rows.append(item)
    rows.sort(key=lambda one: (one.get("key") or (0,), one["name"]), reverse=True)
    return rows, latest_link


def _href(name):
    """下载链接：文件名可能含空格，路径里要转义。"""
    return html.escape(name, quote=True).replace(" ", "%20")


def render_hero(rows, latest_link):
    """最新版卡片。目录里没有包时给一句人话，而不是空白页。

    两个包的含义必须写清楚（1.24.0 之前写反过：固定链接是**精简包**，带版本号的才是
    完整包）——用户点错一次就会以为「下载坏了」：

      * 精简包 OsEasy-ToolKit-latest.zip：不含 docs/ 截图，几百 KB，链接永远指向最新构建；
      * 完整包 OsEasy-ToolKit-v<版本>-<时间>.zip：含 docs 与全部截图，几 MB，内容不再变化。
    """
    top = rows[0] if rows else None
    if top is None and latest_link is None:
        return ('<div class="card hero"><div class="ver">暂无发布包</div>'
                '<div class="file">把构建产物放进 dist/ 后刷新本页即可。</div></div>')
    light = latest_link or {}
    full = top or {}
    ver = full.get("version") or ""
    stamp = full.get("stamp") or ""
    when = full.get("mtime") or light.get("mtime") or ""
    light_size = human_size(light.get("size") or full.get("size"))
    full_size = human_size(full.get("size") or light.get("size"))
    sha = full.get("sha256", "")
    out = ['<div class="card hero">']
    title = html.escape("v" + ver) if ver else "最新构建"
    out.append('  <div class="ver">%s<span class="tag">最新</span></div>' % title)
    out.append('  <div class="file">%s</div>' % html.escape(
        " · ".join(one for one in (
            ("精简包 " + light["name"]) if light.get("name") else "",
            ("完整包 " + full["name"]) if full.get("name") else "") if one)))
    out.append('  <div class="facts">')
    out.append('    <span>精简包 <b>%s</b>（不含截图）</span>' % html.escape(light_size))
    out.append('    <span>完整包 <b>%s</b>（含 docs 截图）</span>' % html.escape(full_size))
    out.append('    <span>构建 <b>%s</b></span>' % html.escape(when or "-"))
    if stamp:
        out.append('    <span>时间戳 <b class="mono">%s</b></span>'
                   % html.escape(stamp))
    out.append('  </div>')
    out.append('  <div class="actions">')
    if light.get("name"):
        out.append('    <a class="btn" href="/%s" download>' % _href(light["name"]))
        out.append('      %s下载精简版</a>' % _dl_icon())
    if full.get("name"):
        out.append('    <a class="btn tonal" href="/%s" download>' % _href(full["name"]))
        out.append('      %s下载完整版%s</a>' % (_dl_icon(),
                                              ("（" + html.escape(ver) + "）")
                                              if ver else ""))
    if sha:
        out.append('    <button class="btn outline" data-copy="%s" '
                   'data-label="完整包 SHA-256 已复制">复制完整包 SHA-256</button>' % sha)
    out.append('  </div>')
    if sha:
        out.append('  <div class="hashline"><span class="k">完整包 sha-256</span>'
                   '<span class="v mono">%s</span></div>' % sha)
    out.append("</div>")
    return "\n".join(out)


def _dl_icon():
    """下载图标的 SVG（内联，避免引外部图标库）。"""
    return ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round" aria-hidden="true">'
            '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
            '<path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>')


def render_list(rows, offset=0):
    """历史版本表：一个小图标按钮（复制哈希）+ 一个下载按钮，不做多余交互。"""
    if not rows:
        return ('<div class="list"><div class="item"><div class="fname">'
                '<div class="n">还没有带版本号的发布包</div></div></div></div>')
    out = ['<div class="list">',
           '  <div class="head"><span>文件</span><span>体积</span>'
           '<span>时间</span><span></span></div>']
    for index, row in enumerate(rows):
        tag = ""
        if index == 0 and offset == 0:
            tag = '<span class="tag">最新</span>'
        elif row.get("archived"):
            tag = '<span class="tag old">归档</span>'
        out += [
            '  <div class="item">',
            '    <div class="fname"><div class="n">%s%s</div>'
            % (html.escape(row["name"]), tag),
            '      <div class="h mono">%s…</div></div>' % row["sha256"][:16],
            '    <div class="size">%s</div>' % html.escape(human_size(row["size"])),
            '    <div class="date">%s</div>' % html.escape(row["mtime"]),
            '    <div class="ops">',
            '      <button class="iconbtn" data-copy="%s" '
            'data-label="SHA-256 已复制" title="复制 SHA-256">' % row["sha256"],
            '        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            'stroke-linejoin="round"><rect x="9" y="9" width="12" height="12" rx="2"/>'
            '<path d="M5 15V5a2 2 0 0 1 2-2h10"/></svg>',
            '      </button>',
            '      <a class="iconbtn" href="/%s" download title="下载">' % _href(row["name"]),
            '        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" '
            'stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            'stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/>'
            '<path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>',
            '      </a>',
            '    </div>',
            '  </div>',
        ]
    out.append("</div>")
    return "\n".join(out)


def render(dist, template, cache=None):
    """渲染整页 HTML 字符串。template 是模板文件内容。"""
    rows, latest_link = scan(dist, cache)
    recent, older = rows[:HEAD_LIMIT], rows[HEAD_LIMIT:]
    listing = render_list(recent)
    if older:
        listing += ('\n<details class="more"><summary>展开其余 %d 个历史版本</summary>\n'
                    '%s\n</details>' % (len(older), render_list(older, offset=HEAD_LIMIT)))
    total = sum(row["size"] for row in rows) + ((latest_link or {}).get("size") or 0)
    values = {
        "TITLE": "OsEasy-ToolKit",
        "HERO": render_hero(rows, latest_link),
        "LIST": listing,
        "LATEST_FILE": (latest_link or {}).get("name", LATEST_NAME),
        "COUNT": str(len(rows) + (1 if latest_link else 0)),
        "TOTAL": human_size(total),
        "UPDATED": time.strftime("%Y-%m-%d %H:%M", time.localtime()),
    }
    text = template
    for key, value in values.items():
        text = text.replace("{{" + key + "}}", value)
    return text


def load_template(path):
    return io.open(path, encoding="utf-8").read()


def load_cache(dist):
    """磁盘哈希缓存（静态导出用；服务端用内存字典即可）。"""
    try:
        with io.open(os.path.join(dist, ".site-cache.json"), encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save_cache(dist, data):
    path = os.path.join(dist, ".site-cache.json")
    try:
        with io.open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=True)
    except OSError:
        pass                    # 缓存写不进去只是慢一点


__all__ = ["NAME_RE", "LATEST_NAME", "HEAD_LIMIT", "human_size", "parse_name",
           "sha256_of", "scan", "render", "render_hero", "render_list",
           "load_template", "load_cache", "save_cache"]
