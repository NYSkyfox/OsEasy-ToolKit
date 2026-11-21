#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MMPC UDP 9030 全命令回归：19 条命令逐条发送并记录可观测副作用。

对一台装有 Os-Easy 的 Windows 机器上运行的 MMPC.exe（SYSTEM 服务）逐条发送
19 条已知报文，并记录可观测副作用，用于交叉验证静态逆向结论。

安全顺序：先只读/信息类 -> 再拉起类 -> 再杀进程类 -> 再配置/持久化类 ->
最后 quit（会让 9030 停摆）。set-time 会记录并**恢复**原时间。

实现已拆到 regress.observers（Win32 观测原语）/ regress.cases（步骤表与期望判定）/
regress.runner（编排与报告写盘）；本文件只是兼容门面，逐一 re-export 拆分前的
名字，「import mmpc_regress」「from ... import run_regress」等调用点不用改。

用法：python mmpc_regress.py <outdir>
  或：python -m oseasy_toolkit.regress.mmpc_regress <outdir>
"""

import os
import sys

# 直接当脚本运行时（python mmpc_regress.py <outdir>）把仓库根补进 sys.path，
# 否则下面的绝对 import 找不到 oseasy_toolkit 包；作为包模块导入时这段不执行。
if __package__ in (None, ""):
    _ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    if _ROOT not in sys.path:
        sys.path.insert(0, _ROOT)

# —— 观测原语与日志通道（regress/observers.py）——
from oseasy_toolkit.regress.observers import (FIREWALL_TIMEOUT, POLL_INTERVAL,
                                              PROC_WATCH_SECONDS,
                                              RESTORE_RETRIES,
                                              RESTORE_RETRY_PAUSE, _FW_RULE_HEAD,
                                              _PE32, _in_install, _kernel32,
                                              _proc_names, _psapi,
                                              _set_install_dir, _set_log_sink,
                                              devicecontrol_alive, diff_listing,
                                              diff_procs, dir_listing,
                                              file_info, firewall_rule_count,
                                              image_paths, install_file_info,
                                              local_time_tuple, log, mmpc_dir,
                                              multiclient_alive,
                                              notepad_alive, observe_marker,
                                              observe_marker_growth,
                                              observe_reg_broadcast, procs,
                                              read_tea_flag, reg_broadcast,
                                              restore_local_time,
                                              set_local_time, student_alive,
                                              wait_until, watch_proc)
# —— 步骤表与期望判定（regress/cases.py）——
from oseasy_toolkit.regress.cases import (ARTIFACT_FILES, LISSNET_PROBE_FILE,
                                          LISSNET_PROBE_MAC, MARKER_FILE,
                                          NOTEPAD_PATH, READONLY_STEPS,
                                          expect_firewall_dropped, expect_marker,
                                          expect_reply, expect_tea_flag,
                                          judge_expect, set_time_candidates)
# —— 编排、发送与报告写盘（regress/runner.py）——
from oseasy_toolkit.regress.runner import (DAEMON_WAIT, DEFAULT_WAIT,
                                           LISS_WATCH_SECONDS, MAX_PAYLOAD,
                                           MULTICLIENT_WATCH_SECONDS,
                                           NPD_WATCH_SECONDS,
                                           NOTEPAD_WATCH_SECONDS, PORT,
                                           QUIT_SETTLE, SEND_TIMEOUT,
                                           STUDENT_PERSIST_SECONDS,
                                           TIME_APPLY_PAUSE, TIME_TRIAL_WAIT,
                                           UNINSTALL_WAIT, payload,
                                           run_regress, send, write)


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
