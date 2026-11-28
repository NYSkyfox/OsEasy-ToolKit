# -*- coding: utf-8 -*-
"""补丁页的小工具：整份读写文件。"""


def read_bytes(path):
    """读整份文件并立即关句柄（R33）。

    Windows 上 open(...).read() 不关句柄，随后写回同一文件会撞
    PermissionError: 另一个程序正在使用。
    """
    with open(path, "rb") as fh:
        return fh.read()


#: 旧名保留：拆分前本模块内叫 _read_bytes
_read_bytes = read_bytes

__all__ = ["read_bytes", "_read_bytes"]