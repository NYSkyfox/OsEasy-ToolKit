# -*- coding: utf-8 -*-
"""二进制/内存 patch 子系统。

子模块:
    tables     补丁数据（方案/内存/扩展目标）
    pe         PE 解析与 core.conf 签名
    crypto     DES-EDE2 + Mash + HMAC（core.conf 密码）
    engine     文件补丁定位/应用/回滚/状态
    memory     运行时内存 patch（门面；原语在 platform/win/process.py，流程在 memory_patch.py）
    memory_patch 内存补丁业务：站点定位/锚点校验/回滚/批量应用
    fake_screen  假截图 payload 与 BMP 处理（默认禁用，见 README 5.8 节与 11 节）
    shellcode  假截图 shellcode 与 BMP 处理
    runtime_unlock  USB / 网络限制运行时解除
    broadcast  MultiClient 广播窗口化方案
    verify     离线校验报告
"""

from . import (broadcast, crypto, engine, memory, pe, runtime_unlock,
               shellcode, tables, verify)  # noqa: F401
