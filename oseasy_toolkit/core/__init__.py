# -*- coding: utf-8 -*-
"""纯函数与传输层：协议编解码、TLV、地址解析、UDP 总线、x86 字节工具。

本层不依赖任何上层模块，也不做 IO 之外的副作用（transport 收发网络是唯一例外）。
"""

from . import net, protocol, transport, x86  # noqa: F401
