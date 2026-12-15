# -*- coding: utf-8 -*-
"""VOI 还原模式：读状态、改还原方式、策略与组件控制。

目录内分工：

    state.py    聚合快照（驱动/服务/配置/补丁），首页与页面共用
    restore.py  改还原类型：备份 -> 写回 -> 回读校验 -> 失败回灌
    patch.py    ImageManageHelper.dll 的策略写入点补丁（6 处）
    policy.py   服务端策略地址（plugin.json 的 serveraddr，只读）
    logs.py     VoiClient.log / ImageManage.log 的定位与筛选
"""
from __future__ import annotations

__all__ = ["restore", "state", "patch", "policy", "logs"]
