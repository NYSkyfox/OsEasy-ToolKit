# -*- coding: utf-8 -*-
"""把 dist/ 发布包导出成静态 index.html（可选；线上由 dl_server 动态渲染）。

线上站点跑的是 scripts/dl_server.py（每个请求按目录现状渲染），所以**日常发版不需要
跑这个脚本**。它存在的理由只有两个：

  * 想把 dist/ 直接拷给别人、连同页面一起看（离线留档）；
  * 想临时换成 nginx 直接托管 dist/ 这种零进程方案时的兜底。

渲染逻辑全在 scripts/site_render.py，这里只负责读模板、写文件、打印结果——
两份消费者共用一份渲染，不会出现「服务端和导出页长得不一样」。
"""
from __future__ import annotations

import argparse
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import site_render as R  # noqa: E402

ROOT = os.path.dirname(HERE)
DEFAULT_DIST = os.path.join(ROOT, "dist")
DEFAULT_TEMPLATE = os.path.join(HERE, "site", "template.html")


def build(dist=None, template=None, out_name="index.html"):
    """写 index.html，返回 (路径, 字节数, 包数量)。"""
    dist = dist or DEFAULT_DIST
    tpl = R.load_template(template or DEFAULT_TEMPLATE)
    html = R.render(dist, tpl, R.load_cache(dist))
    path = os.path.join(dist, out_name)
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    rows, latest = R.scan(dist)
    return path, len(html.encode("utf-8")), len(rows) + (1 if latest else 0)


def main(argv=None):
    ap = argparse.ArgumentParser(description="导出 dist 下载页（静态）")
    ap.add_argument("--dist", default=DEFAULT_DIST, help="发行包目录（默认 dist/）")
    ap.add_argument("--template", default=DEFAULT_TEMPLATE, help="页面模板")
    ap.add_argument("--quiet", action="store_true", help="只输出一行结果")
    args = ap.parse_args(argv)
    path, size, count = build(args.dist, args.template)
    if args.quiet:
        print("%s  %d 字节  %d 个包" % (path, size, count))
    else:
        print("已生成 %s" % path)
        print("  大小: %s" % R.human_size(size))
        print("  发布包: %d 个（含固定链接）" % count)
        print("  提示: 线上站点由 dl_server.py 动态渲染，本文件只有离线/归档用途")
    return 0


if __name__ == "__main__":
    sys.exit(main())
