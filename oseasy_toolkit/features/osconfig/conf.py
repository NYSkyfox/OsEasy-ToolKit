# -*- coding: utf-8 -*-
"""core.conf 的按行键值模型。

为什么不用 ini/ConfigParser：这个文件不是标准 ini ——
  * 每行形如 /Key/Value/，键值都可能带 $ 和空格，值里不再出现斜杠；
  * 还有无值形式 /Key/；
  * 顺序有意义（/MD5/ 是按文件顺序把所有 k+v 拼起来算的）；
  * 编码是 GBK，未知键必须原样保留，行尾可能是 CRLF。
所以这里做「保留全部原始行 + 只替换目标键的值」的最小改动模型。
"""
from __future__ import annotations

import os
import re
import shutil

from oseasy_toolkit.features.patch.pe import recompute_conf_sig

_KV = re.compile(r"^/([^/]+)/(.*)/$")
_BARE = re.compile(r"^/([^/]+)/$")
_MD5 = re.compile(r"^/MD5/")


class _Line(object):
    """一行：kind ∈ kv / bare / md5 / other / blank。raw 为不含行尾的原文字符串。"""

    __slots__ = ("kind", "key", "value", "raw")

    def __init__(self, kind, raw, key=None, value=None):
        self.kind = kind
        self.raw = raw
        self.key = key
        self.value = value


def _classify(raw):
    s = raw.strip()
    if not s:
        return _Line("blank", raw)
    if _MD5.match(s):
        m = _KV.match(s)
        return _Line("md5", raw, "MD5", m.group(2) if m else "")
    m = _KV.match(s)
    if m:
        return _Line("kv", raw, m.group(1), m.group(2))
    m = _BARE.match(s)
    if m:
        return _Line("bare", raw, m.group(1), "")
    return _Line("other", raw)


class CoreConf(object):
    """一份 core.conf：读进来后按键读写，写回时保留一切非目标内容。"""

    def __init__(self, path=None, raw=b"", newline="\r\n"):
        self.path = path
        self.encoding = "gbk"
        self.newline = newline
        self.trailing_newline = True
        self.lines = []
        self._md5_present = False
        if raw:
            self._parse(raw)

    # ---- 读 ----------------------------------------------------------
    @classmethod
    def load(cls, path):
        with open(path, "rb") as fp:
            raw = fp.read()
        obj = cls(path, raw)
        return obj

    def _parse(self, raw):
        text = raw.decode(self.encoding, "surrogateescape")
        self.newline = "\r\n" if "\r\n" in text else "\n"
        self.trailing_newline = text.endswith("\n")
        body = text[:-1] if self.trailing_newline else text
        if not body:
            self.lines = []
            return
        parts = body.split("\n")
        out = []
        for part in parts:
            out.append(_classify(part[:-1] if part.endswith("\r") else part))
        self.lines = out
        self._md5_present = any(ln.kind == "md5" for ln in out)

    def to_text(self):
        return self.newline.join(ln.raw for ln in self.lines)

    def to_bytes(self):
        text = self.to_text()
        if self.trailing_newline:
            text += self.newline
        return text.encode(self.encoding, "surrogateescape")

    # ---- 查询 --------------------------------------------------------
    def keys(self):
        return [ln.key for ln in self.lines if ln.kind in ("kv", "bare")]

    def items(self):
        return [(ln.key, ln.value) for ln in self.lines if ln.kind in ("kv", "bare")]

    def get(self, key, default=None):
        for ln in self.lines:
            if ln.kind in ("kv", "bare") and ln.key == key:
                return ln.value
        return default

    def has(self, key):
        return any(ln.kind in ("kv", "bare") and ln.key == key for ln in self.lines)

    def signature(self):
        """文件里当前记录的 /MD5/ 值（没有这一行时返回 None）。"""
        for ln in self.lines:
            if ln.kind == "md5":
                return ln.value
        return None

    # ---- 修改 --------------------------------------------------------
    def set(self, key, value):
        """设置一个值；返回值表示是否真的改了（原值相同则不动，保持文件字节不变）。"""
        value = "" if value is None else str(value)
        for ln in self.lines:
            if ln.kind in ("kv", "bare") and ln.key == key:
                if ln.kind == "kv" and ln.value == value:
                    return False
                ln.kind = "kv"
                ln.value = value
                ln.raw = "/%s/%s/" % (key, value)
                return True
        # 文件里没有这个键：追加到末尾（官方工具也是"缺就补"）
        self.lines.append(_Line("kv", "/%s/%s/" % (key, value), key, value))
        return True

    def add_comment_safe_noop(self):
        """占位：本模型不写注释（core.conf 没有注释语法）。"""
        return None

    def sort_keys(self):
        """按键的 ASCII 升序重排（官方用 std::map，写出的文件就是这个顺序）。

        官方会把空行/非 /k/v/ 行丢掉；我们不丢，统一挪到末尾保序保留，
        避免"顺手删掉未知内容"。返回值表示是否发生了改动。
        """
        keyed = [ln for ln in self.lines if ln.kind in ("kv", "bare", "md5")]
        rest = [ln for ln in self.lines if ln.kind not in ("kv", "bare", "md5")]
        before = list(self.lines)
        self.lines = sorted(keyed, key=lambda ln: ln.key) + rest
        return [id(x) for x in before] != [id(x) for x in self.lines]

    # ---- 签名 --------------------------------------------------------
    def resign(self):
        """重算 /MD5/ 并写回那一行；文件里没有 /MD5/ 时返回 None。"""
        idx = None
        for i, ln in enumerate(self.lines):
            if ln.kind == "md5":
                idx = i
                break
        if idx is None:
            return None
        sig = recompute_conf_sig(self.to_text())
        self.lines[idx] = _Line("md5", "/MD5/%s/" % sig, "MD5", sig)
        return sig

    # ---- 写 ----------------------------------------------------------
    def save(self, path=None, resign=True, backup=True):
        """原子写回（同目录 .tmp + fsync + os.replace），可选 .bak 与重签。返回签名或 None。"""
        target = path or self.path
        if not target:
            raise ValueError("没有目标路径")
        sig = self.resign() if resign else None
        data = self.to_bytes()
        if backup and os.path.exists(target):
            bak = target + ".bak"
            if not os.path.exists(bak):
                shutil.copy2(target, bak)
        tmp = target + ".tmp"
        try:
            with open(tmp, "wb") as fp:
                fp.write(data)
                fp.flush()
                os.fsync(fp.fileno())
            os.replace(tmp, target)
        except Exception:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass
            raise
        self.path = target
        return sig


__all__ = ["CoreConf"]