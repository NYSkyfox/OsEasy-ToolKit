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
import socket
import subprocess
import sys
import time

from ctypes import wintypes

PORT = 9030
MAX_PAYLOAD = 1023


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def log(msg):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(line)
    sys.stdout.flush()


def write(outdir, name, data):
    path = os.path.join(outdir, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(data)
    return path


def payload(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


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


def procs():
    """name(lower) -> [pid, ...]"""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.restype = wintypes.BOOL
    k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32)]
    k32.Process32NextW.restype = wintypes.BOOL
    k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]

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


def image_paths():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.QueryFullProcessImageNameW.restype = wintypes.BOOL
    k32.QueryFullProcessImageNameW.argtypes = [
        wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
        ctypes.POINTER(wintypes.DWORD)]
    psapi.EnumProcesses.restype = wintypes.BOOL
    psapi.EnumProcesses.argtypes = [
        ctypes.POINTER(wintypes.DWORD), wintypes.DWORD,
        ctypes.POINTER(wintypes.DWORD)]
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


def mmpc_dir():
    for pid, path in image_paths().items():
        if os.path.basename(path).lower() == "mmpc.exe":
            return os.path.dirname(path), path
    return "", ""


def read_tea_flag(install_dir):
    ini = os.path.join(install_dir, "TeaSide.ini")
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


def firewall_rule_count():
    try:
        res = subprocess.run(
            ["netsh", "advfirewall", "firewall", "show", "rule", "name=all"],
            capture_output=True, text=True, errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError) as exc:
        return {"error": str(exc)}
    count = 0
    mmc = 0
    for line in res.stdout.splitlines():
        s = line.strip()
        if s.lower().startswith("rule name:"):
            count += 1
            if "mmc_" in s.lower():
                mmc += 1
    return {"rules": count, "mmc_rules": mmc, "rc": res.returncode}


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
# 主流程
# --------------------------------------------------------------------------- #
def run_regress(outdir=".", on_log=None):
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
    log("install_dir=%r  mmpc_image=%r" % (install_dir, mmpc_image))
    log("lan=%s  port=%d" % (lan, PORT))

    results = []
    ctx = {"install_dir": install_dir, "mmpc_image": mmpc_image,
           "lan": lan, "port": PORT}

    def run(label, obj, host, want_reply=False, wait=1.8,
            observe=None, note=""):
        before = procs()
        t0 = time.time()
        res = send(host, obj, timeout=max(2.0, wait), want_reply=want_reply)
        time.sleep(wait)
        after = procs()
        rec = {
            "label": label, "host": host, "payload": res["payload"],
            "bytes": res["bytes"], "sent": res["sent"], "error": res["error"],
            "replies": res["replies"],
            "new_procs": diff_procs(before, after),
            "elapsed": round(time.time() - t0, 2),
            "note": note,
        }
        if observe is not None:
            try:
                rec["observed"] = observe()
            except Exception as exc:                       # noqa: BLE001
                rec["observed"] = {"error": str(exc)}
        results.append(rec)
        log("%-22s sent=%s replies=%d new_procs=%s"
            % (label, rec["sent"], len(rec["replies"]), rec["new_procs"]))
        if rec["replies"]:
            for r in rec["replies"]:
                log("    reply from %s: %r" % (r["from"], r["text"]))
        if rec.get("observed") is not None:
            log("    observed: %s" % json.dumps(rec["observed"], ensure_ascii=False)[:300])
        return rec

    # ---------------- 阶段 A：只读 / 信息类（应回包） ----------------
    run("desktop-type", {"type": "desktop-type"}, "127.0.0.1", want_reply=True)
    run("terminal-mac", {"type": "terminal-mac"}, "127.0.0.1", want_reply=True)
    run("idv-terminal-mac", {"type": "idv-terminal-mac"}, "127.0.0.1", want_reply=True)

    # ---------------- 阶段 B：无副作用写内存 ----------------
    run("set-teaAndStu-ip",
        {"type": "set-teaAndStu-ip", "teaIp": lan, "stuIp": lan}, "127.0.0.1")

    # ---------------- 阶段 C：拉起类（可观测新进程） ----------------
    run("npd-auto", {"type": "npd-auto"}, "127.0.0.1", wait=2.5,
        observe=lambda: {"devicecontrol_alive": bool(
            [p for n, p in procs().items() if n.startswith("devicecontrol")])},
        note="期望出现 DeviceControl_x64/x86.exe")

    dir_before = dir_listing(install_dir)
    liss_rec = run(
        "start-lissNet",
        {"type": "start-lissNet", "ip": lan, "mac": "AA-BB-CC-DD-EE-FF",
         "filepath": "C:\\oe_lissnet_probe.txt"}, "127.0.0.1", wait=0.2,
        observe=lambda: {
            "liss_proc_seen": watch_proc("lissnetinfo", seconds=8.0),
            "liss_output": file_info("C:\\oe_lissnet_probe.txt"),
        },
        note="高频轮询 8s 捕获短命进程；并检查 filepath 输出文件")
    liss_rec["install_dir_diff"] = diff_listing(dir_before, dir_listing(install_dir))
    log("    install_dir_diff: %s"
        % json.dumps(liss_rec["install_dir_diff"], ensure_ascii=False)[:400])

    run("start-multiclient", {"type": "start-multiclient"}, "127.0.0.1", wait=2.0,
        observe=lambda: {"multiclient": bool(
            [p for n, p in procs().items() if n == "multiclient.exe"])},
        note="仅 ctx+0x55!=0 时才会拉起；普通机器应无变化")

    run("multi-config",
        {"type": "multi-config", "exePath": "C:\\Windows\\System32\\notepad.exe"},
        "127.0.0.1", wait=2.5,
        observe=lambda: {"notepad": bool(
            [p for n, p in procs().items() if n == "notepad.exe"])},
        note="期望以登录用户身份出现 notepad.exe")

    # ---------------- 阶段 D：杀进程类 ----------------
    run("kill-deviceControl", {"type": "kill-deviceControl"}, "127.0.0.1", wait=2.0,
        observe=lambda: {"devicecontrol_alive": bool(
            [p for n, p in procs().items() if n.startswith("devicecontrol")])},
        note="期望 DeviceControl 消失")

    rec_quit = run("quit-daemon", {"type": "quit-daemon"}, "127.0.0.1", wait=1.0)
    rec_kill = run("kill-student", {"type": "kill-student"}, "127.0.0.1", wait=2.0,
                   observe=lambda: {"student_alive": bool(
                       [p for n, p in procs().items() if n == "student.exe"])},
                   note="期望 Student.exe 消失")
    time.sleep(8.0)
    rec_stay = {
        "label": "kill-student 保持性（8 秒后复查）",
        "host": "127.0.0.1", "payload": "", "sent": True, "error": "",
        "replies": [], "new_procs": {}, "elapsed": 0, "note": "",
        "observed": {"student_alive": bool(
            [p for n, p in procs().items() if n == "student.exe"])},
    }
    results.append(rec_stay)
    log("8s after kill-student: student_alive=%s"
        % rec_stay["observed"]["student_alive"])

    # ---------------- 阶段 E：恢复（守护会重新拉起 Student.exe） ----------------
    run("daemon", {"type": "daemon"}, "127.0.0.1", wait=10.0,
        observe=lambda: {"student_alive": bool(
            [p for n, p in procs().items() if n == "student.exe"])},
        note="期望看门狗 3s + Sleep(5s) 后重新拉起 Student.exe")

    # ---------------- 阶段 F：配置 / 持久化 ----------------
    run("start-teacher", {"type": "start-teacher"}, "127.0.0.1", wait=2.5,
        observe=lambda: read_tea_flag(install_dir),
        note="期望 Teacher.exe 出现且 TeaSide.ini Flag=1")

    run("regedit-broadcast", {"type": "regedit-broadcast", "broadcast": 1},
        "127.0.0.1", wait=1.0, observe=reg_broadcast,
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
    for name, val in candidates:
        before_s = time.strftime("%Y-%m-%d %H:%M:%S", local_time_tuple())
        rec = send("127.0.0.1", {"type": "set-time", "time": val}, timeout=2.0)
        time.sleep(1.2)
        after_s = time.strftime("%Y-%m-%d %H:%M:%S", local_time_tuple())
        moved = False
        try:
            moved = abs(time.mktime(time.strptime(after_s, "%Y-%m-%d %H:%M:%S"))
                        - time.mktime(time.strptime(before_s, "%Y-%m-%d %H:%M:%S"))) > 60
        except Exception:                                   # noqa: BLE001
            moved = False
        trial = {"format": name, "value": val, "before": before_s,
                 "after": after_s, "moved": moved,
                 "sent": rec["sent"], "error": rec["error"]}
        time_trials.append(trial)
        log("set-time[%s] %r -> before=%s after=%s moved=%s"
            % (name, val, before_s, after_s, moved))
        # 还原，避免影响后续步骤
        set_local_time(t_before)
        time.sleep(0.4)
        if moved:
            winner = trial
            break
    ok_restore, err = set_local_time(t_before)
    rec_time = {
        "label": "set-time（多格式）", "host": "127.0.0.1", "payload": "",
        "sent": True, "error": "", "replies": [], "new_procs": {},
        "elapsed": 0, "note": "只有 / 分隔的 8 段格式才应生效",
        "observed": {"trials": time_trials, "winner": winner,
                     "time_before": time.strftime("%Y-%m-%d %H:%M:%S", t_before),
                     "time_target": tgt_str,
                     "restore_ok": ok_restore, "restore_error": err},
    }
    results.append(rec_time)
    log("set-time winner=%s restore_ok=%s errno=%s"
        % (winner, ok_restore, err))

    # ---------------- 阶段 I：SYSTEM 任意命令执行 ----------------
    marker = "C:\\Windows\\Temp\\oe_regress_marker.txt"
    cmd3 = "echo REGRESS_OK> %s & whoami>> %s & ver>> %s" % (marker, marker, marker)
    run("killallproc", {"type": "killallproc", "cmd3": cmd3}, "127.0.0.1", wait=2.5,
        observe=lambda: {"marker": file_info(marker),
                         "bat": file_info(os.path.join(install_dir, "kill3.bat")),
                         "bat1": file_info(os.path.join(install_dir, "kill1.bat"))},
        note="期望 marker 生成且 whoami=nt authority\\system；Win10 上 kill1.bat 不应存在")

    # ---------------- 阶段 J：vdi（字段型） ----------------
    run("vdi", {"type": "vdi", "assist": "1", "desktop": "1"}, "127.0.0.1", wait=1.5,
        note="静态：读 assist/desktop，内部匹配 kvm 后调虚函数；通常无外部可观测")

    # ---------------- 阶段 K：LAN 路径抽测 ----------------
    run("desktop-type(via LAN)", {"type": "desktop-type"}, lan, want_reply=True,
        note="验证跨机可达（同机发往本机 LAN IP，等价外部来源）")
    run("killallproc(via LAN)",
        {"type": "killallproc", "cmd3": "echo LAN_OK>> %s" % marker},
        lan, wait=2.0,
        observe=lambda: {"marker": file_info(marker)},
        note="验证 LAN 来源同样可执行 SYSTEM 命令")

    # ---------------- 阶段 K2：防火墙（放最后，避免影响 LAN 可达性测试） ----------------
    fw_before = firewall_rule_count()
    run("uninstall", {"type": "uninstall"}, "127.0.0.1", wait=3.0,
        observe=lambda: {"before": fw_before, "after": firewall_rule_count()},
        note="期望防火墙规则数下降（MMC_ 前缀规则被删）")

    # ---------------- 阶段 K3：抓取 MMPC 自身日志与产物（诊断用） ----------------
    try:
        log_src = os.path.join(install_dir, "log.txt")
        log_info = file_info(log_src)
        if log_info.get("exists"):
            import shutil
            shutil.copyfile(log_src, os.path.join(outdir, "mmpc_log.txt"))
            log("copied %s (%d bytes)" % (log_src, log_info.get("size", 0)))
            with open(log_src, "r", encoding="utf-8", errors="replace") as fh:
                tail = fh.readlines()[-400:]
            write(outdir, "mmpc_log_tail.txt", "".join(tail))
        for name in ("log.txt", "TeaSide.ini", "kill3.bat", "kill1.bat"):
            src = os.path.join(install_dir, name)
            info = file_info(src)
            if info.get("exists"):
                import shutil
                shutil.copyfile(src, os.path.join(outdir, "oe_" + name))
                log("copied %s (%d bytes)" % (name, info.get("size", 0)))
    except Exception as exc:                                # noqa: BLE001
        log("copy artifacts failed: %s" % exc)

    # ---------------- 阶段 L：quit（最后） ----------------
    rec_quit2 = run("quit", {"type": "quit"}, "127.0.0.1", wait=1.0,
                    note="应使 MMPC io_context 停止，之后 9030 不再响应")
    time.sleep(1.0)
    after_quit = send("127.0.0.1", {"type": "desktop-type"}, timeout=2.0,
                      want_reply=True)
    ctx["after_quit"] = {"sent": after_quit["sent"],
                         "replies": after_quit["replies"],
                         "error": after_quit["error"]}
    log("after quit: desktop-type replies=%d error=%r"
        % (len(after_quit["replies"]), after_quit["error"]))

    ctx["results"] = results
    ctx["summary"] = {
        "commands_tested": len([r for r in results if r.get("payload")]),
        "replied": [r["label"] for r in results if r.get("replies")],
        "spawned": dict((r["label"], r["new_procs"])
                        for r in results if r.get("new_procs")),
        "failures": [r["label"] + ": " + r["error"]
                     for r in results if r.get("error")],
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
    a("")
    for r in results:
        a("--- %s  (host=%s, %d B, sent=%s%s)"
          % (r["label"], r.get("host", ""), r.get("bytes", 0),
             r.get("sent"), (", err=" + r["error"]) if r.get("error") else ""))
        if r.get("payload"):
            a("    payload   : %s" % r["payload"])
        if r.get("note"):
            a("    expect    : %s" % r["note"])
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
    a("=" * 78)
    write(outdir, "regress.txt", "\n".join(lines) + "\n")
    log("wrote regress.json / regress.txt to %s" % outdir)
    return 0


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