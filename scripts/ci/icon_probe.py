#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""图标管线探针：在真 Windows 上验证 shell 图标提取 → PNG 编码这条链。

为什么需要单独探针：整条链（SHGetFileInfoW / GetIconInfo / GetDIBits / PNG 编码）
只有 Windows 有，Linux 上只能验证「不崩、退化成无图标」。这里把结果打成 JSON，
CI 摘要里直接能看：每种扩展名拿到多大、多少字节、PNG 签名对不对、透明像素占比。

用法：python scripts/ci/icon_probe.py [--json-out icon.json]
"""
from __future__ import annotations

import argparse
import json
import os
import struct
import sys
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)


def _utf8_stdout():
    """CI 的 pwsh 默认 cp1252：中文一律用 UTF-8 输出，失败就退回字节写。"""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def png_info(data):
    """读 PNG 的 IHDR 与解压后的 alpha 统计，用来判断图标是不是真的画出来了。"""
    if not data or data[:8] != b"\x89PNG\r\n\x1a\n":
        return {"ok": False, "reason": "不是 PNG"}
    pos, width, height, idat = 8, 0, 0, b""
    while pos + 8 <= len(data):
        length = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            width, height = struct.unpack(">II", payload[:8])
        elif kind == b"IDAT":
            idat += payload
        pos += 12 + length
    try:
        raw = zlib.decompress(idat)
    except Exception as exc:                   # noqa: BLE001
        return {"ok": False, "reason": "IDAT 解不开: %s" % exc}
    stride = width * 4 + 1
    opaque = transparent = 0
    colours = set()
    for row in range(height):
        line = raw[row * stride + 1:(row + 1) * stride]
        for x in range(0, len(line), 4):
            colours.add(bytes(line[x:x + 4]))
            if line[x + 3] == 0:
                transparent += 1
            else:
                opaque += 1
    # 第一个像素的原始 RGBA：全透明故障时靠它判断是「alpha 通道没读到」还是
    # 「掩码判断反了」，比只看 alpha_ratio 有用
    first = tuple(raw[1:5]) if raw else ()
    return {"ok": True, "width": width, "height": height, "bytes": len(data),
            "opaque": opaque, "transparent": transparent,
            "first_pixel_rgba": list(first),
            "distinct_colours": len(colours),
            "alpha_ratio": round(opaque / float(max(1, opaque + transparent)), 3)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="shell 图标管线探针")
    ap.add_argument("--json-out", default="")
    args = ap.parse_args(argv)
    _utf8_stdout()

    from oseasy_toolkit.platform.win import shell_icons

    report = {"platform": sys.platform, "available": False, "files": {}}
    if not shell_icons.available():
        report["reason"] = "非 Windows（本机只能验退化路径）"
    else:
        report["available"] = True
        report["icon_size"] = shell_icons.small_icon_size()
        for key in (".txt", ".png", ".exe", ".dll", ".zip", ".pdf", "",
                    shell_icons.DIR_KEY):
            data = shell_icons.icon_png(key)
            info = png_info(data)
            info["key"] = key or "（无扩展名）"
            report["files"][key or "none"] = info
        # 缓存第二次调用必须是同一个对象内容（不打 DLL 也一致）
        first = shell_icons.icon_png(".txt")
        second = shell_icons.icon_png(".txt")
        report["cache_stable"] = first == second
    text = json.dumps(report, ensure_ascii=False, indent=1)
    print(text)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    bad = [k for k, v in report["files"].items() if not v.get("ok")]
    if report["available"] and bad:
        print("有图标取不到: %s" % bad, file=sys.stderr)
        return 1
    # 全透明 = 图标在界面上等于不存在，必须当失败处理（第一版就是栽在这里：
    # PNG 合法、尺寸正确、alpha_ratio 却是 0，只看 ok 字段完全发现不了）
    blank = [k for k, v in report["files"].items()
             if v.get("ok") and not v.get("alpha_ratio")]
    if report["available"] and blank:
        print("图标内容全透明（读到了但画不出来）: %s" % blank, file=sys.stderr)
        return 1
    # 纯色 = 位图没读到（GetDIBits 失败时全是 0），比 alpha 检查更早暴露问题
    flat = [k for k, v in report["files"].items()
            if v.get("ok") and v.get("distinct_colours", 0) <= 1]
    if report["available"] and flat:
        print("图标是纯色（位图没读到）: %s" % flat, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
