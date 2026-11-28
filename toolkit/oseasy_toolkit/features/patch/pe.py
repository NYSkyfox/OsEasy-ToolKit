# -*- coding: utf-8 -*-
"""PE32/PE32+ 只读解析与 core.conf 签名。"""
from __future__ import annotations

import hashlib
import struct

ALPHA = "NPQR6STU7VWX8YZ9"


def sig_encode(md5hex):
    return "".join(ALPHA[int(c, 16)] for c in md5hex)


def recompute_conf_sig(text):
    """按 core.conf 文本重算 /MD5/ 签名（每行 /k/v/ 取 k+v 拼接后 MD5→字母表）。"""
    parts = []
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("/MD5/"):
            continue
        if s.startswith("/") and s.endswith("/"):
            b = s[1:-1]
            if "/" in b:
                k, v = b.split("/", 1)
                parts.append(k + v)
            else:
                parts.append(b)
        else:
            parts.append(s)
    # 用 surrogateescape 而不是 replace：与 core.conf 的读写（GBK + surrogateescape
    # 往返）保持一致 —— 遇到非 GBK 字节时，"replace" 会把它们洗成 "?"，
    # 于是签名算的是 "?" 而文件里留着原字节，两边对不上。纯 GBK 文本结果不变。
    return sig_encode(hashlib.md5("".join(parts).encode("gbk", "surrogateescape")).hexdigest())


def is_pe(data):
    if len(data) < 0x40 or struct.unpack_from("<H", data, 0)[0] != 0x5A4D:
        return False
    e = struct.unpack_from("<I", data, 0x3C)[0]
    return e + 24 <= len(data) and struct.unpack_from("<I", data, e)[0] == 0x00004550


def image_base(data):
    """可选头里的 ImageBase。

    PE32 与 PE32+ 的字段布局不同：PE32 多一个 BaseOfData(4)，所以 ImageBase 在
    可选头 +28；PE32+ 没有 BaseOfData，在 +24。旧实现一律按 +24 读，PE32 会读到
    BaseOfData 的值（样本上表现为 0xA7000/0xEB000 这类假基址），
    连带 pe_va_to_offset() 对整个 PE32 都算错。
    """
    e = struct.unpack_from("<I", data, 0x3C)[0]
    magic = struct.unpack_from("<H", data, e + 24)[0]
    off = e + 24 + (28 if magic == 0x10B else 24)
    return struct.unpack_from("<Q" if magic == 0x20B else "<I", data, off)[0]


def sections(data):
    """[(name, va, vsize, raw_off, raw_size), ...]"""
    if not is_pe(data):
        return []
    e = struct.unpack_from("<I", data, 0x3C)[0]
    nsec = struct.unpack_from("<H", data, e + 6)[0]
    optsz = struct.unpack_from("<H", data, e + 20)[0]
    sec0 = e + 24 + optsz
    out = []
    for i in range(nsec):
        o = sec0 + i * 40
        name = data[o:o + 8].rstrip(b"\x00").decode("latin1")
        vsize, va, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        out.append((name, va, vsize, rawptr, rawsize))
    return out


def pe_va_to_offset(data, va):
    if not is_pe(data):
        return None
    base = image_base(data)
    rva = va - base
    for _name, vaddr, vsize, rawptr, rawsize in sections(data):
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr)
    return None


def off2sec(data, off):
    for name, va, _vsize, rawptr, rawsize in sections(data):
        if rawptr <= off < rawptr + rawsize:
            return name, va + (off - rawptr)
    return None, None


def rva2off(data, rva):
    """RVA（相对镜像基址）→ (文件偏移, 节名)。

    MEM_PATCHES 里存的是 RVA（运行时按 base+rva 定位），静态换算必须用这个函数，
    不能再减一次 image base。"""
    for name, sva, vsize, rawptr, rawsize in sections(data):
        if sva <= rva < sva + max(vsize, rawsize):
            return rawptr + (rva - sva), name
    return None, None
