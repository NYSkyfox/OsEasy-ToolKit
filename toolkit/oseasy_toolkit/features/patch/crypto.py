# -*- coding: utf-8 -*-
"""Os-Easy 密码学：core.conf /MD5/、Crypto++ Mash、DES-EDE2-CBC + HMAC。

协议（DefaultEncryptorWithMAC 风格）::

    key||iv   = Mash(pp||salt, 24, 200)
    mkey      = Mash(pp, 16, 1)
    keyCheck  = SHA1(pp||salt)[:8]
    blob      = salt(8) | encKeyCheck(8) | encBody(32)   # 96 hex
"""
from __future__ import annotations

import hashlib
import hmac
import os
import re
import shutil

from oseasy_toolkit.features.patch.pe import recompute_conf_sig

_PC1 = [56, 48, 40, 32, 24, 16, 8, 0, 57, 49, 41, 33, 25, 17, 9, 1, 58, 50, 42, 34, 26, 18, 10, 2, 59, 51, 43, 35, 62, 54, 46, 38, 30, 22, 14, 6, 61, 53, 45, 37, 29, 21, 13, 5, 60, 52, 44, 36, 28, 20, 12, 4, 27, 19, 11, 3]
_ROT = [1, 1, 2, 2, 2, 2, 2, 2, 1, 2, 2, 2, 2, 2, 2, 1]
_PC2 = [13, 16, 10, 23, 0, 4, 2, 27, 14, 5, 20, 9, 22, 18, 11, 3, 25, 7, 15, 6, 26, 19, 12, 1, 40, 51, 30, 36, 46, 54, 29, 39, 50, 44, 32, 47, 43, 48, 38, 55, 33, 52, 45, 41, 49, 35, 28, 31]
_IP = [57, 49, 41, 33, 25, 17, 9, 1, 59, 51, 43, 35, 27, 19, 11, 3, 61, 53, 45, 37, 29, 21, 13, 5, 63, 55, 47, 39, 31, 23, 15, 7, 56, 48, 40, 32, 24, 16, 8, 0, 58, 50, 42, 34, 26, 18, 10, 2, 60, 52, 44, 36, 28, 20, 12, 4, 62, 54, 46, 38, 30, 22, 14, 6]
_EXP = [31, 0, 1, 2, 3, 4, 3, 4, 5, 6, 7, 8, 7, 8, 9, 10, 11, 12, 11, 12, 13, 14, 15, 16, 15, 16, 17, 18, 19, 20, 19, 20, 21, 22, 23, 24, 23, 24, 25, 26, 27, 28, 27, 28, 29, 30, 31, 0]
_SBOX = [
    [14, 4, 13, 1, 2, 15, 11, 8, 3, 10, 6, 12, 5, 9, 0, 7, 0, 15, 7, 4, 14, 2, 13, 1, 10, 6, 12, 11, 9, 5, 3, 8, 4, 1, 14, 8, 13, 6, 2, 11, 15, 12, 9, 7, 3, 10, 5, 0, 15, 12, 8, 2, 4, 9, 1, 7, 5, 11, 3, 14, 10, 0, 6, 13],
    [15, 1, 8, 14, 6, 11, 3, 4, 9, 7, 2, 13, 12, 0, 5, 10, 3, 13, 4, 7, 15, 2, 8, 14, 12, 0, 1, 10, 6, 9, 11, 5, 0, 14, 7, 11, 10, 4, 13, 1, 5, 8, 12, 6, 9, 3, 2, 15, 13, 8, 10, 1, 3, 15, 4, 2, 11, 6, 7, 12, 0, 5, 14, 9],
    [10, 0, 9, 14, 6, 3, 15, 5, 1, 13, 12, 7, 11, 4, 2, 8, 13, 7, 0, 9, 3, 4, 6, 10, 2, 8, 5, 14, 12, 11, 15, 1, 13, 6, 4, 9, 8, 15, 3, 0, 11, 1, 2, 12, 5, 10, 14, 7, 1, 10, 13, 0, 6, 9, 8, 7, 4, 15, 14, 3, 11, 5, 2, 12],
    [7, 13, 14, 3, 0, 6, 9, 10, 1, 2, 8, 5, 11, 12, 4, 15, 13, 8, 11, 5, 6, 15, 0, 3, 4, 7, 2, 12, 1, 10, 14, 9, 10, 6, 9, 0, 12, 11, 7, 13, 15, 1, 3, 14, 5, 2, 8, 4, 3, 15, 0, 6, 10, 1, 13, 8, 9, 4, 5, 11, 12, 7, 2, 14],
    [2, 12, 4, 1, 7, 10, 11, 6, 8, 5, 3, 15, 13, 0, 14, 9, 14, 11, 2, 12, 4, 7, 13, 1, 5, 0, 15, 10, 3, 9, 8, 6, 4, 2, 1, 11, 10, 13, 7, 8, 15, 9, 12, 5, 6, 3, 0, 14, 11, 8, 12, 7, 1, 14, 2, 13, 6, 15, 0, 9, 10, 4, 5, 3],
    [12, 1, 10, 15, 9, 2, 6, 8, 0, 13, 3, 4, 14, 7, 5, 11, 10, 15, 4, 2, 7, 12, 9, 5, 6, 1, 13, 14, 0, 11, 3, 8, 9, 14, 15, 5, 2, 8, 12, 3, 7, 0, 4, 10, 1, 13, 11, 6, 4, 3, 2, 12, 9, 5, 15, 10, 11, 14, 1, 7, 6, 0, 8, 13],
    [4, 11, 2, 14, 15, 0, 8, 13, 3, 12, 9, 7, 5, 10, 6, 1, 13, 0, 11, 7, 4, 9, 1, 10, 14, 3, 5, 12, 2, 15, 8, 6, 1, 4, 11, 13, 12, 3, 7, 14, 10, 15, 6, 8, 0, 5, 9, 2, 6, 11, 13, 8, 1, 4, 10, 7, 9, 5, 0, 15, 14, 2, 3, 12],
    [13, 2, 8, 4, 6, 15, 11, 1, 10, 9, 3, 14, 5, 0, 12, 7, 1, 15, 13, 8, 10, 3, 7, 4, 12, 5, 6, 11, 0, 14, 9, 2, 7, 11, 4, 1, 9, 12, 14, 2, 0, 6, 10, 13, 15, 3, 5, 8, 2, 1, 14, 7, 4, 10, 8, 13, 15, 12, 9, 0, 3, 5, 6, 11]]
_P = [15, 6, 19, 20, 28, 11, 27, 16, 0, 14, 22, 25, 4, 17, 30, 9, 1, 7, 23, 13, 31, 26, 2, 8, 18, 12, 29, 5, 21, 10, 3, 24]
_FP = [39, 7, 47, 15, 55, 23, 63, 31, 38, 6, 46, 14, 54, 22, 62, 30, 37, 5, 45, 13, 53, 21, 61, 29, 36, 4, 44, 12, 52, 20, 60, 28, 35, 3, 43, 11, 51, 19, 59, 27, 34, 2, 42, 10, 50, 18, 58, 26, 33, 1, 41, 9, 49, 17, 57, 25, 32, 0, 40, 8, 48, 16, 56, 24]


def _s2b(d):
    r = [0] * (len(d) * 8)
    p = 0
    for ch in d:
        for i in range(7, -1, -1):
            r[p] = 1 if ch & (1 << i) else 0
            p += 1
    return r


def _b2s(b):
    r = bytearray()
    c = 0
    for i, x in enumerate(b):
        c += x << (7 - (i % 8))
        if i % 8 == 7:
            r.append(c)
            c = 0
    return bytes(r)


def _perm(t, b):
    return [b[x] for x in t]


class Des(object):
    """单 DES（ECB 单块），转写自 pyDes（MIT）。"""

    def __init__(self, k8):
        k = _perm(_PC1, _s2b(k8))
        l, r = k[:28], k[28:]
        self.kn = []
        for rot in _ROT:
            for _ in range(rot):
                l.append(l.pop(0))
                r.append(r.pop(0))
            self.kn.append(_perm(_PC2, l + r))

    def _cry(self, blk, dec):
        blk = _perm(_IP, blk)
        l, r = blk[:32], blk[32:]
        it = 15 if dec else 0
        step = -1 if dec else 1
        for _ in range(16):
            tr = r[:]
            r = [x ^ y for x, y in zip(_perm(_EXP, r), self.kn[it])]
            bo = [0] * 32
            p = 0
            for j in range(8):
                g = r[j * 6:(j + 1) * 6]
                m = (g[0] << 1) + g[5]
                n = (g[1] << 3) + (g[2] << 2) + (g[3] << 1) + g[4]
                v = _SBOX[j][(m << 4) + n]
                bo[p:p + 4] = [(v >> 3) & 1, (v >> 2) & 1, (v >> 1) & 1, v & 1]
                p += 4
            r = [x ^ y for x, y in zip(_perm(_P, bo), l)]
            l = tr
            it += step
        return _perm(_FP, r + l)

    def ecb(self, b8, dec=False):
        return _b2s(self._cry(_s2b(b8), dec))


def ede2(k16):
    d1, d2 = Des(k16[:8]), Des(k16[8:16])
    enc = lambda b: d1.ecb(d2.ecb(d1.ecb(b), True), False)
    dec = lambda b: d1.ecb(d2.ecb(d1.ecb(b, True), False), True)
    return enc, dec


def cbc(key, prev, data, dec):
    """CBC（ECB + XOR），prev 可由调用方指定以支持跨块链。"""
    enc, dcr = ede2(key)
    out = b""
    for i in range(0, len(data), 8):
        blk = data[i:i + 8]
        if dec:
            out += bytes(a ^ b for a, b in zip(dcr(blk), prev))
            prev = blk
        else:
            prev = enc(bytes(a ^ b for a, b in zip(blk, prev)))
            out += prev
    return out


# 兼容旧名
pw_cbc = cbc


PW_ANCHOR = b"1e7b44beea882d13"
PW_PASSPHRASE = "1e7b44beea882d13636bc0290083b24ac3d2dec66fb17163fef8792635e1481cd122d7a4fb0e4db9448a87cb612c191d59a5724360a83ccf1ebfa3069d8fa6233305192041d28626e40c19a86537e4de948cebc6e6fadc017372c77d7c38416962776c6f504ec009796eadc16f8b3c95354fd9b65cf62fb7cb9b226895e972d23fec064ebc66c3b4f6282f3f41b8695cdc56eee20e36eeff044b0005017aea9ca75f13a58acadb2309394404d7254c7aaabe22d931e4973baf6bc10288e0b810e270e3deed2114a3eab79f5f033a8afd16bbbd77d432e52ce64726ec072c428c4738ec549df395175af3b568c73e812a18c94024596d92f25d80b2db7958e21bcb56825a2a716931e7b83eef584f491f74dc477352c5925ea51fe1349cb8be26b636d5dca34e6e3f06891ee7284cc74357fb9245bcb4b36f9ff23203e88c73d628c1b8766a355c579af42227e02481d142370eed32b7177c166f677885f92017db9e1a9953da761c80ae7c7d5a1f65561fb7a3eab25c7ac511c153caf3ca86c50a41a53b5d474659e1ef28b78e5bd87dacaef120d7c89fa8006953715"


def mash(inp, out_len, iters=200):
    dig = 20
    rounds = out_len // dig + (1 if out_len % dig else 0)
    buf = b"".join(hashlib.sha1(bytes([i >> 8, i & 0xFF]) + inp).digest()
                   for i in range(0, rounds * dig, dig))
    for _ in range(iters - 1):
        buf = b"".join(hashlib.sha1(bytes([i >> 8, i & 0xFF]) + buf).digest()
                       for i in range(0, len(buf), dig))
    return buf[:out_len]


def keys(pp, salt):
    k = mash(pp.encode("ascii") + salt, 24, 200)
    return k[:16], k[16:24]


def mackey(pp):
    return mash(pp.encode("ascii"), 16, 1)


def keycheck(pp, salt):
    return hashlib.sha1(pp.encode("ascii") + salt).digest()[:8]


def decrypt(blob, pp):
    """48 字节 blob -> 明文字节串；失败抛 ValueError。"""
    if len(blob) != 48:
        raise ValueError("密文长度错误：%d 字节（应为 48）" % len(blob))
    salt, ekc, body = blob[:8], blob[8:16], blob[16:48]
    k, iv = keys(pp, salt)
    if cbc(k, iv, ekc, True) != keycheck(pp, salt):
        raise ValueError("密钥校验失败（passphrase 与样本不符，或版本不同）")
    plain = cbc(k, ekc, body, True)
    pad = plain[-1] if plain else 0
    if not (1 <= pad <= 8) or plain[-pad:] != bytes([pad]) * pad:
        raise ValueError("PKCS#7 填充无效（密文损坏）")
    content = plain[:-pad]
    if len(content) < 20:
        raise ValueError("内容过短，缺少 HMAC")
    msg, mac = content[:-20], content[-20:]
    # 常数时间比较：避免按字节短路泄露 HMAC 前缀（R43）
    if not hmac.compare_digest(hmac.new(mackey(pp), msg, hashlib.sha1).digest(), mac):
        raise ValueError("HMAC 校验失败（密文被篡改）")
    return msg


def encrypt(pt, pp):
    salt = os.urandom(8)
    k, iv = keys(pp, salt)
    ekc = cbc(k, iv, keycheck(pp, salt), False)
    body = pt + hmac.new(mackey(pp), pt, hashlib.sha1).digest()
    # PKCS#7：len(body) % 8 == 0 时补 8 字节，其余补 1..7 字节；
    # 8 - len % 8 的取值恒在 1..8，旧写的 "or 8" 是死代码（R43），密文格式不变。
    pad = 8 - len(body) % 8
    body = cbc(k, ekc, body + bytes([pad]) * pad, False)
    return (salt + ekc + body).hex().upper()


_EXTRACT_CACHE = {}


def extract_passphrase(exe_path):
    try:
        st = os.stat(exe_path)
        key = (st.st_mtime, st.st_size)
    except Exception:
        return None
    hit = _EXTRACT_CACHE.get(exe_path)
    if hit and hit[0] == key:
        return hit[1]
    try:
        d = open(exe_path, "rb").read()
    except Exception:
        _EXTRACT_CACHE[exe_path] = (key, None)
        return None
    o = d.find(PW_ANCHOR)
    res = None
    if o >= 0:
        e = d.find(b"\x00", o)
        if e >= 0:
            try:
                res = d[o:e].decode("ascii")
            except Exception:
                res = None
    _EXTRACT_CACHE[exe_path] = (key, res)
    return res


def passphrase(exe_path=None, conf_path=None):
    """返回 (passphrase, 来源描述)。"""
    cands = []
    if exe_path:
        cands.append(exe_path)
    if conf_path:
        base = os.path.dirname(os.path.abspath(conf_path))
        cands += [os.path.join(base, "Student.exe"), os.path.join(base, "oe", "Student.exe")]
    for c in cands:
        p = extract_passphrase(c)
        if p and len(p) >= 32:
            return p, "提取自 " + os.path.basename(c)
    if PW_PASSPHRASE:
        return PW_PASSPHRASE, "内置常量"
    raise ValueError("未找到 passphrase：请指定 Student.exe 路径")


def conf_field(raw):
    m = re.search(rb"/Password/([0-9A-Fa-f]*)/", raw)
    if not m:
        raise ValueError("core.conf 中未找到 /Password/ 字段")
    return m.group(1).decode("ascii")


def _atomic_write(path, data):
    """原子写盘：同目录 .tmp → flush + fsync → os.replace（R43）。

    与 engine._atomic_write 同构；crypto 不反向依赖 engine，保持自身自足。"""
    tmp = path + ".tmp"
    try:
        with open(tmp, "wb") as fp:
            fp.write(data)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp, path)
    except Exception:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise


def conf_write(conf_path, new_hex, resign=True):
    """改写 core.conf 的 /Password/ 字段（可选重签 /MD5/）。返回新签名或 None。

    R43：① 用 gbk + surrogateescape 往返编解码，非 GBK 字节原样保留
    （旧的 "replace" 会把它们静默洗成 "?"）；② 落盘走 .tmp + fsync + os.replace
    原子替换，绝不出现半截 core.conf；③ 写后回读校验，失败用 .bak 备份回滚。"""
    with open(conf_path, "rb") as fp:
        raw = fp.read()
    text = raw.decode("gbk", "surrogateescape")
    if not re.search(r"/Password/[^/]*/", text):
        raise ValueError("core.conf 中未找到 /Password/ 行")
    text = re.sub(r"/Password/[^/]*/", "/Password/%s/" % new_hex, text, count=1)
    sig = None
    if resign and re.search(r"/MD5/[^/]*/", text):
        sig = recompute_conf_sig(text)
        text = re.sub(r"/MD5/[^/]*/", "/MD5/%s/" % sig, text, count=1)
    out = text.encode("gbk", "surrogateescape")
    bak = conf_path + ".bak"
    if not os.path.exists(bak):
        shutil.copy2(conf_path, bak)
    err = None
    back = None
    try:
        _atomic_write(conf_path, out)
        with open(conf_path, "rb") as fp:
            back = fp.read()
    except (OSError, IOError) as exc:
        err = exc
    if back != out:
        # 写盘失败或回读不一致：立刻用备份回滚，别把坏文件留给现场
        try:
            shutil.copy2(bak, conf_path)
            rolled = "已用备份 %s 回滚" % os.path.basename(bak)
        except (OSError, IOError):
            rolled = "备份回滚也失败，请手工用 %s 恢复" % bak
        raise ValueError("写入 core.conf 失败（%s）；%s"
                         % (err or "回读校验不一致", rolled))
    return sig
