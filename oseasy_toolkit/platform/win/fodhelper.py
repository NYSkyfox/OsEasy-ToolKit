# -*- coding: utf-8 -*-
"""通过 FodHelper 自动把当前工具从普通权限提升到管理员（Windows 专用）。

原理：fodhelper.exe 是自动提升（auto-elevate）的系统程序，会按当前用户的
HKCU\\Software\\Classes\\ms-settings\\Shell\\Open\\command 启动 ms-settings 协议命令。
临时把该键指向本工具的提权回收进程并写 DelegateExecute=""，启动 fodhelper.exe，
它就会以管理员令牌执行目标命令。

清理必须可靠：否则 ms-settings: 链接会继续走 HKCU 的残留命令，设置应用打不开。
本模块在提权进程入口（--fodhelper-finish）与父进程 finally 各恢复一次注册表：
删除本次新增的键/值，或还原原本存在的值。
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import tempfile
import time
import uuid

FODHELPER_FLAG = "--fodhelper-finish"
SKIP_PROMPT_ENV = "OSEASY_FODHELPER_NO_PROMPT"
MS_SETTINGS_KEY = r"Software\Classes\ms-settings"
COMMAND_KEY = r"Software\Classes\ms-settings\Shell\Open\command"
KEY_CHAIN = (
    MS_SETTINGS_KEY,
    MS_SETTINGS_KEY + r"\Shell",
    MS_SETTINGS_KEY + r"\Shell\Open",
    COMMAND_KEY,
)
VALUE_DEFAULT = ""
VALUE_DELEGATE = "DelegateExecute"
REG_SZ = 1


class WindowsRegistry(object):
    """winreg 的薄封装；测试可注入同接口的假对象。"""

    def _winreg(self):
        import winreg
        return winreg

    def key_exists(self, path):
        w = self._winreg()
        try:
            key = w.OpenKey(w.HKEY_CURRENT_USER, path, 0, w.KEY_READ)
        except OSError:
            return False
        w.CloseKey(key)
        return True

    def get_value(self, path, name):
        w = self._winreg()
        try:
            key = w.OpenKey(w.HKEY_CURRENT_USER, path, 0, w.KEY_READ)
        except OSError:
            return None
        try:
            data, typ = w.QueryValueEx(key, name)
            return data, typ
        except OSError:
            return None
        finally:
            w.CloseKey(key)

    def set_value(self, path, name, data, typ):
        w = self._winreg()
        key = w.CreateKeyEx(w.HKEY_CURRENT_USER, path, 0, w.KEY_WRITE)
        try:
            w.SetValueEx(key, name, 0, typ, data)
        finally:
            w.CloseKey(key)

    def delete_value(self, path, name):
        w = self._winreg()
        try:
            key = w.OpenKey(w.HKEY_CURRENT_USER, path, 0, w.KEY_SET_VALUE)
        except OSError:
            return
        try:
            w.DeleteValue(key, name)
        except OSError:
            pass
        finally:
            w.CloseKey(key)

    def delete_key(self, path):
        w = self._winreg()
        try:
            w.DeleteKey(w.HKEY_CURRENT_USER, path)
            return True
        except OSError:
            return False


def _encode_value(value):
    if value is None:
        return None
    data, typ = value
    if isinstance(data, bytes):
        data = {"__b64__": base64.b64encode(data).decode("ascii")}
    return {"type": typ, "data": data}


def _decode_value(obj):
    data = obj["data"]
    if isinstance(data, dict) and "__b64__" in data:
        data = base64.b64decode(data["__b64__"])
    return data, obj["type"]


def snapshot(reg=None):
    """记录将被覆盖的注册表值，以及这些键此前是否存在。"""
    reg = reg or WindowsRegistry()
    existed = {path: bool(reg.key_exists(path)) for path in KEY_CHAIN}
    return {
        "existed": existed,
        "default": _encode_value(reg.get_value(COMMAND_KEY, VALUE_DEFAULT)),
        "delegate": _encode_value(reg.get_value(COMMAND_KEY, VALUE_DELEGATE)),
    }


def write_hijack(command, reg=None):
    """写入 FodHelper 会读取的 command 键；command 是完整命令行。"""
    reg = reg or WindowsRegistry()
    reg.set_value(COMMAND_KEY, VALUE_DEFAULT, command, REG_SZ)
    reg.set_value(COMMAND_KEY, VALUE_DELEGATE, "", REG_SZ)


def restore(snap, reg=None):
    """恢复 snapshot() 记录的原状；可重复调用。返回是否清理成功。"""
    reg = reg or WindowsRegistry()
    ok = True
    existed = snap.get("existed") or {}
    if existed.get(COMMAND_KEY):
        for name, slot in ((VALUE_DEFAULT, "default"), (VALUE_DELEGATE, "delegate")):
            old = snap.get(slot)
            try:
                if old is None:
                    reg.delete_value(COMMAND_KEY, name)
                else:
                    data, typ = _decode_value(old)
                    reg.set_value(COMMAND_KEY, name, data, typ)
            except Exception:
                ok = False
        return ok
    for name in (VALUE_DEFAULT, VALUE_DELEGATE):
        try:
            reg.delete_value(COMMAND_KEY, name)
        except Exception:
            ok = False
    for path in reversed(KEY_CHAIN):
        if existed.get(path):
            continue
        try:
            if reg.key_exists(path) and not reg.delete_key(path):
                ok = False
                break
        except Exception:
            ok = False
            break
    return ok


def encode_payload(snap, marker):
    raw = json.dumps({"snapshot": snap, "marker": marker},
                     ensure_ascii=True, separators=(",", ":")).encode("ascii")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_payload(text):
    raw = base64.urlsafe_b64decode(text.encode("ascii"))
    return json.loads(raw.decode("ascii"))


def build_command(python, script, payload):
    """FodHelper 将执行的完整命令行。"""
    return subprocess.list2cmdline([python, script, FODHELPER_FLAG, payload])


def fodhelper_path():
    root = os.environ.get("SystemRoot") or os.environ.get("WINDIR") or r"C:\Windows"
    return os.path.join(root, "System32", "fodhelper.exe")


def finish(payload, reg=None):
    """提权进程入口：先恢复注册表，再写 marker 告诉父进程已启动。"""
    data = decode_payload(payload)
    ok = True
    err = ""
    try:
        ok = restore(data.get("snapshot") or {}, reg or WindowsRegistry())
    except Exception as exc:
        ok = False
        err = str(exc)
    marker = data.get("marker") or ""
    if marker:
        try:
            with open(marker, "w", encoding="ascii") as fh:
                fh.write("ok" if ok else ("err:" + err[:300]))
        except OSError:
            pass
    return ok, err


def elevate_current(python=None, script=None, reg=None, exe=None, launcher=None,
                    timeout=10.0, windows=None, admin_check=None):
    """提权并等待子进程启动；无论成败都会恢复注册表。返回 (ok, 说明)。"""
    win = (os.name == "nt") if windows is None else bool(windows)
    if not win:
        return False, "仅 Windows 支持"
    from oseasy_toolkit.platform.win import elevate
    admin = elevate.is_admin if admin_check is None else admin_check
    if admin():
        return False, "当前已经是管理员身份，无需提权"
    exe = exe or fodhelper_path()
    if launcher is None and not os.path.isfile(exe):
        return False, "找不到 FodHelper：%s" % exe
    reg = reg or WindowsRegistry()
    marker = os.path.join(
        tempfile.gettempdir(),
        "oe_fodhelper_%d_%s.done" % (os.getpid(), uuid.uuid4().hex[:10]))
    try:
        os.remove(marker)
    except OSError:
        pass
    snap = None
    success = False
    message = ""
    try:
        snap = snapshot(reg)
        payload = encode_payload(snap, marker)
        command = build_command(python or elevate.pythonw(),
                                script or elevate._script_path(), payload)
        write_hijack(command, reg)
        if launcher is not None:
            launcher(exe, payload)
        else:
            subprocess.Popen([exe], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, close_fds=True)
        deadline = time.monotonic() + float(timeout)
        while time.monotonic() < deadline:
            if os.path.exists(marker):
                break
            time.sleep(0.1)
        if os.path.exists(marker):
            success = True
            message = "已以管理员身份启动新窗口"
        else:
            message = "未检测到提权进程启动（可能被策略拦截或 FodHelper 不可用）"
    except Exception as exc:
        success = False
        message = "提权失败：%s" % exc
    cleanup_ok = True
    if snap is not None:
        try:
            cleanup_ok = restore(snap, reg)
        except Exception:
            cleanup_ok = False
    try:
        if os.path.exists(marker):
            os.remove(marker)
    except OSError:
        pass
    if not cleanup_ok:
        return False, (message + "；临时注册表清理失败，请检查 "
                               "HKCU\\Software\\Classes\\ms-settings")
    return success, message


__all__ = ["FODHELPER_FLAG", "SKIP_PROMPT_ENV", "MS_SETTINGS_KEY",
           "COMMAND_KEY", "WindowsRegistry", "snapshot", "write_hijack",
           "restore", "encode_payload", "decode_payload", "build_command",
           "fodhelper_path", "finish", "elevate_current"]
