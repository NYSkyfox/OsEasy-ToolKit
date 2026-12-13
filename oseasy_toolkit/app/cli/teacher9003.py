# -*- coding: utf-8 -*-
"""CLI 9003 子命令：teacher（教师端服务）、student（学生端）、zero（零文件下发）。"""
from __future__ import annotations

from oseasy_toolkit.app.cli.shared import _log


def cmd_teacher(args):
    from oseasy_toolkit.core import channel as CHANNEL
    from oseasy_toolkit.core.protocol import frame_line
    from oseasy_toolkit.features.proto9003 import teacher as T

    def on_frame(direction, cmd, f1, f2, f3, payload, note=""):
        _log(frame_line(">>" if direction == "out" else "<<", cmd, f1, f2, f3, payload))

    # --broadcast-channel 是频道号，报文里要发掩码；显式给 --broadcast-mask 时以掩码为准
    mask = args.broadcast_mask
    if mask is None and args.broadcast_channel:
        mask = CHANNEL.mask_of(args.broadcast_channel)
    opts = T.TeacherOptions(
        listen=args.listen, handshake=args.handshake, teacher_ip=args.teacher_ip,
        student_ip=args.student_ip, student_name=args.student_name,
        controller_port=args.controller_port, policy=args.policy,
        script=args.script, replay=args.replay, heartbeat=args.heartbeat,
        duration=args.duration, once=args.once,
        broadcast_channel=mask or 0,
        broadcast_interval=args.broadcast_interval)
    srv = T.TeacherServer(opts, on_log=_log, on_frame=on_frame)
    srv.start()
    try:
        while srv.running:
            # 用 stop_evt 等待而不是 sleep 轮询：可被 Ctrl-C 与 stop() 立即唤醒
            srv.stop_evt.wait(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        srv.stop()
    return 0


def cmd_student(args):
    from oseasy_toolkit.core.protocol import frame_line
    from oseasy_toolkit.features.proto9003 import student as S

    def on_frame(direction, cmd, f1, f2, f3, payload, note=""):
        _log(frame_line("<<", cmd, f1, f2, f3, payload))

    opts = S.StudentOptions(server=args.server, ip=args.ip, user=args.user,
                            pc=args.pc, mac=args.mac, seat=args.seat,
                            heartbeat=args.heartbeat, jpeg_path=args.jpeg,
                            allow_exec=args.exec, exec_timeout=args.exec_timeout)
    client = S.StudentClient(opts, on_log=_log, on_frame=on_frame)
    client.start()
    try:
        import time
        time.sleep(args.timeout)
    finally:
        client.stop()
    return 0


def cmd_zero(args):
    from oseasy_toolkit.features.proto9003 import zero_file as Z

    opts = Z.ZeroFileOptions(listen=args.listen, teacher_ip=args.teacher_ip,
                             exfil=args.exfil, http_bind=args.http_bind,
                             http_url=args.http_url, smb_share=args.smb_share,
                             policy=args.policy, wait=args.wait, linger=args.linger)
    op = Z.ZeroFileOperator(opts, on_log=_log).start()
    try:
        if not op.server.clients:
            _log("等待学生连接 %ss …" % args.wait)
            op.wait_for_student(args.wait)
        if op.server.clients:
            op.send_commands(args.cmd)
        else:
            _log("没有学生连接", "err")
        if args.linger > 0:
            import time
            time.sleep(args.linger)
    finally:
        op.stop()
    return 0
