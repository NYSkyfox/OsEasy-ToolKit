#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MMPC UDP 9030 全命令回归：19 条命令逐条发送并记录可观测副作用。

对一台装有 Os-Easy 的 Windows 机器上运行的 MMPC.exe（SYSTEM 服务）逐条发送
19 条已知报文，并记录可观测副作用，用于交叉验证静态逆向结论。

安全顺序：先只读/信息类 -> 再拉起类 -> 再杀进程类 -> 再配置/持久化类 ->
最后 quit（会让 9030 停摆）。set-time 会记录并**恢复**原时间。

用法：python mmpc_regress.py <outdir>
"""

import ctypes
import json
import os
import re
import socket
import subprocess
import sys
import time

from ctypes import wintypes

PORT = 9030
MAX_PAYLOAD = 1023

# 各阶段等待时间（秒）：集中命名，避免散落的魔法数字
SEND_TIMEOUT = 2.0             # 单个 UDP 包的发送/回包超时下限
DEFAULT_WAIT = 1.8             # 无回包步骤的默认观测窗口（等系统反应）
POLL_INTERVAL = 0.2            # wait_until 的轮询间隔
NPD_WATCH_SECONDS = 3.0        # 等 DeviceControl 被拉起
PROC_WATCH_SECONDS = 3.0       # 杀进程后等它消失 / 出现
MULTICLIENT_WATCH_SECONDS = 2.0
NOTEPAD_WATCH_SECONDS = 3.0
LISS_WATCH_SECONDS = 8.0       # 高频轮询捕获短命进程的时长
STUDENT_PERSIST_SECONDS = 8.0  # kill-student 后复查保持性的等待
DAEMON_WAIT = 10.0             # 看门狗 3s + Sleep(5s) 后重新拉起
UNINSTALL_WAIT = 3.0           # 删规则后等防火墙状态落定
FIREWALL_TIMEOUT = 120         # netsh 全量规则枚举可能很慢
TIME_TRIAL_WAIT = 1.2          # set-time 试点后等系统时间变化
TIME_APPLY_PAUSE = 0.4         # 试点内恢复时间后的稳定间隔
RESTORE_RETRIES = 3            # 兜底恢复时间的重试次数
RESTORE_RETRY_PAUSE = 0.5      # 兜底恢复的重试间隔
QUIT_SETTLE = 1.0              # quit 之后等待 io_context 停摆


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
_LOG_SINK = None      # run_regress(on_log=...) 注册的实时回调（GUI/CLI 用）


def log(msg):
    """打印一条带时间戳的日志；注册了 on_log 时同步回调出去。"""
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(line)
    sys.stdout.flush()
    sink = _LOG_SINK
    if sink is not None:
        try:
            sink(line)
        except Exception:                                  # noqa: BLE001
            pass                       # 回调（GUI/CLI）出错不能打断回归流程


def _set_log_sink(sink):
    global _LOG_SINK
    _LOG_SINK = sink


def write(outdir, name, data):
    path = os.path.join(outdir, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(data)
    return path


def payload(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def wait_until(pred, timeout, interval=POLL_INTERVAL):
    """轮询 pred() 直到为真或超时；返回最后一次判定结果（超时为 False）。

    需要等系统反应的步骤用它替代固定 sleep：反应快就立刻继续，反应慢也有上限。
    """
    deadline = time.time() + timeout
    while True:
        if pred():
            return True
        if time.time() >= deadline:
            return False
        time.sleep(interval)


# --------------------------------------------------------------------------- #
# 进程 / 文件 / 注册表 / 时间 观察器
# --------------------------------------------------------------------------- #
class _PE32(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", ctypes.c_long),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", ctypes.c_wchar * 260),
    ]


_WIN32 = {}           # Win32 DLL 与 argtypes 只初始化一次（watch_proc 8 秒要调 40 次）


def _kernel32():
    k32 = _WIN32.get("kernel32")
    if k32 is not None:
        return k32
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.restype = wintypes.BOOL
    k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32)]
    k32.Process32NextW.restype = wintypes.BOOL
    k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD)]
    _WIN32["kernel32"] = k32
    return k32


def _psapi():
    psapi = _WIN32.get("psapi")
    if psapi is not None:
        return psapi
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    psapi.EnumProcesses.restype = wintypes.BOOL
    psapi.EnumProcesses.argtypes = [
        ctypes.POINTER(wintypes.DWORD), wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD)]
    _WIN32["psapi"] = psapi
    return psapi


def procs():
    """name(lower) -> [pid, ...]"""
    k32 = _kernel32()
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    out = {}
    if not snap or snap == wintypes.HANDLE(-1).value:
        return out
    try:
        e = _PE32()
        e.dwSize = ctypes.sizeof(_PE32)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            name = (e.szExeFile or "").lower()
            if name:
                out.setdefault(name, []).append(int(e.th32ProcessID))
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def diff_procs(before, after):
    added = {}
    for name, pids in after.items():
        old = set(before.get(name, []))
        new = [p for p in pids if p not in old]
        if new:
            added[name] = new
    return added


def _proc_names(pred):
    return [name for name in procs() if pred(name)]


def devicecontrol_alive():
    """DeviceControl_x64/x86.exe 是否在跑。"""
    return bool(_proc_names(lambda name: name.startswith("devicecontrol")))


def student_alive():
    return bool(_proc_names(lambda name: name == "student.exe"))


def multiclient_alive():
    return bool(_proc_names(lambda name: name == "multiclient.exe"))


def notepad_alive():
    return bool(_proc_names(lambda name: name == "notepad.exe"))


def image_paths():
    k32 = _kernel32()
    psapi = _psapi()
    buf = (wintypes.DWORD * 4096)()
    need = wintypes.DWORD(0)
    if not psapi.EnumProcesses(buf, ctypes.sizeof(buf), ctypes.byref(need)):
        return {}
    out = {}
    for i in range(need.value // ctypes.sizeof(wintypes.DWORD)):
        pid = int(buf[i])
        if not pid:
            continue
        h = k32.OpenProcess(0x1000, False, pid)
        if not h:
            continue
        try:
            b = ctypes.create_unicode_buffer(1024)
            n = wintypes.DWORD(1024)
            if k32.QueryFullProcessImageNameW(h, 0, b, ctypes.byref(n)):
                out[pid] = b.value
        finally:
            k32.CloseHandle(h)
    return out


_INSTALL_DIR = ""     # MMPC 安装目录（run_regress 探测成功后设置）


def _set_install_dir(path):
    global _INSTALL_DIR
    _INSTALL_DIR = path or ""


def _in_install(name, install_dir=None):
    """把文件名拼到 MMPC 安装目录；目录未知时返回 None。

    安装目录为空时绝不能退化成相对路径——那会去读当前工作目录里的同名
    文件，观察结果看着正常，其实与被测服务毫无关系。
    """
    base = _INSTALL_DIR if install_dir is None else install_dir
    if not base:
        return None
    return os.path.join(base, name)


def install_file_info(name):
    """安装目录内某个文件的信息；install_dir 未知时按跳过处理。"""
    path = _in_install(name)
    if path is None:
        return {"skipped": True}
    return file_info(path)


def mmpc_dir():
    for pid, path in image_paths().items():
        if os.path.basename(path).lower() == "mmpc.exe":
            return os.path.dirname(path), path
    return "", ""


def read_tea_flag(install_dir=None):
    ini = _in_install("TeaSide.ini", install_dir)
    if ini is None:
        return {"skipped": True}
    if not os.path.isfile(ini):
        return {"path": ini, "exists": False, "flag": None, "raw": ""}
    try:
        with open(ini, "r", encoding="utf-8", errors="replace") as fh:
            raw = fh.read(4000)
    except OSError as exc:
        return {"path": ini, "exists": True, "error": str(exc), "flag": None}
    flag = None
    section = ""
    for line in raw.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]"):
            section = s[1:-1].strip().lower()
        elif "=" in s and section == "teaside":
            k, _, v = s.partition("=")
            if k.strip().lower() == "flag":
                flag = v.strip()
    return {"path": ini, "exists": True, "flag": flag, "raw": raw[:600]}


def reg_broadcast():
    try:
        import winreg
    except ImportError:
        return {"error": "winreg unavailable"}
    try:
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\OCloud")
    except OSError as exc:
        return {"exists": False, "error": str(exc)}
    try:
        val, typ = winreg.QueryValueEx(key, "Broadcasting")
        return {"exists": True, "value": val, "type": typ}
    except OSError as exc:
        return {"exists": True, "error": str(exc)}
    finally:
        winreg.CloseKey(key)


# netsh 英文输出 "Rule Name:"，中文 Windows 输出 "规则名称:"（冒号可能是全角）
_FW_RULE_HEAD = re.compile(r"^(?:rule name|规则名称)\s*[:：]", re.I | re.M)


def observe_reg_broadcast(timeout=PROC_WATCH_SECONDS):
    """等注册表 Broadcasting 落成 1（MMPC 写值有延迟），再读一次存档。"""
    wait_until(lambda: reg_broadcast().get("value") == 1, timeout)
    return reg_broadcast()


def firewall_rule_count():
    """统计当前防火墙规则数（中英文输出都认）。

    以前只匹配英文 "rule name:"，中文系统上恒为 0，规则数验证静默失效；
    现在解析不到规则但输出非空时写 error，避免 0 被误读成“规则真的没了”。
    """
    try:
        res = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", "name=all"],
            capture_output=True, text=True, errors="replace",
            timeout=FIREWALL_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"error": str(exc)}
    text = res.stdout or ""
    count = 0
    mmc = 0
    for line in text.splitlines():
        s = line.strip()
        if _FW_RULE_HEAD.match(s):
            count += 1
            if "mmc_" in s.lower():
                mmc += 1
    out = {"rules": count, "mmc_rules": mmc, "rc": res.returncode}
    if not count and text.strip():
        out["error"] = "localized output not recognized"
    return out


def local_time_tuple():
    return time.localtime()


def set_local_time(t):
    """t = struct_time；用 SetLocalTime 回写。"""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)

    class SYSTEMTIME(ctypes.Structure):
        _fields_ = [("wYear", wintypes.WORD), ("wMonth", wintypes.WORD),
                    ("wDayOfWeek", wintypes.WORD), ("wDay", wintypes.WORD),
                    ("wHour", wintypes.WORD), ("wMinute", wintypes.WORD),
                    ("wSecond", wintypes.WORD), ("wMilliseconds", wintypes.WORD)]

    st = SYSTEMTIME()
    st.wYear, st.wMonth, st.wDay = t.tm_year, t.tm_mon, t.tm_mday
    st.wHour, st.wMinute, st.wSecond = t.tm_hour, t.tm_min, t.tm_sec
    st.wDayOfWeek, st.wMilliseconds = t.tm_wday, 0
    k32.SetLocalTime.argtypes = [ctypes.POINTER(SYSTEMTIME)]
    k32.SetLocalTime.restype = wintypes.BOOL
    ok = bool(k32.SetLocalTime(ctypes.byref(st)))
    return ok, ctypes.get_last_error()


def restore_local_time(before, attempts=RESTORE_RETRIES,
                      pause=RESTORE_RETRY_PAUSE):
    """把本机时间拨回 before；最多重试 attempts 次，返回 (ok, errno)。

    改系统时间是回归里唯一会留下持久副作用的步骤，恢复失败必须留明显日志，
    并让最终退出码反映出来（目标机不能停在错误时钟上）。
    """
    ok, err = False, 0
    for i in range(max(1, int(attempts))):
        ok, err = set_local_time(before)
        if ok:
            return True, 0
        if i + 1 < attempts:
            time.sleep(pause)
    return ok, err


def watch_proc(substr, seconds=8.0, interval=0.2):
    """高频轮询进程名（捕获短命进程）。"""
    seen = set()
    t0 = time.time()
    while time.time() - t0 < seconds:
        for name in procs():
            if substr in name:
                seen.add(name)
        time.sleep(interval)
    return sorted(seen)


def dir_listing(path):
    out = {}
    if not path or not os.path.isdir(path):
        return out
    try:
        names = os.listdir(path)
    except OSError as exc:
        return {"error": str(exc)}
    for name in names:
        try:
            st = os.stat(os.path.join(path, name))
        except OSError:
            continue
        out[name] = [st.st_size, int(st.st_mtime)]
    return out


def diff_listing(before, after):
    added, changed = {}, {}
    for name, meta in after.items():
        if name not in before:
            added[name] = meta
        elif before[name] != meta:
            changed[name] = meta
    return {"added": added, "changed": changed}


def observe_marker(path, timeout=PROC_WATCH_SECONDS):
    """等 marker 文件出现（SYSTEM 执行命令有秒级延迟），再读一次内容。"""
    wait_until(lambda: file_info(path).get("exists"), timeout)
    return file_info(path)


def observe_marker_growth(path, size_before, timeout=PROC_WATCH_SECONDS):
    """等 marker 相对 size_before 变大（LAN 路径会追加 LAN_OK），再读内容。"""
    wait_until(lambda: (file_info(path).get("size") or 0) > size_before, timeout)
    return file_info(path)


def file_info(path):
    try:
        st = os.stat(path)
    except OSError:
        return {"exists": False}
    head = ""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            head = fh.read(400)
    except OSError as exc:
        head = "<read error: %s>" % exc
    return {"exists": True, "size": st.st_size,
            "mtime": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(st.st_mtime)),
            "head": head}


# --------------------------------------------------------------------------- #
# 发送
# --------------------------------------------------------------------------- #
def send(host, obj, timeout=2.0, want_reply=False):
    data = payload(obj).encode("utf-8")
    res = {"payload": payload(obj), "bytes": len(data), "sent": False,
           "error": "", "replies": []}
    if len(data) > MAX_PAYLOAD:
        res["error"] = "payload too large (%d > %d)" % (len(data), MAX_PAYLOAD)
        return res
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.settimeout(timeout)
        s.sendto(data, (host, PORT))
        res["sent"] = True
        if want_reply:
            deadline = time.time() + timeout
            while time.time() < deadline:
                try:
                    blob, src = s.recvfrom(4096)
                except socket.timeout:
                    break
                except OSError as exc:
                    res["error"] = "recv: %s" % exc
                    break
                res["replies"].append({
                    "from": "%s:%d" % (src[0], src[1]),
                    "text": blob.decode("utf-8", "replace")[:400],
                    "hex": blob[:64].hex(),
                })
                if len(res["replies"]) >= 6:
                    break
    except OSError as exc:
        res["error"] = "send: %s" % exc
    finally:
        try:
            s.close()
        except OSError:
            pass
    return res


# --------------------------------------------------------------------------- #
# 可判定期望：note 里能可靠判定的期望，落成可执行的判定
# --------------------------------------------------------------------------- #
def judge_expect(expect, rec):
    """执行判定：True/False；判定不了（依赖缺失、回调异常）返回 None。"""
    try:
        verdict = expect(rec)
    except Exception as exc:                                # noqa: BLE001
        log("    expect raised: %s" % exc)
        return None
    if verdict is None:
        return None                                        # 判定不了：仅记录
    return bool(verdict)


def expect_reply(rec):
    """只读命令：期望收到回包。"""
    return bool(rec.get("replies"))


def expect_tea_flag(rec):
    """start-teacher：期望 TeaSide.ini 里 [TeaSide] Flag=1；读不到时判定不了。"""
    obs = rec.get("observed") or {}
    if obs.get("skipped") or obs.get("error"):
        return None
    return str(obs.get("flag")).strip() == "1"


def expect_marker(rec):
    """killallproc：期望 marker 生成，且 whoami 显示是 SYSTEM。"""
    marker = (rec.get("observed") or {}).get("marker") or {}
    if not marker.get("exists"):
        return False
    return "nt authority\\system" in (marker.get("head") or "").lower()


def expect_firewall_dropped(rec):
    """uninstall：期望防火墙规则数下降；两边都没解析出来时判定不了。"""
    obs = rec.get("observed") or {}
    before = obs.get("before") or {}
    after = obs.get("after") or {}
    if before.get("error") or after.get("error"):
        return None
    old, new = before.get("rules"), after.get("rules")
    if old is None or new is None or old <= 0:
        return None
    return new < old


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def run_regress(outdir=".", on_log=None):
    """跑完整回归，返回退出码：0 = 全部通过，2 = 有判定为 False 的项。

    on_log: 可选回调，收到每条日志文本（CLI/GUI 可实时显示进度）。
    """
    _set_log_sink(on_log)
    outdir = outdir or "."
    os.makedirs(outdir, exist_ok=True)

    lan = ""
    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 53))
        lan = probe.getsockname()[0]
        probe.close()
    except OSError:
        lan = "127.0.0.1"

    install_dir, mmpc_image = mmpc_dir()
    _set_install_dir(install_dir)
    if not install_dir:
        # 找不到安装目录时，所有依赖它的观察都会退化成读当前目录下的同名文件
        log("WARN: 未找到 MMPC.exe 安装目录，依赖 install_dir 的观测一律按跳过处理")
    log("install_dir=%r  mmpc_image=%r" % (install_dir, mmpc_image))
    log("lan=%s  port=%d" % (lan, PORT))

    results = []
    ctx = {"install_dir": install_dir, "mmpc_image": mmpc_image,
           "lan": lan, "port": PORT,
           "install_dir_missing": not install_dir}

    def run(label, obj, host, want_reply=False, wait=DEFAULT_WAIT,
            observe=None, expect=None, note=""):
        """发一条报文并记录副作用。

        want_reply=True 的步骤不再额外固定 sleep（回包等待本身就是观测窗口）；
        expect 是可判定项，判定结果写 rec["pass"]（判不了则为 None）。
        """
        before = procs()
        t0 = time.time()
        res = send(host, obj, timeout=max(SEND_TIMEOUT, wait), want_reply=want_reply)
        if not want_reply:
            time.sleep(wait)
        after = procs()
        rec = {
            "label": label, "host": host, "payload": res["payload"],
            "bytes": res["bytes"], "sent": res["sent"], "error": res["error"],
            "replies": res["replies"], "want_reply": want_reply,
            "new_procs": diff_procs(before, after),
            "elapsed": round(time.time() - t0, 2),
            "note": note, "pass": None,
        }
        if observe is not None:
            try:
                rec["observed"] = observe()
            except Exception as exc:                       # noqa: BLE001
                rec["observed"] = {"error": str(exc)}
        if expect is not None:
            rec["pass"] = judge_expect(expect, rec)
        if rec["pass"] is None:
            rec["note"] = (note + "（仅记录）").strip() if note else "仅记录"
        results.append(rec)
        log("%-22s sent=%s replies=%d new_procs=%s pass=%s"
            % (label, rec["sent"], len(rec["replies"]), rec["new_procs"],
               rec["pass"]))
        if rec["replies"]:
            for r in rec["replies"]:
                log("    reply from %s: %r" % (r["from"], r["text"]))
        if rec.get("observed") is not None:
            log("    observed: %s" % json.dumps(rec["observed"], ensure_ascii=False)[:300])
        return rec

    # ---------------- 阶段 A：只读 / 信息类（应回包） ----------------
    run("desktop-type", {"type": "desktop-type"}, "127.0.0.1", want_reply=True,
        expect=expect_reply, note="只读命令应回包")
    run("terminal-mac", {"type": "terminal-mac"}, "127.0.0.1", want_reply=True,
        expect=expect_reply, note="只读命令应回包")
    run("idv-terminal-mac", {"type": "idv-terminal-mac"}, "127.0.0.1",
        want_reply=True, expect=expect_reply, note="只读命令应回包")

    # ---------------- 阶段 B：无副作用写内存 ----------------
    run("set-teaAndStu-ip",
        {"type": "set-teaAndStu-ip", "teaIp": lan, "stuIp": lan}, "127.0.0.1")

    # ---------------- 阶段 C：拉起类（可观测新进程） ----------------
    run("npd-auto", {"type": "npd-auto"}, "127.0.0.1", wait=0,
        observe=lambda: {"devicecontrol_alive":
                         wait_until(devicecontrol_alive, NPD_WATCH_SECONDS)},
        note="期望出现 DeviceControl_x64/x86.exe（节点类型相关，仅记录）")

    dir_before = dir_listing(install_dir) if install_dir else None
    liss_rec = run(
        "start-lissNet",
        {"type": "start-lissNet", "ip": lan, "mac": "AA-BB-CC-DD-EE-FF",
         "filepath": "C:\\oe_lissnet_probe.txt"}, "127.0.0.1", wait=0,
        observe=lambda: {
            "liss_proc_seen": watch_proc("lissnetinfo",
                                         seconds=LISS_WATCH_SECONDS),
            "liss_output": file_info("C:\\oe_lissnet_probe.txt"),
        },
        note="高频轮询 8s 捕获短命进程；并检查 filepath 输出文件")
    if dir_before is None:
        liss_rec["install_dir_diff"] = {"skipped": True}
    else:
        liss_rec["install_dir_diff"] = diff_listing(dir_before,
                                                    dir_listing(install_dir))
    log("    install_dir_diff: %s"
        % json.dumps(liss_rec["install_dir_diff"], ensure_ascii=False)[:400])

    run("start-multiclient", {"type": "start-multiclient"}, "127.0.0.1", wait=0,
        observe=lambda: {"multiclient":
                         wait_until(multiclient_alive, MULTICLIENT_WATCH_SECONDS)},
        note="仅 ctx+0x55!=0 时才会拉起；普通机器应无变化")

    run("multi-config",
        {"type": "multi-config", "exePath": "C:\\Windows\\System32\\notepad.exe"},
        "127.0.0.1", wait=0,
        observe=lambda: {"notepad":
                         wait_until(notepad_alive, NOTEPAD_WATCH_SECONDS)},
        note="期望以登录用户身份出现 notepad.exe（需交互会话，仅记录）")

    # ---------------- 阶段 D：杀进程类 ----------------
    run("kill-deviceControl", {"type": "kill-deviceControl"}, "127.0.0.1", wait=0,
        observe=lambda: {"devicecontrol_alive":
                         not wait_until(devicecontrol_alive, PROC_WATCH_SECONDS)},
        expect=lambda rec: rec["observed"].get("devicecontrol_alive") is True,
        note="期望 DeviceControl 消失")

    run("quit-daemon", {"type": "quit-daemon"}, "127.0.0.1", wait=QUIT_SETTLE)
    run("kill-student", {"type": "kill-student"}, "127.0.0.1", wait=0,
        observe=lambda: {"student_alive":
                         not wait_until(student_alive, PROC_WATCH_SECONDS)},
        expect=lambda rec: rec["observed"].get("student_alive") is True,
        note="期望 Student.exe 消失")
    time.sleep(STUDENT_PERSIST_SECONDS)
    rec_stay = {
        "label": "kill-student 保持性（%ds 后复查）" % STUDENT_PERSIST_SECONDS,
        "host": "127.0.0.1", "payload": "", "sent": True, "error": "",
        "replies": [], "new_procs": {}, "elapsed": 0,
        "note": "期望等待期内 Student.exe 没有被拉起",
        "pass": not student_alive(),
        "observed": {"student_alive": student_alive()},
    }
    results.append(rec_stay)
    log("8s after kill-student: student_alive=%s"
        % rec_stay["observed"]["student_alive"])

    # ---------------- 阶段 E：恢复（守护会重新拉起 Student.exe） ----------------
    run("daemon", {"type": "daemon"}, "127.0.0.1", wait=0,
        observe=lambda: {"student_alive": wait_until(student_alive, DAEMON_WAIT)},
        expect=lambda rec: rec["observed"].get("student_alive") is True,
        note="期望看门狗 3s + Sleep(5s) 后重新拉起 Student.exe")

    # ---------------- 阶段 F：配置 / 持久化 ----------------
    run("start-teacher", {"type": "start-teacher"}, "127.0.0.1", wait=0,
        observe=lambda: read_tea_flag(
            install_dir) if install_dir else {"skipped": True},
        expect=expect_tea_flag,
        note="期望 Teacher.exe 出现且 TeaSide.ini Flag=1")

    run("regedit-broadcast", {"type": "regedit-broadcast", "broadcast": 1},
        "127.0.0.1", wait=0, observe=observe_reg_broadcast,
        expect=lambda rec: (rec["observed"] or {}).get("value") == 1,
        note="期望 HKLM\\SOFTWARE\\OCloud\\Broadcasting = 1")

    # ---------------- 阶段 G：改时间（多格式候选 + 记录并恢复） ----------------
    # 静态：FUN_0043ba00 用分隔符 "/" 把 time 切成 8 段数字
    #       （年/月/日/星期/时/分/秒/毫秒），其它格式会静默失败。
    t_before = local_time_tuple()
    epoch_before = time.mktime(t_before)
    target = time.localtime(epoch_before + 600)
    tgt_str = time.strftime("%Y-%m-%d %H:%M:%S", target)
    candidates = [
        ("slash8-dow0",
         time.strftime("%Y/%m/%d", target) + "/0/" +
         time.strftime("%H/%M/%S", target) + "/0"),
        ("slash8-dow1",
         time.strftime("%Y/%m/%d", target) + "/1/" +
         time.strftime("%H/%M/%S", target) + "/0"),
        ("slash7",
         time.strftime("%Y/%m/%d", target) + "/" +
         time.strftime("%H/%M/%S", target) + "/0"),
        ("slash6",
         time.strftime("%Y/%m/%d/%H/%M/%S", target)),
        ("dash",
         time.strftime("%Y-%m-%d %H:%M:%S", target)),
        ("compact",
         time.strftime("%Y%m%d%H%M%S", target)),
    ]
    time_trials = []
    winner = None
    restore_ok, restore_err = False, 0
    try:
        for name, val in candidates:
            before_s = time.strftime("%Y-%m-%d %H:%M:%S", local_time_tuple())
            rec = send("127.0.0.1", {"type": "set-time", "time": val},
                       timeout=SEND_TIMEOUT)
            time.sleep(TIME_TRIAL_WAIT)
            after_s = time.strftime("%Y-%m-%d %H:%M:%S", local_time_tuple())
            moved = False
            try:
                moved = abs(time.mktime(time.strptime(after_s, "%Y-%m-%d %H:%M:%S"))
                            - time.mktime(time.strptime(before_s,
                                                        "%Y-%m-%d %H:%M:%S"))) > 60
            except Exception:                               # noqa: BLE001
                moved = False
            trial = {"format": name, "value": val, "before": before_s,
                     "after": after_s, "moved": moved,
                     "sent": rec["sent"], "error": rec["error"]}
            time_trials.append(trial)
            log("set-time[%s] %r -> before=%s after=%s moved=%s"
                % (name, val, before_s, after_s, moved))
            # 每试一个格式都要把时间拨回去，避免影响后续步骤；返回值不能丢：
            # 循环内恢复失败说明兜底也可能救不回来，立刻跳进 finally 统一处理
            ok_trial, err_trial = set_local_time(t_before)
            time.sleep(TIME_APPLY_PAUSE)
            if not ok_trial:
                log("set-time 试点内恢复失败 errno=%s，转入兜底恢复" % err_trial)
                break
            if moved:
                winner = trial
                break
    finally:
        # 无论正常结束、抛异常还是 Ctrl-C，都不能把目标机时钟留在 +10 分钟
        restore_ok, restore_err = restore_local_time(t_before)
        if restore_ok:
            log("set-time 已恢复为 %s"
                % time.strftime("%Y-%m-%d %H:%M:%S", t_before))
        else:
            log("RESTORE FAILED: 系统时间未能恢复！当前 %s，应恢复为 %s，errno=%s"
                % (time.strftime("%Y-%m-%d %H:%M:%S"),
                   time.strftime("%Y-%m-%d %H:%M:%S", t_before), restore_err))
    rec_time = {
        "label": "set-time（多格式）", "host": "127.0.0.1", "payload": "",
        "sent": True, "replies": [], "new_procs": {}, "elapsed": 0,
        "error": "" if restore_ok else "restore failed: errno=%s" % restore_err,
        "note": "只有 / 分隔的 8 段格式才应生效；时间必须恢复成功",
        "pass": bool(restore_ok),
        "observed": {"trials": time_trials, "winner": winner,
                     "time_before": time.strftime("%Y-%m-%d %H:%M:%S", t_before),
                     "time_target": tgt_str,
                     "restore_ok": restore_ok, "restore_error": restore_err},
    }
    results.append(rec_time)
    log("set-time winner=%s restore_ok=%s errno=%s"
        % (winner, restore_ok, restore_err))

    # ---------------- 阶段 I：SYSTEM 任意命令执行 ----------------
    marker = "C:\\Windows\\Temp\\oe_regress_marker.txt"
    cmd3 = "echo REGRESS_OK> %s & whoami>> %s & ver>> %s" % (marker, marker, marker)
    run("killallproc", {"type": "killallproc", "cmd3": cmd3}, "127.0.0.1", wait=0,
        observe=lambda: {"marker": observe_marker(marker),
                         "bat": install_file_info("kill3.bat"),
                         "bat1": install_file_info("kill1.bat")},
        expect=expect_marker,
        note="期望 marker 生成且 whoami=nt authority\\system；Win10 上 kill1.bat 不应存在")

    # ---------------- 阶段 J：vdi（字段型） ----------------
    run("vdi", {"type": "vdi", "assist": "1", "desktop": "1"}, "127.0.0.1",
        wait=DEFAULT_WAIT,
        note="静态：读 assist/desktop，内部匹配 kvm 后调虚函数；通常无外部可观测")

    # ---------------- 阶段 K：LAN 路径抽测 ----------------
    run("desktop-type(via LAN)", {"type": "desktop-type"}, lan, want_reply=True,
        expect=expect_reply,
        note="验证跨机可达（同机发往本机 LAN IP，等价外部来源）")
    marker_size = file_info(marker).get("size") or 0
    run("killallproc(via LAN)",
        {"type": "killallproc", "cmd3": "echo LAN_OK>> %s" % marker},
        lan, wait=0,
        observe=lambda: {"marker": observe_marker_growth(marker, marker_size)},
        expect=lambda rec: ((rec["observed"] or {}).get("marker") or {}).get(
            "size", 0) > marker_size,
        note="验证 LAN 来源同样可执行 SYSTEM 命令（marker 应增长）")

    # ---------------- 阶段 K2：防火墙（放最后，避免影响 LAN 可达性测试） ----------------
    fw_before = firewall_rule_count()
    if fw_before.get("error"):
        log("WARN: 防火墙规则数不可用（%s），uninstall 判定按仅记录处理"
            % fw_before.get("error"))
    run("uninstall", {"type": "uninstall"}, "127.0.0.1", wait=UNINSTALL_WAIT,
        observe=lambda: {"before": fw_before, "after": firewall_rule_count()},
        expect=expect_firewall_dropped,
        note="期望防火墙规则数下降（MMC_ 前缀规则被删）")

    # ---------------- 阶段 K3：抓取 MMPC 自身日志与产物（诊断用） ----------------
    try:
        log_src = _in_install("log.txt")
        log_info = file_info(log_src) if log_src else {"exists": False}
        if log_info.get("exists"):
            import shutil
            shutil.copyfile(log_src, os.path.join(outdir, "mmpc_log.txt"))
            log("copied %s (%d bytes)" % (log_src, log_info.get("size", 0)))
            with open(log_src, "r", encoding="utf-8", errors="replace") as fh:
                tail = fh.readlines()[-400:]
            write(outdir, "mmpc_log_tail.txt", "".join(tail))
        for name in ("log.txt", "TeaSide.ini", "kill3.bat", "kill1.bat"):
            src = _in_install(name)
            if src is None:
                log("install_dir 未知，跳过产物抓取")
                break
            info = file_info(src)
            if info.get("exists"):
                import shutil
                shutil.copyfile(src, os.path.join(outdir, "oe_" + name))
                log("copied %s (%d bytes)" % (name, info.get("size", 0)))
    except Exception as exc:                                # noqa: BLE001
        log("copy artifacts failed: %s" % exc)

    # ---------------- 阶段 L：quit（最后） ----------------
    rec_quit = run("quit", {"type": "quit"}, "127.0.0.1", wait=QUIT_SETTLE,
                   note="应使 MMPC io_context 停止，之后 9030 不再响应")
    time.sleep(QUIT_SETTLE)
    after_quit = send("127.0.0.1", {"type": "desktop-type"},
                      timeout=SEND_TIMEOUT, want_reply=True)
    ctx["after_quit"] = {"sent": after_quit["sent"],
                         "replies": after_quit["replies"],
                         "error": after_quit["error"]}
    if after_quit["sent"]:
        # quit 之后不该再有回包；发送都没成功就没法判定
        rec_quit["pass"] = not after_quit["replies"]
    log("after quit: desktop-type replies=%d error=%r"
        % (len(after_quit["replies"]), after_quit["error"]))

    ctx["results"] = results
    failed = [r["label"] for r in results if r.get("pass") is False]
    unjudged = [r["label"] for r in results if r.get("pass") is None]
    ctx["summary"] = {
        "commands_tested": len([r for r in results if r.get("payload")]),
        "replied": [r["label"] for r in results if r.get("replies")],
        "spawned": dict((r["label"], r["new_procs"])
                        for r in results if r.get("new_procs")),
        "failures": [r["label"] + ": " + r["error"]
                     for r in results if r.get("error")],
        "failed": failed,
        "unjudged": unjudged,
        "verdict": "FAIL" if failed else "PASS",
        "install_dir_missing": not install_dir,
    }

    write(outdir, "regress.json", json.dumps(ctx, ensure_ascii=False, indent=2))

    lines = []
    a = lines.append
    a("=" * 78)
    a("MMPC UDP 9030 全命令回归")
    a("=" * 78)
    a("install_dir : %s" % install_dir)
    a("mmpc_image  : %s" % mmpc_image)
    a("lan         : %s" % lan)
    a("verdict     : %s（未通过 %d 项，仅记录 %d 项）"
      % ("FAIL" if failed else "PASS", len(failed), len(unjudged)))
    a("")
    for r in results:
        a("--- %s  (host=%s, %d B, sent=%s%s)"
          % (r["label"], r.get("host", ""), r.get("bytes", 0),
             r.get("sent"), (", err=" + r["error"]) if r.get("error") else ""))
        if r.get("payload"):
            a("    payload   : %s" % r["payload"])
        if r.get("note"):
            a("    expect    : %s" % r["note"])
        if r.get("pass") is not None:
            a("    judge     : %s" % ("PASS" if r.get("pass") else "FAIL"))
        if r.get("replies"):
            for rep in r["replies"]:
                a("    reply     : from %s %r" % (rep["from"], rep["text"]))
        elif r.get("want_reply_expected"):
            a("    reply     : (timeout)")
        if r.get("new_procs"):
            a("    new procs : %s" % r["new_procs"])
        if r.get("observed") is not None:
            a("    observed  : %s" % json.dumps(r["observed"],
                                                ensure_ascii=False)[:800])
    a("")
    a("--- after quit ---")
    a("    desktop-type replies after quit: %d, error=%r"
      % (len(ctx["after_quit"]["replies"]), ctx["after_quit"]["error"]))
    a("")
    a("未通过 %d 项：%s" % (len(failed), ", ".join(failed) if failed else "-"))
    a("仅记录 %d 项：%s"
      % (len(unjudged), ", ".join(unjudged) if unjudged else "-"))
    a("=" * 78)
    write(outdir, "regress.txt", "\n".join(lines) + "\n")
    log("wrote regress.json / regress.txt to %s" % outdir)
    log("回归结果：%s（未通过 %d 项 / 仅记录 %d 项）"
        % ("FAIL" if failed else "PASS", len(failed), len(unjudged)))
    _set_log_sink(None)
    # 有判定为 False 的记录就以 2 退出，否则 CI 永远不会红
    return 2 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(run_regress(sys.argv[1] if len(sys.argv) > 1 else "."))
    except Exception:
        import traceback
        tb = traceback.format_exc()
        log("FATAL:\n" + tb)
        try:
            write(sys.argv[1] if len(sys.argv) > 1 else ".", "regress_traceback.txt", tb)
        except Exception:
            pass
        sys.exit(3)