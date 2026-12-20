# -*- coding: utf-8 -*-
"""首页要的状态：本机、OsEasy 安装/版本、运行状态、角色与频道、教师机。

三条刻意的设计：

  * **一项一个函数、一项一个小 dict**：界面才能逐项填。等 7777 广播要几秒，不能让它
    拖住「本机内存多少」这种毫秒级的信息；
  * **读盘/起进程都能注入**（reader/runner/isdir）：所以 Linux 上也能确定性地测，
    不至于「只有 Windows 才敢改」；
  * **网络默认不扫**：绑 7777 等一段时间是用户主动动作，不放在首页采集路径上 ——
    启动时由首页后台扫描一次，之后要重扫请点顶部「刷新教师机列表」。

这里只做「取事实」，不做排版；文案与布局在 app/gui/pages/home。
"""
from __future__ import annotations

import json
import os
import platform
import re
import shutil
import socket
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
import time

from oseasy_toolkit import config as _config_pkg  # noqa: F401  (确保包已定位)
from oseasy_toolkit.config import oseasy as CONF
from oseasy_toolkit.core import channel as CHANNEL
from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.features.discovery import teacher_finder as TF
from oseasy_toolkit.features.oseasy_config import locate as LOCATE
from oseasy_toolkit.platform.win import elevate as IDENT
from oseasy_toolkit.features.oseasy_config import apply as APPLY
from oseasy_toolkit.features.oseasy_config import service as MMPC_SVC

#: 角色：厂商 GetPrivateProfileInt 语义，1 = 教师端，其余按学生端
ROLE_TEXT = {0: "学生端", 1: "教师端"}

#: 采集并发数：9 项互不依赖，但好几项要起子进程
COLLECT_WORKERS = 4

#: 缓存有效期（秒）：文件类短、版本号长、广播结果供全局复用
TTL_FAST = 5.0
TTL_VERSION = 60.0
TTL_TEACHER = 120.0
#: 顶部摘要等「展示用」读取的期限：只在读，不再触发采集，过期宁可不显示
TTL_DISPLAY = 3600.0

#: 进程与服务要在意的厂商程序（顺序即展示顺序）
WATCH_PROCESSES = (CONF.EXE_MMPC, CONF.EXE_TEACHER, CONF.EXE_STUDENT,
                   CONF.EXE_SCREENRENDER, CONF.EXE_MULTICLIENT)

_cache = {}


def cache_get(key, ttl):
    hit = _cache.get(key)
    if not hit:
        return None
    value, at = hit
    if (time.time() - at) > ttl:
        return None
    return value


def cache_put(key, value):
    _cache[key] = (value, time.time())
    return value


def cache_clear():
    _cache.clear()


# ---------------------------------------------------------------- 基础读取
def read_text(path, reader=None):
    """读文本：先 UTF-8/sig，再 GBK，最后带替换。失败返回空串。"""
    try:
        raw = reader(path) if reader else open(path, "rb").read()
    except Exception:                # noqa: BLE001 - 读不到就是空
        return ""
    if isinstance(raw, str):
        return raw
    for encoding in ("utf-8-sig", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _run(args, timeout=8):
    """跑一条命令拿文本；Windows 上不弹黑框。失败返回空串。"""
    kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT,
              "stdin": subprocess.DEVNULL, "timeout": timeout}
    if hasattr(subprocess, "CREATE_NO_WINDOW"):
        kwargs["creationflags"] = 0x08000000
    try:
        proc = subprocess.run(list(args), **kwargs)
    except (OSError, subprocess.SubprocessError):
        return ""
    raw = proc.stdout or b""
    for encoding in ("gbk", "utf-8"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _mb(value):
    """字节 -> 人话（GB / MB）。"""
    try:
        value = float(value)
    except (TypeError, ValueError):
        return "-"
    if value >= 1024 ** 3:
        return "%.1f GB" % (value / 1024.0 ** 3)
    return "%.0f MB" % (value / 1024.0 ** 2)


# ---------------------------------------------------------------- 安装与版本
def install_of(install_dir, isdir=None, isfile=None, source=""):
    """安装目录在不在、关键文件在不在。source 说明这个目录是怎么找到的。"""
    probe_dir = os.path.isdir if isdir is None else isdir
    probe_file = os.path.isfile if isfile is None else isfile
    base = (install_dir or "").rstrip("\\/")
    core = OSPATHS.core_conf_path(base, isfile=probe_file) if base else ""
    files = [CONF.TEA_SIDE_INI, CONF.VERSION_FILE, CONF.CORE_CONF_NAME]
    exes = [CONF.EXE_MMPC, CONF.EXE_TEACHER, CONF.EXE_STUDENT,
            CONF.EXE_SCREENRENDER]
    info = {
        "dir": base,
        "source": source or "",
        "exists": bool(base) and probe_dir(base),
        "core_conf": core if core and probe_file(core) else "",
        # core.conf 的正式位置是 skin/ 下，根目录那份只是后备候选
        "files": {name: (bool(core) if name == CONF.CORE_CONF_NAME
                         else bool(base) and probe_file(os.path.join(base, name)))
                  for name in files},
        "exe": {name: bool(base) and probe_file(os.path.join(base, name))
                for name in exes},
    }
    info["missing"] = [name for name, ok in info["files"].items() if not ok]
    return info


def version_of(install_dir, reader=None):
    """读 <安装目录>/version —— 厂商写的是 {"version":"V10.9.1.5145"}。

    三种都兜：合法 JSON、只有 "version":"..." 的残破 JSON、纯文本一行。
    """
    base = (install_dir or "").rstrip("\\/")
    path = os.path.join(base, CONF.VERSION_FILE) if base else ""
    text = read_text(path, reader=reader) if path else ""
    out = {"path": path, "raw": text.strip()[:200], "text": "", "found": False}
    if not text.strip():
        return out
    try:
        obj = json.loads(text)
    except ValueError:
        obj = None
    if isinstance(obj, dict):
        value = obj.get("version") or obj.get("Version") or ""
        if value:
            out.update(text=str(value).strip(), found=True)
            return out
    hit = re.search(r'"\s*version\s*"\s*:\s*"([^"]+)"', text, re.I)
    if hit:
        out.update(text=hit.group(1).strip(), found=True)
        return out
    first = text.strip().splitlines()[0].strip()
    if first:
        out.update(text=first[:60], found=True)
    return out


def mode_of(install_dir):
    """角色：读 TeaSide.ini 的 [TeaSide] Flag（1=教师端，其余=学生端）。"""
    flag, note = APPLY.read_teaside(install_dir)
    return {"flag": flag, "role": ROLE_TEXT.get(int(flag or 0), "学生端"),
            "note": note}


def channel_of(install_dir, reader=None):
    """频道：core.conf 里所有 /channel/N/（当前频道 = 第一个，掩码 1<<N）。"""
    base = (install_dir or "").rstrip("\\/")
    path = ""
    if base:
        cands = OSPATHS.core_conf_candidates(base)
        for one in cands:
            if os.path.isfile(one):
                path = one
                break
        path = path or (cands[0] if cands else "")
    text = read_text(path, reader=reader) if path else ""
    found = [int(n) for n in re.findall(r"/channel/(\d+)/", text)]
    out = {"path": path, "indices": sorted(set(found)), "n": None, "mask": None,
           "text": "未读到 core.conf"}
    if found:
        n = found[0]
        out.update(n=n, mask=1 << n,
                   text="频道 %d（掩码 %d%s）" % (
                       n, 1 << n,
                       "，core.conf 里还有 %d 个频道" % (len(set(found)) - 1)
                       if len(set(found)) > 1 else ""))
    return out


# ---------------------------------------------------------------- 运行状态
def services_of(query=None):
    """关键服务：MMPC（厂商主服务）。非 Windows 只给一条说明。"""
    if os.name != "nt":
        return {"supported": False, "items": [],
                "text": "非 Windows：服务状态只在目标机上有效"}
    rows = []
    try:
        state = MMPC_SVC.query()
        rows.append({"name": MMPC_SVC.SERVICE,
                     "state": state.get("text") or state.get("state", "?"),
                     "text": state.get("text") or ""})
    except Exception as exc:         # noqa: BLE001 - 查不到也要显示一行
        rows.append({"name": MMPC_SVC.SERVICE, "state": "?", "text": str(exc)})
    return {"supported": True, "items": rows, "text": ""}


def processes_of(names=WATCH_PROCESSES, runner=None):
    """哪些厂商进程在跑（Windows: tasklist CSV；其它平台明确说「不支持」）。"""
    if os.name != "nt":
        return {"supported": False, "running": [], "missing": list(names),
                "text": "非 Windows：进程状态只在目标机上有效"}
    if runner is None:
        # 内置 psutil 可用就不必起 tasklist 子进程（1.44.0）
        from oseasy_toolkit.platform import psapi
        seen = psapi.names()
        if seen:
            running = [name for name in names if name.lower() in seen]
            missing = [name for name in names if name.lower() not in seen]
            return {"supported": True, "running": running, "missing": missing,
                    "source": "psutil", "text": ""}
    out = runner(["tasklist", "/FO", "CSV", "/NH"]) if runner else \
        _run(["tasklist", "/FO", "CSV", "/NH"])
    seen = set()
    for line in (out or "").splitlines():
        parts = [one.strip('"') for one in line.split('","')]
        if parts and parts[0]:
            seen.add(parts[0].lstrip('"').lower())
    running = [name for name in names if name.lower() in seen]
    missing = [name for name in names if name.lower() not in seen]
    return {"supported": True, "running": running, "missing": missing,
            "text": "" if (running or missing) else "tasklist 没有输出（权限不足？）"}


# ---------------------------------------------------------------- 本机信息
def _cpu_text():
    if os.name == "nt":
        try:
            import winreg
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            with key:
                return str(winreg.QueryValueEx(key, "ProcessorNameString")[0]).strip()
        except Exception:            # noqa: BLE001
            return platform.processor() or "?"
    text = read_text("/proc/cpuinfo")
    hit = re.search(r"model name\s*:\s*(.+)", text)
    return hit.group(1).strip() if hit else (platform.processor() or "?")


def _mem_total():
    """物理内存字节数；拿不到返回 0。内置 psutil 可用时先问它（1.44.1）。"""
    from oseasy_toolkit.platform import psapi
    fast = psapi.memory_total()
    if fast:
        return fast
    if os.name == "nt":
        try:
            import ctypes

            class _Status(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong),
                            ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong),
                            ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong),
                            ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

            status = _Status()
            status.dwLength = ctypes.sizeof(_Status)
            if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return int(status.ullTotalPhys)
        except Exception:            # noqa: BLE001
            pass
        return 0
    text = read_text("/proc/meminfo")
    hit = re.search(r"MemTotal:\s*(\d+)\s*kB", text)
    return int(hit.group(1)) * 1024 if hit else 0


def device_of(ifaces=None, privilege=None):
    """本机一屏信息。ifaces 可注入（网卡枚举在 Windows 上不便宜，走 arp 的缓存）。"""
    host = ""
    try:
        host = socket.gethostname()
    except Exception:                # noqa: BLE001
        host = "?"
    user = ""
    try:
        import getpass
        user = getpass.getuser()
    except Exception:                # noqa: BLE001
        user = "?"
    rows = []
    if ifaces is not None:
        try:
            rows = ifaces() or []
        except Exception:            # noqa: BLE001
            rows = []
    ip = mac = ""
    for row in rows:
        if row.get("ip") and row.get("up"):
            ip, mac = row.get("ip", ""), row.get("mac", "")
            break
    if not ip and rows:
        ip, mac = rows[0].get("ip", ""), rows[0].get("mac", "")
    return {
        "host": host,
        "user": user,
        "system": "%s %s" % (platform.system() or "?", platform.release() or ""),
        "arch": platform.machine() or "?",
        "cpu": _cpu_text(),
        "cores": os.cpu_count() or 0,
        "mem": _mb(_mem_total()),
        "python": "%s (%d bit)" % (platform.python_version(),
                                   8 * struct.calcsize("P")),
        "ip": ip or "未取到",
        "mac": mac or "未取到",
        "priv": (privilege() if callable(privilege) else IDENT.privilege()),
    }


def disk_of(path):
    """某个盘的剩余/总量（安装目录所在盘最直观）。"""
    try:
        usage = shutil.disk_usage(path or os.path.abspath(os.sep))
    except OSError:
        return {"free": "-", "total": "-", "ok": False}
    return {"free": _mb(usage.free), "total": _mb(usage.total), "ok": True}


def toolkit_of(startup_ms=None):
    """工具箱自身：版本、Python、启动耗时。"""
    try:
        from oseasy_toolkit.version import __version__
    except Exception:                # noqa: BLE001
        __version__ = "?"
    return {"version": __version__,
            "python": platform.python_version(),
            "bits": 8 * struct.calcsize("P"),
            "startup_ms": startup_ms,
            "frozen": bool(getattr(sys, "frozen", False))}


# ---------------------------------------------------------------- 教师机（7777）
def _teacher_items(seen):
    """把广播条目按教师机 IP 归并，保留每台机器各自的频道号与原始掩码。"""
    by_ip = {}
    order = []
    for item in seen or []:
        ip = (item.get("teacher_ip") or item.get("src") or "").strip()
        if not ip:
            continue
        node = by_ip.get(ip)
        if node is None:
            node = {"ip": ip, "channels": set(), "masks": set()}
            by_ip[ip] = node
            order.append(ip)
        chan = item.get("channel")
        if chan is not None:
            node["masks"].add(chan)
            for one in CHANNEL.channels_of(chan):
                node["channels"].add(one)
    return [{"ip": ip, "channels": sorted(by_ip[ip]["channels"]),
             "masks": sorted(by_ip[ip]["masks"])} for ip in order]


def teachers_of(timeout=3.0, channel_mask=None, listener=None):
    """收一整段 7777 窗口：有几个不同教师机、各自频道。

    与「找教师机」的区别：那个命中就返回（要的是最快拿到 IP），这里要**收满窗口**，
    否则「一共有几个教师机」永远只有 1。listener 可注入，测试不用真发包。
    """
    find = listener or (lambda **kw: TF.find_teacher(**kw))
    try:
        result = find(timeout=timeout, expected_channel=channel_mask,
                      match_first=False)
    except TypeError:                # 旧签名（没有 match_first）
        result = find(timeout=timeout, expected_channel=channel_mask)
    except Exception as exc:         # noqa: BLE001 - 绑不上端口也要能显示
        return {"count": 0, "ips": [], "channels": [], "masks": [], "items": [],
                "error": str(exc),
                "text": "扫描失败：%s" % exc}
    all_seen = getattr(result, "seen", None) or []
    # 所有收到的教师机（含其它频道）给下拉选择用；下面过滤后的列表只用于
    # "当前频道建议的教师机"。
    all_items = _teacher_items(all_seen)
    # 只统计与本机频道有交集的广播：启动扫描收满窗口时也会收到其它教室/频道的
    # 广播，不过滤会把它们当成「当前教师机」。
    seen = [item for item in all_seen
            if channel_mask is None or item.get("channel") is None
            or CHANNEL.intersects(item.get("channel"), channel_mask)]
    ips = []
    channels = set()          # 频道号（掩码换算后）—— 界面显示这个
    masks = set()             # 报文原值（掩码）—— 留着给对抓包
    for item in seen:
        ip = (item.get("teacher_ip") or item.get("src") or "").strip()
        if ip and ip not in ips:
            ips.append(ip)
        chan = item.get("channel")
        if chan is not None:
            masks.add(chan)
            # 7777 的 channel 是掩码（1<<N），不是频道号；多位掩码会拆出多个频道
            for one in CHANNEL.channels_of(chan):
                channels.add(one)
    reason = getattr(result, "reason", "")
    text = ""
    if ips:
        text = "%d 台教师机：%s" % (len(ips), "，".join(ips[:6]))
        if len(ips) > 6:
            text += " …"
    else:
        if all_seen and channel_mask is not None and reason == TF.REASON_OK:
            reason = TF.REASON_MISMATCH
        text = TF.REASON_TEXT.get(reason, "没有收到广播") or "没有收到广播"
    return {"count": len(ips), "ips": ips, "channels": sorted(channels),
            "masks": sorted(masks), "reason": reason, "text": text,
            "items": all_items,
            "at": time.time(),
            "error": getattr(result, "error", "") or ""}


def teachers_cached(ttl=None):
    """上一次教师机扫描的结果；没有或已过期时返回 None（不会触发扫描）。"""
    return cache_get("teachers", TTL_TEACHER if ttl is None else ttl)


def refresh_teachers(timeout=3.0, channel_mask=None):
    """清掉教师机列表缓存，立即重新监听 7777 并把新结果写回缓存。"""
    _cache.pop("teachers", None)
    if channel_mask is None:
        channel_mask = (cache_get("channel", TTL_DISPLAY) or {}).get("mask")
        if channel_mask is None:
            base = OSPATHS.existing_install_dir() or OSPATHS.default_install_dir()
            try:
                channel_mask = channel_of(base).get("mask")
            except Exception:            # noqa: BLE001 - 读不到频道就不过滤
                channel_mask = None
    value = teachers_of(timeout=timeout, channel_mask=channel_mask)
    return cache_put("teachers", value)


def current_teacher(device=None, channel=None):
    """当前教师机：给顶部栏与其它页面直接读缓存，不绑定 7777。

    只回答一台 —— 扫描结果可能有多台，但「当前」在这个工具里就是同频道的
    那一台，多台并列放不进一行；完整列表仍在首页卡片里。
    频道优先取本机 skin/core.conf 的值，读不到时退回扫描里听到的频道。
    """
    cached = teachers_cached(TTL_DISPLAY) or {}
    ips = [one for one in (cached.get("ips") or []) if one]
    chan = channel if channel is not None else cache_get("channel", TTL_DISPLAY)
    number = (chan or {}).get("n")
    mask = (chan or {}).get("mask")
    heard = cached.get("channels") or []
    if number is None and heard:
        number = heard[0]
        mask = CHANNEL.mask_of(number)
    # 有每台机器自己的频道映射时，优先取与当前频道匹配的那台；旧缓存没有
    # items 字段就继续用已经过滤过的 ips。
    ip = ""
    for item in cached.get("items") or []:
        one_ip = (item.get("ip") or "").strip()
        chans = item.get("channels") or []
        if one_ip and (number is None or number in chans):
            ip = one_ip
            break
    if not ip:
        ip = ips[0] if ips else ""
    return {"ip": ip,
            "count": cached.get("count") or 0,
            "channel": number,
            "mask": mask,
            "channel_text": CHANNEL.describe(mask) if mask else "未读到",
            "at": cached.get("at")}


def teacher_ip():
    """当前教师机地址（无则空串）。需要教师机的功能直接用它，不必再扫 7777。"""
    return current_teacher()["ip"]


def current_local_ip():
    """本机地址（只读缓存，不触发采集、也不写回）。

    1.43.0 的教训：这里曾用 `device_of()` 兜底并把结果写进缓存 —— 但枚举网卡需要
    传入 ifaces，裸调用在 Linux 上取不到地址，于是首页采集读到这份空值，整页显示
    「未取到」。展示层只读不写，值由首页采集负责。
    """
    value = cache_get("device", TTL_DISPLAY) or {}
    ip = value.get("ip") or ""
    return "" if ip in ("未取到", "-") else ip


# ---------------------------------------------------------------- 屏幕广播
#: 屏幕广播组播端口（229.1.x.y）；1.5 秒足够收到 30fps 的首包
BROADCAST_PORT = 7778
BROADCAST_TIMEOUT = 1.5


def broadcast_of(timeout=BROADCAST_TIMEOUT, teacher=None, prober=None,
                 port=BROADCAST_PORT, group=None):
    """当前教师机频道下有没有屏幕广播流：join 一次 229.1.x.y:7778 收一个包。

    组播组按教师机 IP 末两段推导（与收流同一套规则），没有教师机地址就不猜；
    prober 可注入，测试不真的绑端口。
    """
    ip = (teacher_ip() if teacher is None else teacher) or ""
    ip = str(ip).strip()
    if not ip:
        return {"found": False, "group": "", "port": port, "bytes": 0,
                "text": "无教师机地址，未探测"}
    from oseasy_toolkit.features.screencast import live as LIVE
    from oseasy_toolkit.features.screencast import watchdog as WATCH
    try:
        target = group or LIVE.group_for_teacher(ip)
    except ValueError:
        return {"found": False, "group": "", "port": port, "bytes": 0,
                "text": "教师机地址不合法，未探测"}
    probe = prober or WATCH.probe_once
    got = probe(target, port, timeout=timeout)
    if not got:
        return {"found": False, "group": target, "port": port, "bytes": 0,
                "text": "无（%.0f 秒内未收到 %s:%d）" % (timeout, target, port)}
    data = got[0] if isinstance(got, tuple) else got
    size = len(data or b"")
    return {"found": True, "group": target, "port": port, "bytes": size,
            "text": "有（%s:%d，首包 %d 字节）" % (target, port, size)}


# ---------------------------------------------------------------- 汇总
def voi_of(reader=None):
    """VOI 还原模式摘要：{"text": 一行, "ok": 是否读到, "mode": 键名}。

    只在装了 VOI 客户端的机器上有内容；其它机器返回「未安装 VOI 客户端」。导入放在函数
    内部：不装 VOI 的机器连 features.voi 都不需要拉起，首页启动更快。
    """
    probe = reader
    if probe is None:
        try:
            from oseasy_toolkit.features.voi import state as VOISTATE
        except Exception as exc:                      # noqa: BLE001 - 缺模块按未安装处理
            return {"text": "不可用（%s）" % exc, "ok": False, "mode": ""}
        probe = VOISTATE.summary
    try:
        info = probe() or {}
    except Exception as exc:                          # noqa: BLE001 - 驱动异常不拖垮首页
        return {"text": "读取失败（%s: %s）" % (type(exc).__name__, exc),
                "ok": False, "mode": ""}
    return {"text": info.get("text") or "-", "ok": bool(info.get("ok")),
            "mode": info.get("mode") or ""}


def collect(report, install_dir=None, teacher_scan=False, teacher_timeout=3.0,
            use_cache=True, ifaces=None, locate=None, broadcast=None):
    """按项跑一遍，每完成一项就 report(key, value, ms)。

    为什么逐项回调：首页有七八项，其中「教师机」要几秒。逐项填的话用户先看到本机
    信息，再看 OsEasy 版本……而不是盯着空表等最后一格。
    """
    located = {"dir": "", "source": ""}
    base = install_dir or OSPATHS.existing_install_dir() or \
        OSPATHS.default_install_dir()
    if not os.path.isdir(base):
        # 固定目录与注册表都没命中：按「服务 -> 进程 -> 未知」再找一次（1.43.1）
        finder = locate or LOCATE.locate
        try:
            located = finder() or {}
        except Exception:            # noqa: BLE001 - 定位失败只影响来源说明
            located = {"dir": "", "source": LOCATE.UNKNOWN}
        if located.get("dir") and os.path.isdir(located["dir"]):
            base = located["dir"]
    located_dir = located.get("dir") if os.path.isdir(located.get("dir") or "") else ""
    if not install_dir or located_dir:
        # 启动检测到的目录记进共享缓存，ffmpeg 查找等组件直接复用，不再各自扫描
        found = base if os.path.isdir(base) else ""
        source = located.get("source", "") if located_dir else ("候选目录" if found else "")
        OSPATHS.remember_install_dir(found, source)

    def one(key, fn, ttl=TTL_FAST):
        started = time.perf_counter()
        value = cache_get(key, ttl) if use_cache else None
        if value is None:
            value = fn()
            cache_put(key, value)
        try:
            report(key, value, (time.perf_counter() - started) * 1000.0)
        except Exception:            # noqa: BLE001 - 界面没了也不该中断采集
            pass
        return value

    jobs = [
        ("install", lambda: install_of(base, source=located.get("source", "")),
         TTL_FAST),
        # VOI 还原模式：驱动读不到就返回「未安装 VOI 客户端」，不抛异常（1.45.0）
        ("voi", voi_of, TTL_FAST),
        ("version", lambda: version_of(base), TTL_VERSION),
        ("mode", lambda: mode_of(base), TTL_FAST),
        ("channel", lambda: channel_of(base), TTL_FAST),
        ("device", lambda: device_of(ifaces=ifaces), TTL_FAST),
        ("disk", lambda: disk_of(base if os.path.isdir(base)
                                else os.path.abspath(os.sep)), TTL_FAST),
        ("services", services_of, TTL_FAST),
        ("processes", processes_of, TTL_FAST),
        ("toolkit", toolkit_of, TTL_FAST),
    ]
    if teacher_scan:
        # ttl=0：既然要求扫描就真扫，不能把 120 秒内的旧结果当成"刚扫完"
        jobs.append(("teachers", lambda: teachers_of(
            timeout=teacher_timeout,
            channel_mask=(cache_get("channel", TTL_FAST) or {}).get("mask")),
            0.0))
    # 并行采集：这些项互不依赖，其中好几项要起子进程（tasklist / sc query），
    # 串行最坏要等 9 个 8 秒超时。界面按 key 回填，不要求顺序（1.34.1）。
    with ThreadPoolExecutor(max_workers=COLLECT_WORKERS) as pool:
        futures = [pool.submit(one, key, fn, ttl) for key, fn, ttl in jobs]
        for future in futures:
            future.result()
    if not teacher_scan:
        cached = cache_get("teachers", TTL_TEACHER)
        if cached is not None:
            report("teachers", cached, 0.0)
        seen = cache_get("broadcast", TTL_TEACHER)
        if seen is not None:
            report("broadcast", seen, 0.0)
    else:
        # 广播检测要用刚扫到的教师机地址：放在教师机扫描之后顺序执行，仍在后台线程
        started = time.perf_counter()
        probe = broadcast or broadcast_of
        try:
            value = probe()
        except Exception as exc:     # noqa: BLE001 - 探测失败不该中断整页
            value = {"found": False, "group": "", "port": BROADCAST_PORT,
                     "bytes": 0, "text": "探测失败：%s" % exc}
        cache_put("broadcast", value)
        try:
            report("broadcast", value, (time.perf_counter() - started) * 1000.0)
        except Exception:            # noqa: BLE001
            pass
    return base


__all__ = ["ROLE_TEXT", "TTL_FAST", "TTL_VERSION", "TTL_TEACHER", "WATCH_PROCESSES",
           "cache_get", "cache_put", "cache_clear", "read_text", "install_of",
           "version_of", "mode_of", "channel_of", "services_of", "processes_of",
           "device_of", "disk_of", "toolkit_of", "teachers_of", "teachers_cached",
           "broadcast_of", "BROADCAST_PORT", "BROADCAST_TIMEOUT",
           "current_teacher", "teacher_ip", "current_local_ip", "TTL_DISPLAY",
           "collect", "refresh_teachers"]
