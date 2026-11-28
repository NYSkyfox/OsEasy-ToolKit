# -*- coding: utf-8 -*-
"""OsEasy 学生端配置（core.conf 键值）读写。

    conf.py    CoreConf：按行的键值模型 —— 保留未知键、键顺序、行尾与编码，写盘自动重签 /MD5/
    service.py MMPC 服务状态与重启 —— 角色（TeaSide.ini Flag）只在服务启动时读一次

与补丁层的分工：本包只改「配置值」，不碰程序字节；密文（/Password/）的加解密仍在
features/patch/crypto.py（同一套 Crypto++ 算法）。
"""
from oseasy_toolkit.features.oseasy_config.conf import CoreConf

__all__ = ["CoreConf"]