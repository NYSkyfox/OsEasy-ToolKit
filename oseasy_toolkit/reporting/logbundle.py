# -*- coding: utf-8 -*-
"""把各页日志打成一个 zip：一页一个 .log，另加一份 index.txt。

为什么放在 reporting 层：这里只做**纯逻辑**（命名、过滤、写 zip、统计），不碰 tkinter，
所以能在 Linux 上直接单测；菜单层只负责把每个页面的日志正文收上来。

空页面也写进 index.txt（标成「空」），这样看 zip 的人能分清「这页本来就没日志」和
「这页被漏掉了」—— 排障时这两件事含义完全不同。
"""
from __future__ import annotations

import re
import time
import zipfile

__all__ = ["INDEX_NAME", "FILE_SUFFIX", "NAME_PREFIX", "safe_title", "entry_name",
           "bundle_name", "human_size", "plan", "stats", "index_text", "build_zip"]

#: zip 里的索引文件名
INDEX_NAME = "index.txt"
#: 每页日志的后缀与 zip 文件名前缀（前缀用 ASCII：旧解压工具对中文名不一定友好）
FILE_SUFFIX = ".log"
NAME_PREFIX = "OsEasyToolKit-logs-"

#: 文件名里不能出现的字符（Windows 的保留集）+ 控制字符
_BAD_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]+')
_SPACES = re.compile(r"\s+")
_MAX_TITLE = 60


def safe_title(title, fallback="page"):
    """把页面标题变成能当文件名的样子：空白压成下划线，非法字符换掉，截断。"""
    text = _SPACES.sub("_", (title or "").strip())
    text = _BAD_CHARS.sub("_", text)
    text = text.strip("._-")
    return (text or fallback)[:_MAX_TITLE]


def entry_name(index, title):
    """zip 内文件名：01_9030_命令Agent.log（两位序号，便于按界面顺序读）。"""
    return "%02d_%s%s" % (index, safe_title(title), FILE_SUFFIX)


def bundle_name(now=None):
    """建议的 zip 文件名（ASCII 前缀 + 时间戳，谁发来的、什么时候的一眼可辨）。"""
    return NAME_PREFIX + (now or time.strftime("%Y%m%d-%H%M%S")) + ".zip"


def human_size(size):
    """人看的体积：B / KB / MB。"""
    size = int(size or 0)
    if size < 1024:
        return "%d B" % size
    if size < 1024 * 1024:
        return "%.1f KB" % (size / 1024.0)
    return "%.1f MB" % (size / (1024.0 * 1024.0))


def _body(text):
    """日志正文：保证以换行结尾（追加拼接时不会两条挤在一行）。"""
    body = text or ""
    if body and not body.endswith("\n"):
        body += "\n"
    return body


def _filled(text):
    return bool((text or "").strip())


def plan(items):
    """给每个页面算一行，返回 [(序号, 标题, 是否为空, zip 文件名, 字节数, 行数)]。

    items 是 [(标题, 正文)]，顺序即界面顺序。空页面也占一行（文件名为空串），
    序号仍然连续 —— 序号是「界面上的第几页」，不是「写进去的第几个文件」。
    """
    out = []
    written = 0
    for number, (title, text) in enumerate(items or (), 1):
        if not _filled(text):
            out.append((number, title, True, "", 0, 0))
            continue
        body = _body(text)
        written += 1
        out.append((number, title, False, entry_name(written, title),
                    len(body.encode("utf-8")), body.count("\n")))
    return out


def stats(items):
    """统计：总页数 / 有内容 / 空 / 总字节 / 总行数。"""
    rows = plan(items)
    written = [row for row in rows if not row[2]]
    return {
        "pages": len(rows),
        "written": len(written),
        "empty": len(rows) - len(written),
        "bytes": sum(row[4] for row in written),
        "lines": sum(row[5] for row in written),
    }


def index_text(items, version="", now=None):
    """index.txt 的正文：一页一行，空页面标「空」，末尾写明不上传。"""
    summary = stats(items)
    stamp = now or time.strftime("%Y-%m-%d %H:%M:%S")
    lines = [
        "OsEasy-ToolKit 全部页日志",
        "生成时间: %s" % stamp,
        "版本    : %s" % (version or "-"),
        "页面数  : %d（有内容 %d，空 %d）" % (summary["pages"], summary["written"],
                                              summary["empty"]),
        "",
        "序号 | 页面 | 大小 | 行数 | zip 内文件",
        "---- | ---- | ---- | ---- | ------------",
    ]
    for number, title, empty, name, size, rows in plan(items):
        lines.append("%02d | %s | %s | %d 行 | %s"
                     % (number, title, human_size(size) if not empty else "0 B",
                        rows, name or "-（空，未写入）"))
    lines += ["", "日志仅存本机，不上传。"]
    return "\n".join(lines) + "\n"


def build_zip(path, items, version="", now=None):
    """写 zip：每页一个 .log（UTF-8），外加 index.txt。返回统计 dict。"""
    rows = plan(items)
    bodies = [_body(text) for _title, text in (items or ())]
    written = []
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as bundle:
        for (number, title, empty, name, _size, _rows) in rows:
            if empty:
                continue
            bundle.writestr(name, bodies[number - 1].encode("utf-8"))
            written.append(name)
        bundle.writestr(INDEX_NAME, index_text(items, version=version,
                                               now=now).encode("utf-8"))
    summary = stats(items)
    summary["path"] = path
    summary["entries"] = written
    return summary
