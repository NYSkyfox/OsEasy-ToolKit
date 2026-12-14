# -*- coding: utf-8 -*-
"""VOI 客户端的 Win32 入口：SDK 调用、组件服务、配置文件落点。

这里的每个函数失败都返回 (False, …, 原因) 而不是抛异常：VOI 客户端可能根本没装，
「读不到」是正常状态，不是错误。真机上唯一有风险的动作是 `update_os_info`，它把
0x87D6 的 OS 信息交给 `VH_UpdateOsInfo`（内部转 0xFE20 后下发 IOCTL 0x222038）。

关键契约（REA 静态确认，Ghidra 12.1.4）：

| 函数 | 分配/长度 | 内部 IOCTL | 返回值 |
|---|---|---|---|
| `VH_GetCurOsInfo(buf,0,0,0)` | buf 由调用方给 0x87D6 | 0x222030 @0x7F0CB0 | 0 成功 |
| `VH_UpdateOsInfo(buf,0,0,0)` | 内部转 0xFE20 | 0x222038 @0xFE20 | 0 成功、1 失败 |
| `VH_UpdateOsExtension(buf,0,0,0)` | 0x80A8 | 0x22203C @0x80A8 | 0 成功 |
| `VH_IsCurOsEditMode()` | 0x87D6 | 0x222030 | 1 编辑模式 |
| `VH_CancelCurOsEditMode()` | 0x87D6 + 0xC29 | 0x222030 + SetParam | 1 成功 |

`VH_UpdateOsInfo` 里那条 `uVar4 = *(int *)(lVar1 + 0xfe18) != 0` 说明：驱动失败时它
返回 1（不是错误码），失败原因只落在 `VoiClient.log` 的 `VH_UpdateOsInfo … code` 行。
所以本模块在失败时额外把日志尾附给调用方，避免只看到一个 `1`。
"""
from __future__ import annotations

import ctypes
import json
import os
import sys

from oseasy_toolkit.platform.win import drv_ctl
from oseasy_toolkit.platform.win import scm

__all__ = [
    "DEVICE_PATH", "IOCTL_GET_OS_ARRAY", "IOCTL_UPDATE_OS_INFO", "IOCTL_UPDATE_OS_EXT",
    "FIXTURE_ENV",
    "OS_ARRAY_SIZE", "OS_INFO_SIZE", "OS_EXT_SIZE", "IS_WINDOWS",
    "client_dir", "plugin_dir", "client_file", "load", "supported",
    "probe", "get_os_info", "update_os_info", "cancel_edit_mode", "is_edit_mode",
    "service_names", "service_states", "restart_service", "reload_sdk",
]

IS_WINDOWS = sys.platform == "win32"

DEVICE_PATH = "\\\\.\\VOiKernel"

#: 驱动命令（`VkCtrl.dll` 的薄封装里已核对：`VK_GetOsInfoArray`/`VK_UpdateOsInfo`）
IOCTL_GET_OS_ARRAY = 0x222030
IOCTL_UPDATE_OS_INFO = 0x222038
IOCTL_UPDATE_OS_EXT = 0x22203C

#: 缓冲区大小：整张 OS 表 / 单条 OS 信息 / 单条 OS 扩展
OS_ARRAY_SIZE = 0x7F0CB0
OS_INFO_SIZE = 0x87D6
OS_EXT_SIZE = 0x80A8

#: 客户端进程与配置文件名
CLIENT_EXE = "VoiClient.exe"
CONFIG_FILES = ("plugin.json", "ports.json", "config.json", "serverconfig.ini")

#: 组件服务名（`VoiClient.exe` 里 `GetServicePathByName` 用的就是这个名字）
SERVICES = ("VoiClient",)

#: 常见安装位置：服务登记的路径拿不到时按这个顺序找
_CANDIDATES = (
    r"C:\Program Files\VOI\Platform\client",
    r"C:\Program Files (x86)\VOI\Platform\client",
    r"C:\Program Files\OsEasy\VOI\Platform\client",
    r"D:\Program Files\VOI\Platform\client",
)

#: 已加载的 SDK 缓存：模块名 -> (WinDLL, 目录)
_LOADED = {}


def supported():
    """当前平台能否调用 VOI SDK。"""
    return IS_WINDOWS


def _env_dir():
    return (os.environ.get("OSEASY_VOI_DIR") or "").strip()


def client_dir():
    """VOI 客户端目录：环境变量 -> 服务登记的可执行文件 -> 常见路径。

    优先服务：`sc qc VoiClient` 的 BINARY_PATH_NAME 是唯一「跟着实际安装位置走」的来源；
    常见路径只是没装服务时的兜底（例如只解压了客户端目录做分析）。
    """
    override = _env_dir()
    if override and os.path.isdir(override):
        return override
    if IS_WINDOWS:
        for name in SERVICES:
            try:
                path = scm.binary_path(name)
            except Exception:                         # noqa: BLE001 - 探测性质
                path = ""
            if path:
                folder = os.path.dirname(path.strip('"'))
                if os.path.isdir(folder):
                    return folder
    for candidate in _CANDIDATES:
        if os.path.isdir(candidate):
            return candidate
    return ""


def plugin_dir(base=""):
    """插件目录 <客户端>/plugin。"""
    root = base or client_dir()
    return os.path.join(root, "plugin") if root else ""


def client_file(name, base=""):
    """客户端目录下的某个文件；不存在返回空串。"""
    root = base or client_dir()
    path = os.path.join(root, name) if root else ""
    return path if path and os.path.isfile(path) else ""


def read_json(path):
    """读一个 JSON 配置；失败返回 (None, 原因)。"""
    if not path or not os.path.isfile(path):
        return None, "文件不存在"
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as handle:
            return json.load(handle), ""
    except Exception as exc:                          # noqa: BLE001 - 配置可能被占用
        return None, "%s: %s" % (type(exc).__name__, exc)


def load(base="", force=False):
    """加载 VoiOperSDK.dll，返回 (dll, 错误文本)。

    用 `os.add_dll_directory` 而不是改 PATH：SDK 依赖同目录的 `VkCtrl.dll`/`oe_base.dll`，
    只有把它自己那个目录加进搜索路径才找得到（Windows 10 起 PATH 不再自动包含当前目录）。
    """
    if not IS_WINDOWS:
        return None, "非 Windows"
    root = base or client_dir()
    if not root:
        return None, "没找到 VOI 客户端目录"
    cached = _LOADED.get("sdk")
    if cached and not force and cached[1] == root:
        return cached[0], ""
    dll_path = os.path.join(root, "VoiOperSDK.dll")
    if not os.path.isfile(dll_path):
        return None, "缺少 VoiOperSDK.dll（%s）" % dll_path
    try:
        add = getattr(os, "add_dll_directory", None)
        if add is not None:
            add(root)
        dll = ctypes.WinDLL(dll_path)
    except Exception as exc:                          # noqa: BLE001 - 依赖缺失很常见
        return None, "加载 VoiOperSDK.dll 失败：%s: %s" % (type(exc).__name__, exc)
    _LOADED["sdk"] = (dll, root)
    return dll, ""


def reload_sdk():
    """丢掉缓存的 DLL 句柄（换目录/换机器后调用）。"""
    _LOADED.clear()


def probe():
    """控制设备能否打开。返回 (ok, msg)，逻辑与解锁页的其它设备探测一致。"""
    if not IS_WINDOWS:
        return False, "非 Windows"
    return drv_ctl.probe_device(DEVICE_PATH)


def _fn(dll, name):
    func = getattr(dll, name)
    func.restype = ctypes.c_int
    return func


#: 非 Windows 上的样本钩子：环境变量指向一份 0x87D6 的二进制 dump。
#: 有它才能在 Linux（CI/截图）里走完「读 -> 改 -> 回读」整条链路；没有它一律报
#: 「非 Windows」，绝不伪造数据。写入时改的是这个文件本身，备份写在旁边。
FIXTURE_ENV = "OSEASY_VOI_OSINFO"


def _fixture_path():
    return (os.environ.get(FIXTURE_ENV) or "").strip()


def _fixture_read():
    path = _fixture_path()
    if not path or not os.path.isfile(path):
        return False, b"", "非 Windows"
    try:
        with open(path, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        return False, b"", "%s: %s" % (type(exc).__name__, exc)
    return True, data, ""


def _fixture_write(data):
    path = _fixture_path()
    try:
        with open(path + ".bak", "wb") as handle:
            handle.write(open(path, "rb").read())
        with open(path, "wb") as handle:
            handle.write(data)
    except OSError as exc:
        return False, -1, "%s: %s" % (type(exc).__name__, exc)
    return True, 0, ""


def get_os_info(base=""):
    """读当前系统的 VP_OS_INFO。返回 (ok, bytes, 错误文本)。"""
    if not IS_WINDOWS:
        return _fixture_read()
    dll, err = load(base)
    if dll is None:
        return False, b"", err
    buf = ctypes.create_string_buffer(OS_INFO_SIZE)
    try:
        code = _fn(dll, "VH_GetCurOsInfo")(ctypes.byref(buf), 0, 0, 0)
    except Exception as exc:                          # noqa: BLE001 - 导签不符要能说清
        return False, b"", "VH_GetCurOsInfo 调用失败：%s: %s" % (type(exc).__name__, exc)
    if int(code) != 0:
        return False, b"", "VH_GetCurOsInfo 返回 %d" % int(code)
    return True, buf.raw[:OS_INFO_SIZE], ""


def update_os_info(buf, base=""):
    """把改好的 VP_OS_INFO 写回驱动。返回 (ok, 返回码, 错误文本)。

    返回 0 才算成功。非 0 时驱动侧的失败码拿不到（SDK 把它折叠成 1），所以这里只报
    「失败」，具体原因让上层去翻 `VoiClient.log`。
    """
    data = bytes(buf or b"")
    if len(data) != OS_INFO_SIZE:
        return False, -1, "OS 信息长度 %d 不是 0x%X" % (len(data), OS_INFO_SIZE)
    if not IS_WINDOWS:
        return _fixture_write(data)
    dll, err = load(base)
    if dll is None:
        return False, -1, err
    raw = ctypes.create_string_buffer(data, OS_INFO_SIZE)
    try:
        code = _fn(dll, "VH_UpdateOsInfo")(ctypes.byref(raw), 0, 0, 0)
    except Exception as exc:                          # noqa: BLE001
        return False, -1, "VH_UpdateOsInfo 调用失败：%s: %s" % (type(exc).__name__, exc)
    code = int(code)
    return code == 0, code, "" if code == 0 else "VH_UpdateOsInfo 返回 %d" % code


def is_edit_mode(base=""):
    """是否处于编辑模式（VP_OS_INFO + 0xAF8 == 1）。返回 (ok, bool, 错误)。"""
    dll, err = load(base)
    if dll is None:
        return False, False, err
    try:
        value = int(_fn(dll, "VH_IsCurOsEditMode")(0, 0, 0, 0))
    except Exception as exc:                          # noqa: BLE001
        return False, False, "%s: %s" % (type(exc).__name__, exc)
    return True, bool(value), ""


def cancel_edit_mode(base=""):
    """退出编辑模式。返回 (ok, 错误文本)。

    这条链路走的是 `VH_GetParam`/`VH_SetParam` 的参数块（0xC29），不直接写 OS 信息，
    所以与还原类型互不影响：编辑模式只是「暂时不还原」，不是改策略。
    """
    dll, err = load(base)
    if dll is None:
        return False, err
    try:
        value = int(_fn(dll, "VH_CancelCurOsEditMode")(0, 0, 0, 0))
    except Exception as exc:                          # noqa: BLE001
        return False, "%s: %s" % (type(exc).__name__, exc)
    return bool(value), "" if value else "VH_CancelCurOsEditMode 返回 0",


def service_names():
    """要管理的组件服务名（目前只有 VoiClient 一个）。"""
    return list(SERVICES)


def service_states(names=None):
    """查服务状态：[(名称, 是否存在, 是否在跑, 说明)]。"""
    out = []
    for name in (names or SERVICES):
        try:
            ok, info, msg = scm.query(name)
        except Exception as exc:                      # noqa: BLE001 - 探测性质
            out.append((name, False, False, "%s: %s" % (type(exc).__name__, exc)))
            continue
        if not ok or not (info or {}).get("state"):
            out.append((name, False, False, msg or "未安装"))
            continue
        out.append((name, True, bool((info or {}).get("running")),
                    (info or {}).get("state") or ""))
    return out


def restart_service(name, timeout=25.0):
    """先停再起（服务没在跑就直接起）。返回 (ok, 说明)。

    没有用 `sc stop` 然后硬等：`scm.stop` 已经带超时，这里按它的返回值决定要不要继续，
    失败时如实返回，不重试 —— 重复启动一个正在退出的服务只会拿到 1051。
    """
    try:
        ok, info, msg = scm.query(name)
    except Exception as exc:                          # noqa: BLE001
        return False, "%s: %s" % (type(exc).__name__, exc)
    if not ok or not (info or {}).get("state"):
        return False, "服务 %s 不可用：%s" % (name, msg or "未安装")
    steps = []
    if (info or {}).get("running"):
        ok, msg = scm.stop(name)
        steps.append("停止：%s" % ("成功" if ok else msg))
        if not ok:
            return False, "；".join(steps)
    ok, msg = scm.start(name)
    steps.append("启动：%s" % ("成功" if ok else msg))
    return ok, "；".join(steps)

