# -*- coding: utf-8 -*-
"""core.conf 的 `/Password/`（学生端密码）读写 —— 纯逻辑，不 import tkinter。

为什么单独一个文件：界面（`app/gui/pages/oseasy_config/password.py`）只该负责「显示与收集」，
而「读文件 → 取 passphrase → 解密」「加密 → 写回 → 重签」是可复用、可测试的流程，
CLI 与批量脚本也应该能直接调。

密文：48 字节 = salt(8) ‖ encKeyCheck(8) ‖ encBody(32)。
算法原语在 `features/patch/crypto.py`（Crypto++ Mash 200 轮 + DES-EDE2-CBC + HMAC-SHA1），
passphrase 从 `Student.exe` 的锚点提取。
"""
from __future__ import annotations

from oseasy_toolkit.features.patch import crypto


def _read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def read_plain(conf_path, student_exe=None):
    """读 core.conf 的 `/Password/` 并解密。返回 (明文, passphrase 来源)。

    失败时抛异常（缺少 core.conf、缺 passphrase、密文损坏），由调用方决定怎么提示 ——
    界面写日志、CLI 打 stderr，两者都不该把这里的错误文案写死。
    """
    pp, src = crypto.passphrase(student_exe, conf_path)
    raw = _read_bytes(conf_path)
    blob = bytes.fromhex(crypto.conf_field(raw))
    return crypto.decrypt(blob, pp).decode("utf-8", "replace"), src


def write_plain(conf_path, text, student_exe=None):
    """把明文加密后写回 `/Password/` 并重算 `/MD5/`。返回新签名。

    `text` 按 UTF-8 编码；写盘是原子的（crypto.conf_write 里做临时文件 + 替换）。
    """
    pp, _src = crypto.passphrase(student_exe, conf_path)
    blob = crypto.encrypt(text.encode("utf-8"), pp)
    return crypto.conf_write(conf_path, blob, resign=True)


__all__ = ["read_plain", "write_plain"]
