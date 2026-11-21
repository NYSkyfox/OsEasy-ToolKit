# -*- coding: utf-8 -*-
"""LissHelper UDP 8045：命令构造、收发、判定与实测探针。

职责
----
1. 记录 8045 的监听者（netstat + PID -> 进程名），以及 MMPC 拉起的学生端组件快照；
2. 依次发送 6 条已知命令，按协议规范断言回包（success/failed/无回包）；
3. start-lissNet 后观察是否新增 LISSNetInfoSniffer.exe；
4. 输出 results.json / summary.md（供 $GITHUB_STEP_SUMMARY），并打印矩阵。

协议依据：reports/behaviorcontrol/03_8045_PROTOCOL_SPEC.md

退出码：0 = 完成（含 BLOCKED）；1 = 监听存在但出现协议违约。

用法：
    python lisshelper8045_probe.py <输出目录> [--host 127.0.0.1] [--port 8045]
                                   [--timeout 1.0] [--no-start-lissnet]
"""

import concurrent.futures
import csv
import io
import json
import os
import re
import socket
import subprocess
import threading
import sys
import time

MAX_PAYLOAD = 1024

# Windows 控制台默认 cp1252，输出中文 verdict 会 UnicodeEncodeError
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001  (Python <3.7 或非 TextIOWrapper)
    pass
REPLY_TOKENS = ("success", "failed")

# 期望矩阵：reply = {"success","failed" 的子集} / None = 无回包
EXPECT = {
    "check-liss-sdk": {"replies": {"success", "failed"},
                       "note": "SDK 是否存在；本套件通常为 failed"},
    "can-broadcast": {"replies": {"success", "failed"},
                      "note": "无 SDK 时代码直接返回 success"},
    "support-use-device-control": {"replies": {"success", "failed"},
                                   "note": "无 SDK 时 fail-open success；有 SDK 时需 ret==0&&support!=0"},
    "stop-device-control": {"replies": {"success"},
                            "note": "恒 success（无 SDK 也 success）"},
    "send-broadcast-type": {"replies": None, "note": "无回包"},
    "start-lissNet": {"replies": None, "note": "无回包；可能拉起嗅探器进程"},
}

PROC_FILTER = re.compile(
    r"(MMPC|Student|StudentLogic|DeviceControl|LissHelper|LISSNetInfoSniffer|"
    r"MultiClient|Screen|Audio|Teacher|AntiHelper)", re.I)


# --------------------------------------------------------------------------- #
# 基础工具
# --------------------------------------------------------------------------- #
def log(msg):
    print(msg)
    sys.stdout.flush()


def write(path, text):
    with io.open(path, "w", encoding="utf-8", errors="replace") as fh:
        fh.write(text)


def run(cmd, timeout=20):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=timeout)
        return p.stdout.decode("utf-8", "replace")
    except Exception as exc:                               # noqa: BLE001
        return "ERR: %s" % exc


def ps_map():
    """PID -> 进程名（tasklist CSV）。"""
    out = run(["tasklist", "/FO", "CSV", "/NH"])
    mapping = {}
    for row in csv.reader(io.StringIO(out)):
        if len(row) >= 2:
            name = row[0].strip('"')
            try:
                mapping[int(row[1])] = name
            except ValueError:
                pass
    return mapping


def ps_filtered(mapping):
    return sorted("%s:%d" % (name, pid) for pid, name in mapping.items()
                  if PROC_FILTER.search(name))


def proc_names(mapping):
    return set(name.lower() for name in mapping.values())


def proc_set(mapping=None):
    mapping = mapping or ps_map()
    return set("%s:%d" % (n, p) for p, n in mapping.items()
               if PROC_FILTER.search(n))


def netstat_udp():
    """[(local_addr, port, pid)]，来自 netstat -ano -p UDP。"""
    out = run(["netstat", "-ano", "-p", "UDP"])
    rows = []
    for line in out.splitlines():
        m = re.match(r"\s*UDP\s+(\S+):(\d+)\s+\S+\s+(\d+)\s*$", line)
        if not m:
            continue
        try:
            rows.append((m.group(1), int(m.group(2)), int(m.group(3))))
        except ValueError:
            continue
    return rows


def listeners_on(port, ps=None):
    ps = ps or ps_map()
    return [{"addr": addr, "port": p, "pid": pid,
             "proc": ps.get(pid, "?")}
            for addr, p, pid in netstat_udp() if p == port]


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        return "127.0.0.1"


def mac_text():
    import uuid
    n = uuid.getnode()
    h = "%012x" % n
    return ":".join(h[i:i + 2] for i in range(0, 12, 2)).upper()


def send_cmd(host, port, obj, timeout, want_reply, drain=True, grace=0.05):
    data = json.dumps(obj, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    res = {"request": obj, "bytes": len(data), "sent": False,
           "replies": [], "latency_ms": None, "error": ""}
    if len(data) > MAX_PAYLOAD:
        res["error"] = "payload %d > %d" % (len(data), MAX_PAYLOAD)
        return res
    sock = None
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)
        t0 = time.time()
        sock.sendto(data, (host, port))
        res["sent"] = True
        wait = timeout if want_reply else min(0.35, timeout)
        deadline = time.time() + wait
        while True:
            remain = deadline - time.time()
            if remain <= 0:
                break
            if res["replies"] and not drain:
                remain = min(remain, grace)
                if remain <= 0.001:
                    break
            sock.settimeout(max(0.01, remain))
            try:
                blob, src = sock.recvfrom(4096)
            except socket.timeout:
                break
            except OSError as exc:
                res["error"] = "recv: %s" % exc
                break
            if res["latency_ms"] is None:
                res["latency_ms"] = round((time.time() - t0) * 1000.0, 3)
            res["replies"].append({
                "from": "%s:%d" % (src[0], src[1]),
                "from_port": src[1],
                "text": blob.decode("utf-8", "replace"),
                "hex": blob[:64].hex(),
                "port_ok": (src[1] == port),
            })
            if len(res["replies"]) >= 4:
                break
    except OSError as exc:
        res["error"] = "send: %s" % exc
    finally:
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass
    return res


# --------------------------------------------------------------------------- #
# 判定
# --------------------------------------------------------------------------- #
def judge(cmd, result):
    """返回 (verdict, ok)。verdict ∈ PASS/FAIL/NOTE。"""
    exp = EXPECT[cmd]
    want = exp["replies"]
    replies = result["replies"]
    if result["error"]:
        return "ERROR: %s" % result["error"], False
    if want is None:
        if replies:
            return "FAIL: 本应无回包，却收到 %r" % replies[0]["text"], False
        return "PASS: 无回包（预期）", True
    if not replies:
        return "FAIL: 无回包（应回 success/failed）", False
    if len(replies) > 1:
        return "FAIL: 收到多条回包 %d" % len(replies), False
    text = replies[0]["text"]
    if not replies[0]["port_ok"]:
        return "FAIL: 回包源端口 != 8045", False
    if text not in REPLY_TOKENS:
        return "FAIL: 非预期回包 %r" % text, False
    if text not in want:
        return "FAIL: 回包 %r 不在期望集 %s" % (text, sorted(want)), False
    return "PASS: %s" % text, True


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def main(argv):
    out_dir = argv[0] if argv else "probe8045_output"
    host = "127.0.0.1"
    port = 8045
    timeout = 1.0
    do_lissnet = True
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--host" and i + 1 < len(argv):
            host = argv[i + 1]; i += 1
        elif a == "--port" and i + 1 < len(argv):
            port = int(argv[i + 1]); i += 1
        elif a == "--timeout" and i + 1 < len(argv):
            timeout = float(argv[i + 1]); i += 1
        elif a == "--no-start-lissnet":
            do_lissnet = False
        i += 1

    os.makedirs(out_dir, exist_ok=True)
    log("== LissHelper UDP %d probe ==" % port)
    log("host=%s timeout=%.2fs out=%s" % (host, timeout, out_dir))

    ps0 = ps_map()
    procs0 = ps_filtered(ps0)
    listeners = listeners_on(port, ps0)
    log("8045 listeners: %s" % (listeners or "NONE"))
    log("processes: %d (filtered %d)" % (len(ps0), len(procs0)))

    summary = {
        "host": host, "port": port,
        "listeners": listeners,
        "procs_before": procs0,
        "status": "UNKNOWN",
        "results": [],
        "start_lissnet": None,
    }

    if not listeners:
        summary["status"] = "BLOCKED"
        write(os.path.join(out_dir, "results.json"),
              json.dumps(summary, indent=2, ensure_ascii=False))
        write(os.path.join(out_dir, "summary.md"),
              "# 8045 probe: BLOCKED\n\n无进程监听 UDP %d（LissHelper 未启动）。\n"
              % port)
        log("RESULT: BLOCKED (no listener)")
        return 0

    summary["status"] = "RUNNING"

    # ---- 发包 ---------------------------------------------------------- #
    # 给 LissHelper/其 SDK 初始化留出时间（消除启动竞态）
    settle = 2.0
    log("settle %.1fs before first probe" % settle)
    time.sleep(settle)

    lan = lan_ip()
    mac = mac_text()
    requests = []
    for cmd in EXPECT:
        req = {"type": cmd}
        if cmd == "support-use-device-control":
            req.update({"networktraffic": True, "network": True,
                        "device": True, "process": True})
        elif cmd == "stop-device-control":
            req.update({"stopnetworktraffic": True, "stopnetwork": True,
                        "stopdevice": True, "stopprocess": True})
        elif cmd == "send-broadcast-type":
            req.update({"broadcasttype": "closeall", "start": False})
        elif cmd == "start-lissNet":
            req.update({"ip": lan, "mac": mac, "filepath": ""})
        requests.append((cmd, req))

    violations = 0
    prev_procs = proc_set()
    for cmd, req in requests:
        if cmd == "start-lissNet" and not do_lissnet:
            continue
        want = EXPECT[cmd]["replies"] is not None
        log("")
        log(">>> %s %s" % (cmd, json.dumps(req, ensure_ascii=False)))
        res = send_cmd(host, port, req, timeout, want)
        verdict, ok = judge(cmd, res)
        if not ok:
            violations += 1
        log("    %s  (%d B, latency=%s)" % (verdict, res["bytes"],
                                            res["latency_ms"]))
        for rep in res["replies"]:
            log("    <- %s %r hex=%s port_ok=%s"
                % (rep["from"], rep["text"], rep["hex"], rep["port_ok"]))
        if res["error"]:
            log("    !! %s" % res["error"])
        ps_now = proc_set()
        new_after = sorted(ps_now - prev_procs)
        prev_procs = ps_now
        if new_after:
            log("    new procs after this cmd: %s" % new_after)
        summary["results"].append({
            "type": cmd, "request": req, "bytes": res["bytes"],
            "sent": res["sent"], "replies": res["replies"],
            "latency_ms": res["latency_ms"], "error": res["error"],
            "verdict": verdict, "ok": ok,
            "note": EXPECT[cmd]["note"],
            "new_procs_after": new_after,
        })
        time.sleep(0.15)

    # ---- 末尾重测 check-liss-sdk（判断是否启动竞态/状态变化） ---------- #
    log("")
    log(">>> re-check-liss-sdk (after all commands)")
    res = send_cmd(host, port, {"type": "check-liss-sdk"}, timeout, True)
    verdict, ok = judge("check-liss-sdk", res)
    if not ok:
        violations += 1
    log("    %s" % verdict)
    for rep in res["replies"]:
        log("    <- %s %r" % (rep["from"], rep["text"]))
    summary["recheck_check_liss_sdk"] = {
        "replies": res["replies"], "verdict": verdict, "ok": ok,
        "latency_ms": res["latency_ms"],
    }

    # ---- start-lissNet 副作用 ----------------------------------------- #
    ps1 = ps_map()
    procs1 = ps_filtered(ps1)
    new_procs = sorted(set(procs1) - set(procs0))
    summary["procs_after"] = procs1
    summary["new_procs"] = new_procs
    summary["start_lissnet"] = {
        "sniffer_before": [p for p in procs0 if "lissnetinfosniffer" in p.lower()],
        "sniffer_after": [p for p in procs1 if "lissnetinfosniffer" in p.lower()],
        "new_procs": new_procs,
    }
    log("")
    log("new processes after probe: %s" % (new_procs or "none"))
    log("sniffer after: %s" % (summary["start_lissnet"]["sniffer_after"] or "none"))

    summary["status"] = "PASS" if violations == 0 else "CONTRACT_VIOLATION"
    write(os.path.join(out_dir, "results.json"),
          json.dumps(summary, indent=2, ensure_ascii=False))

    # ---- Markdown 摘要 ------------------------------------------------- #
    lines = ["# 8045 实测探针结果", ""]
    lines.append("- 目标: `%s:%d`" % (host, port))
    lines.append("- 8045 监听: %s" % (
        ", ".join("%s pid=%d(%s)" % (l["addr"], l["pid"], l["proc"])
                  for l in listeners) or "NONE"))
    lines.append("- 学生端组件快照: `%s`" % ", ".join(procs0))
    lines.append("- 状态: **%s**（违约 %d）" % (summary["status"], violations))
    lines.append("")
    lines.append("| # | type | 请求字节 | 回包 | 时延(ms) | 判定 |")
    lines.append("|---|---|---|---|---|---|")
    for idx, r in enumerate(summary["results"], 1):
        reply = ", ".join("%r" % x["text"] for x in r["replies"]) or "—"
        lines.append("| %d | `%s` | %d | %s | %s | %s |"
                     % (idx, r["type"], r["bytes"], reply,
                        r["latency_ms"] if r["latency_ms"] is not None else "—",
                        r["verdict"]))
    lines.append("")
    rc = summary.get("recheck_check_liss_sdk") or {}
    lines.append("## 末尾重测 check-liss-sdk")
    lines.append("- 回包: `%s`" % (
        ", ".join("%r" % x["text"] for x in rc.get("replies", [])) or "无"))
    lines.append("")
    lines.append("## start-lissNet 副作用")
    lines.append("- 新增进程: `%s`" % (new_procs or "none"))
    lines.append("- 嗅探器: before=%s after=%s"
                 % (summary["start_lissnet"]["sniffer_before"] or "none",
                    summary["start_lissnet"]["sniffer_after"] or "none"))
    write(os.path.join(out_dir, "summary.md"), "\n".join(lines) + "\n")

    log("")
    log("RESULT: %s (violations=%d)" % (summary["status"], violations))
    return 0 if violations == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

# --------------------------------------------------------------------------
# 目录驱动的报文构造（GUI/CLI 共用）
# --------------------------------------------------------------------------
def build_payload(cmd, values):
    obj = {"type": cmd["type"]}
    for f in cmd["fields"]:
        name = f["name"]
        kind = f.get("kind", "str")
        raw = values.get(name, f.get("default"))
        if kind == "bool":
            obj[name] = bool(raw)
        else:
            obj[name] = "" if raw is None else str(raw)
    return obj


def serialize(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def payload_bytes(obj):
    return serialize(obj).encode("utf-8")


def check_payload(obj):
    data = payload_bytes(obj)
    if not data:
        return False, 0, "空报文"
    if len(data) > MAX_PAYLOAD:
        return False, len(data), "报文 %d 字节，超过上限 %d" % (len(data), MAX_PAYLOAD)
    return True, len(data), "ok"


def send_request(host, port, obj, timeout=1.0, want_reply=False):
    return send_cmd(host, port, obj, timeout, want_reply)


def probe(out_dir="probe8045_output", host="127.0.0.1", port=8045,
          timeout=1.0, do_lissnet=True, on_log=None):
    """库入口：等价于 probe 脚本主流程，返回退出码。"""
    argv = [out_dir, "--host", host, "--port", str(port), "--timeout", str(timeout)]
    if not do_lissnet:
        argv.append("--no-start-lissnet")
    return main(argv)


# 兼容别名：GUI/CLI 统一用 send_one
send_one = send_cmd


# ---------------------------------------------------------------------------
# 并发批量（只并发"主机之间"）
# ---------------------------------------------------------------------------
BATCH_WORKERS = 16


def send_many(targets, port, obj, timeout=1.0, want_reply=False,
              workers=BATCH_WORKERS, stop_event=None, on_result=None,
              on_progress=None, drain=True):
    """并发向多个目标发送同一报文；返回 [(host, result), ...]（保持输入顺序）。"""
    hosts = list(targets)
    total = len(hosts)
    if not total:
        return []
    want_workers = max(1, int(workers or 1))
    results = [None] * total
    done = {"n": 0}
    lock = threading.Lock()

    def work(index):
        if stop_event is not None and stop_event.is_set():
            return
        host = hosts[index]
        res = send_cmd(host, port, obj, timeout, want_reply, drain=drain)
        results[index] = (host, res)
        with lock:
            done["n"] += 1
            n = done["n"]
        if on_result is not None:
            try:
                on_result(host, res, index)
            except Exception:                                     # noqa: BLE001
                pass
        if on_progress is not None:
            try:
                on_progress(n, total)
            except Exception:                                     # noqa: BLE001
                pass

    if want_workers == 1 or total == 1:
        for i in range(total):
            work(i)
    else:
        with concurrent.futures.ThreadPoolExecutor(
                max_workers=min(want_workers, total)) as pool:
            list(pool.map(work, range(total)))
    return [r for r in results if r is not None]
