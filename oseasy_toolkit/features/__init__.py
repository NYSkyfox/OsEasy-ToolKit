# -*- coding: utf-8 -*-
"""功能域：会话对象与业务流程（回调日志，不碰 tkinter，不直接 print）。

按协议族/能力分包，子模块按需导入（本包不做 package 级 eager import）：

    proto9003/    9003 TCP 协议族：teacher / student / zero_file
    udp/          UDP 命令族：mmpc9030 / lisshelper
    discovery/    局域网发现：扫描、ARP 二层、教师机定位、扫描缓存
    screencast/   屏幕广播：组播接收 + 外部播放器
    agent/        回连 Agent（PowerShell / Python 双模式）
    capture/      实时抓包
    crash/        崩溃/稳定性实验
    patch/        文件与内存补丁
    scan/         端口探测与网段解析
    unlock/       锁屏解锁
    preferences/  跨会话偏好

本包下模块多半依赖平台能力（ctypes/winapi），一次导入会拉起全部功能，
所以调用方请写 `from oseasy_toolkit.features.<包> import <模块>`。
"""

__all__ = [
    "proto9003", "udp", "discovery", "screencast", "agent",
    "capture", "crash", "patch", "scan", "unlock", "preferences",
]
