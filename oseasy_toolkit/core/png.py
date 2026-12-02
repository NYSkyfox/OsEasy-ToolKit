# -*- coding: utf-8 -*-
"""最小 PNG 编码器（纯标准库）：把 RGBA 像素编码成 PNG 字节。

为什么需要它：Windows 的 shell 图标是 HICON 句柄，Tk 只认图片字节；而 Tk 8.6 的
PhotoImage 支持 PNG/GIF/PPM，**不支持 BMP**，所以不能直接把 DIB 丢给 Tk。
也没有必要为此引入 Pillow（打包体积 + 一个第三方依赖只为了 16x16 的图标）。

只实现编码器需要的那一小部分：8 位 RGBA、无隔行、每行 filter 0。
解码器不在这里，本工具不读 PNG。
"""

import struct
import zlib

#: PNG 文件签名
SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _chunk(kind, payload):
    """一个 PNG 块：长度 + 类型 + 数据 + CRC32(类型+数据)。"""
    body = kind + payload
    return (struct.pack(">I", len(payload)) + body
            + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))


def encode_rgba(width, height, pixels):
    """把 RGBA 字节串编码成 PNG 字节。

    width/height 必须为正；pixels 长度必须是 width*height*4。任何不合法的输入
    都抛 ValueError —— 图标坏掉可以退化成「没有图标」，但不能悄悄画出花屏。
    """
    width, height = int(width), int(height)
    if width <= 0 or height <= 0:
        raise ValueError("PNG 尺寸非法: %dx%d" % (width, height))
    want = width * height * 4
    if len(pixels) != want:
        raise ValueError("像素长度应为 %d，实际 %d" % (want, len(pixels)))
    stride = width * 4
    # 每行前面补一个 filter 字节（0 = None）；图标是小图，不做逐行预测反而更快
    raw = bytearray()
    for row in range(height):
        start = row * stride
        raw.append(0)
        raw += pixels[start:start + stride]
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"".join((SIGNATURE,
                     _chunk(b"IHDR", ihdr),
                     _chunk(b"IDAT", zlib.compress(bytes(raw), 9)),
                     _chunk(b"IEND", b"")))


__all__ = ["SIGNATURE", "encode_rgba"]
