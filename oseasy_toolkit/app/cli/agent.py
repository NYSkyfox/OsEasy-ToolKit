# -*- coding: utf-8 -*-
"""CLI Agent 子命令：投放 SYSTEM Agent 并执行一次性命令（脚本 HttpServer + 反连）。"""
from __future__ import annotations

import os

from oseasy_toolkit.app.cli.shared import _log, _write_bytes


def _cmd_probe(args, host, ip):
    """只做 python 环境诊断：目标机执行探测脚本 → 结果回传 → 本机判读。

    不投放 Agent，因此不需要目标机有 python；链路与投放相同（9030 + PowerShell）。
    退出码：0 = 收到报告；1 = 没收到；3 = 收到但结论不含 ok（配合 --probe-require-ok）。
    """
    from oseasy_toolkit.features.agent import probe as PR
    from oseasy_toolkit.features.udp import mmpc9030 as S

    pr = PR.PyProbe(bind=args.bind, timeout=args.wait, on_log=_log)
    try:
        ports = pr.start(ip)
        cmd3 = pr.cmd3(ip)
        _log("本机 %s；脚本端口 %d / 回传端口 %d"
             % (ip, ports["http"], ports["report"]))
        _log("诊断命令: %s" % cmd3)
        res = S.deploy_agent_cmd3(host, cmd3)
        _log("killallproc → %s sent=%s kind=%s err=%s"
             % (host, res.get("sent"), res.get("kind") or "-",
                res.get("error")))
        # 发送侧已判死（9030 没监听 / 目标不可达）：不再等回传
        blocker = S.deploy_blocker(host, res)
        if blocker:
            _log(blocker, "err")
            return 1
        if not pr.wait(args.wait):
            _log("未收到回传：%s" % pr.failure_hint(), "err")
            return 1
        report = pr.report or ""
        if getattr(args, "probe_report", ""):
            _write_bytes(args.probe_report, report.encode("utf-8"))
            _log("原始报告已写入 %s" % args.probe_report)
        findings = PR.interpret(report)
        for item in findings:
            _log("判读: %s" % item.get("title", ""),
                 "done" if item.get("code") == "ok" else "warn")
            if item.get("advice"):
                _log("      建议: %s" % item["advice"])
        _log("---- 原始报告 ----")
        for line in report.splitlines():
            print(line)
        codes = [f.get("code") for f in findings]
        if getattr(args, "probe_require_ok", False) and "ok" not in codes:
            _log("结论不含 ok（%s），按 --probe-require-ok 判定失败" % ",".join(codes), "err")
            return 3
        return 0
    finally:
        pr.stop()


def cmd_agent(args):
    """投放 SYSTEM Agent 并执行一次性命令（CLI 与 GUI 共用 features/agent/）。"""
    from oseasy_toolkit.core.protocol import local_ip
    from oseasy_toolkit.features import agent as A
    from oseasy_toolkit.features.udp import mmpc9030 as S

    if not args.yes:
        _log("投放 Agent 属高风险动作：确认目标已获授权后加 --yes 再执行", "err")
        return 2
    host = (args.host or "").strip()
    if not host:
        _log("缺少 --host", "err")
        return 2
    ip = args.local_ip or local_ip()
    if getattr(args, "probe_script", ""):
        # 只导出脚本供语法自检：URL 用占位端口，不影响脚本结构
        from oseasy_toolkit.features.agent import probe as PR
        text = PR.build_probe_script("http://127.0.0.1:1" + PR.REPORT_PATH)
        _write_bytes(args.probe_script, text)
        _log("已导出探测脚本 %s（%d 字节，纯 ASCII=%s）"
             % (args.probe_script, len(text), text.isascii()))
        return 0
    if getattr(args, "probe", False):
        return _cmd_probe(args, host, ip)
    auto = not args.no_auto_port
    sess = A.AgentSession(bind=args.bind,
                          http_port=0 if auto else args.http_port,
                          rev_port=0 if auto else args.rev_port,
                          accept_timeout=args.wait, on_log=_log,
                          mode=args.mode, interp=args.interp,
                          py_exe=getattr(args, "py_exe", ""),
                          ps_fallback=getattr(args, "ps_fallback", False))
    try:
        ports = sess.start(ip)
        _log("本机 %s；端口 脚本 %d / 反连 %d；模式 %s"
             % (ip, ports["http"], ports["rev"], args.mode))
        cmd3 = sess.cmd3(ip)
        _log("启动命令: %s" % cmd3)
        res = S.deploy_agent_cmd3(host, cmd3)
        _log("killallproc → %s sent=%s kind=%s err=%s"
             % (host, res.get("sent"), res.get("kind") or "-",
                res.get("error")))
        # 发送侧已判死（9030 没监听 / 目标不可达）：反连永远等不到，直接退出
        blocker = S.deploy_blocker(host, res)
        if blocker:
            _log(blocker, "err")
            return 1
        _log("等待 Agent 反连 %s:%d（最多 %ss）…" % (ip, ports["rev"], args.wait))
        if not sess.wait(args.wait):
            _log("等待失败: %s" % (sess.error or "未知原因"), "err")
            return 1
        agent = sess.agent or (sess.listener.agent if sess.listener else None)
        if agent is None:
            # 理论上不该发生；真发生了要给出可读信息而不是 AttributeError
            _log("反连信号已触发但拿不到 Agent 对象（内部状态异常）", "err")
            return 1
        _log("已连接: %s" % (agent.greeting or ""))
        if args.info or not any([args.exec_cmd, args.ls, args.get, args.put, args.shot]):
            _log("identity: %s" % " | ".join(agent.info()))
        for cmd in (args.exec_cmd or []):
            _log("$ %s" % cmd)
            print(agent.exec_cmd(cmd).rstrip())
        if args.ls:
            for entry in agent.ls(args.ls):
                _log("  %-40s %10s  %s"
                     % (entry["name"],
                        "-" if entry["dir"] else S.natural_size(entry["size"]),
                        S.ticks_to_str(entry["ticks"])))
        if args.get:
            remote, local = args.get
            local = local or os.path.basename(remote.replace("\\", "/"))
            n = agent.download(remote, local)
            _log("下载 %s → %s (%s)" % (remote, local, S.natural_size(n)))
        if args.put:
            local, remote = args.put
            remote = remote or os.path.basename(local)
            n = agent.put_file(local, remote)
            _log("上传 %s → %s (%s)" % (local, remote, S.natural_size(n)))
        if args.shot:
            data = agent.shot()
            _write_bytes(args.shot, data)
            _log("截图 %s (%s)" % (args.shot, S.natural_size(len(data))))
        return 0
    finally:
        sess.stop()
