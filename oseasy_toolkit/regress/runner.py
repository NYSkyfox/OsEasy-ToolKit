# -*- coding: utf-8 -*-
"""回归编排：run_regress 主流程、报告写盘（regress.json / regress.txt）与退出码。

按固定阶段顺序向 MMPC（UDP 9030）逐条发报文，记录可观测副作用；判定逻辑在
cases，Win32 观测原语在 observers，本模块只负责"发什么、什么时候看、怎么报告"。
"""

import json
import os
import socket
import sys
import time

from oseasy_toolkit.core.limits import MMPC9030_MAX_PAYLOAD
from oseasy_toolkit.regress import cases
from oseasy_toolkit.regress.observers import (
    PROC_WATCH_SECONDS, _in_install, _set_install_dir, _set_log_sink,
    devicecontrol_alive, diff_listing, diff_procs, dir_listing, file_info,
    firewall_rule_count, install_file_info, local_time_tuple, log, mmpc_dir,
    multiclient_alive, notepad_alive, observe_marker, observe_marker_growth,
    observe_reg_broadcast, procs, read_tea_flag, restore_local_time,
    set_local_time, student_alive, wait_until, watch_proc)

PORT = 9030
#: 单包上限（唯一来源 core/limits.py；本名被 mmpc_regress 门面转出）
MAX_PAYLOAD = MMPC9030_MAX_PAYLOAD

# 各阶段等待时间（秒）：集中命名，避免散落的魔法数字
SEND_TIMEOUT = 2.0             # 单个 UDP 包的发送/回包超时下限
DEFAULT_WAIT = 1.8             # 无回包步骤的默认观测窗口（等系统反应）
NPD_WATCH_SECONDS = 3.0        # 等 DeviceControl 被拉起
MULTICLIENT_WATCH_SECONDS = 2.0
NOTEPAD_WATCH_SECONDS = 3.0
LISS_WATCH_SECONDS = 8.0       # 高频轮询捕获短命进程的时长
STUDENT_PERSIST_SECONDS = 8.0  # kill-student 后复查保持性的等待
DAEMON_WAIT = 10.0             # 看门狗 3s + Sleep(5s) 后重新拉起
UNINSTALL_WAIT = 3.0           # 删规则后等防火墙状态落定
TIME_TRIAL_WAIT = 1.2          # set-time 试点后等系统时间变化
TIME_APPLY_PAUSE = 0.4         # 试点内恢复时间后的稳定间隔
QUIT_SETTLE = 1.0              # quit 之后等待 io_context 停摆


# --------------------------------------------------------------------------- #
# 报告落盘与发送
# --------------------------------------------------------------------------- #
def write(outdir, name, data):
    path = os.path.join(outdir, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(data)
    return path


def payload(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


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
            rec["pass"] = cases.judge_expect(expect, rec)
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
    for label, obj, note in cases.READONLY_STEPS:
        run(label, obj, "127.0.0.1", want_reply=True,
            expect=cases.expect_reply, note=note)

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
        {"type": "start-lissNet", "ip": lan, "mac": cases.LISSNET_PROBE_MAC,
         "filepath": cases.LISSNET_PROBE_FILE}, "127.0.0.1", wait=0,
        observe=lambda: {
            "liss_proc_seen": watch_proc("lissnetinfo",
                                         seconds=LISS_WATCH_SECONDS),
            "liss_output": file_info(cases.LISSNET_PROBE_FILE),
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
        {"type": "multi-config", "exePath": cases.NOTEPAD_PATH},
        "127.0.0.1", wait=0,
        observe=lambda: {"notepad":
                         wait_until(notepad_alive, NOTEPAD_WATCH_SECONDS)},
        note="期望在活动控制台会话出现 notepad.exe（进程身份为 SYSTEM，需交互会话，仅记录）")

    # ---------------- 阶段 D：杀进程类 ----------------
    run("kill-deviceControl", {"type": "kill-deviceControl"}, "127.0.0.1", wait=0,
        observe=lambda: {"devicecontrol_alive":
                         not wait_until(devicecontrol_alive, PROC_WATCH_SECONDS)},
        expect=cases.expect_observed_true("devicecontrol_alive"),
        note="期望 DeviceControl 消失")

    run("quit-daemon", {"type": "quit-daemon"}, "127.0.0.1", wait=QUIT_SETTLE)
    run("kill-student", {"type": "kill-student"}, "127.0.0.1", wait=0,
        observe=lambda: {"student_alive":
                         not wait_until(student_alive, PROC_WATCH_SECONDS)},
        expect=cases.expect_observed_true("student_alive"),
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
        expect=cases.expect_observed_true("student_alive"),
        note="期望看门狗 3s + Sleep(5s) 后重新拉起 Student.exe")

    # ---------------- 阶段 F：配置 / 持久化 ----------------
    run("start-teacher", {"type": "start-teacher"}, "127.0.0.1", wait=0,
        observe=lambda: read_tea_flag(
            install_dir) if install_dir else {"skipped": True},
        expect=cases.expect_tea_flag,
        note="期望 Teacher.exe 出现且 TeaSide.ini Flag=1")

    run("regedit-broadcast", {"type": "regedit-broadcast", "broadcast": 1},
        "127.0.0.1", wait=0, observe=observe_reg_broadcast,
        expect=cases.expect_observed_value("value", 1),
        note="期望 HKLM\\SOFTWARE\\OCloud\\Broadcasting = 1")

    # ---------------- 阶段 G：改时间（多格式候选 + 记录并恢复） ----------------
    # 静态：FUN_0043ba00 用分隔符 "/" 把 time 切成 8 段数字
    #       （年/月/日/星期/时/分/秒/毫秒），其它格式会静默失败。
    t_before = local_time_tuple()
    epoch_before = time.mktime(t_before)
    target = time.localtime(epoch_before + 600)
    tgt_str = time.strftime("%Y-%m-%d %H:%M:%S", target)
    candidates = cases.set_time_candidates(target)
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
    marker = cases.MARKER_FILE
    cmd3 = "echo REGRESS_OK> %s & whoami>> %s & ver>> %s" % (marker, marker, marker)
    run("killallproc", {"type": "killallproc", "cmd3": cmd3}, "127.0.0.1", wait=0,
        observe=lambda: {"marker": observe_marker(marker),
                         "bat": install_file_info("kill3.bat"),
                         "bat1": install_file_info("kill1.bat")},
        expect=cases.expect_marker,
        note="期望 marker 生成且 whoami=nt authority\\system；Win10 上 kill1.bat 不应存在")

    # ---------------- 阶段 J：vdi（字段型） ----------------
    run("vdi", {"type": "vdi", "assist": "1", "desktop": "1"}, "127.0.0.1",
        wait=DEFAULT_WAIT,
        note="静态：读 assist/desktop，内部匹配 kvm 后调虚函数；通常无外部可观测")

    # ---------------- 阶段 K：LAN 路径抽测 ----------------
    run("desktop-type(via LAN)", {"type": "desktop-type"}, lan, want_reply=True,
        expect=cases.expect_reply,
        note="验证跨机可达（同机发往本机 LAN IP，等价外部来源）")
    marker_size = file_info(marker).get("size") or 0
    run("killallproc(via LAN)",
        {"type": "killallproc", "cmd3": "echo LAN_OK>> %s" % marker},
        lan, wait=0,
        observe=lambda: {"marker": observe_marker_growth(marker, marker_size)},
        expect=cases.expect_marker_growth(marker_size),
        note="验证 LAN 来源同样可执行 SYSTEM 命令（marker 应增长）")

    # ---------------- 阶段 K2：防火墙（放最后，避免影响 LAN 可达性测试） ----------------
    fw_before = firewall_rule_count()
    if fw_before.get("error"):
        log("WARN: 防火墙规则数不可用（%s），uninstall 判定按仅记录处理"
            % fw_before.get("error"))
    run("uninstall", {"type": "uninstall"}, "127.0.0.1", wait=UNINSTALL_WAIT,
        observe=lambda: {"before": fw_before, "after": firewall_rule_count()},
        expect=cases.expect_firewall_dropped,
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
        for name in cases.ARTIFACT_FILES:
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
