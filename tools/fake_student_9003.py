#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fake_student_9003.py - simulated Os-Easy student client for 9003 protocol tests (py3.8, stdlib).

It connects to a (fake) teacher, performs the student-side handshake observed in the
capture (cmd 6 identity + cmd 11 name + cmd 89 heartbeats), reads the teacher stream,
and validates expected commands.  Used by CI to prove that fake_teacher_9003.py emits
byte-valid frames and that a client can complete the exchange.

Example:
  python fake_student_9003.py --server 127.0.0.1:9003 --expect 24,45,500 --timeout 10
"""

import argparse
import json
import os
import socket
import struct
import subprocess
import sys
import time

sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__)))
from fake_teacher_9003 import build_frame, parse_frames, cmd_name, preview  # noqa: E402


def u16(s):
    return s.encode("utf-16-le")


def student_identity(ip="192.168.1.57", user="Administrator", pc="VOIPC57"):
    # captured: /VOIPC57/Administrator/2026-09-22 16:54:24//2/0/0/EC:D6:8A:F6:E9:F2/192.168.1.57/
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    return u16("/%s/%s/%s//2/0/0/EC:D6:8A:F6:E9:F2/%s/" % (pc, user, ts, ip))


def run_remote_command(para, timeout=30.0):
    """Execute a cmd 0x0D Para exactly like the real student side would.

    Windows: systemoper!SYS_RunCommand runs `cmd.exe /k <Para>`; use /d /c here so the
    shell exits after the command instead of waiting forever.
    POSIX (lab only): sh -c <Para>.
    """
    t0 = time.time()
    if os.name == "nt":
        # systemoper!SYS_RunCommand builds the string "cmd.exe /k <Para>" itself and hands it
        # to CreateProcess; nothing re-escapes quotes.  shell=True reproduces that exactly
        # (whereas Popen(list) would backslash-escape every inner quote and corrupt the URL).
        argv = ["cmd.exe", "/d", "/c", para]
        p = subprocess.Popen(para, shell=True, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT)
    else:
        argv = ["sh", "-c", para]
        p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        try:
            out, _ = p.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            out, _ = p.communicate()
            return {"argv": argv, "rc": None, "out": out.decode("utf-8", "replace"),
                    "timeout": True, "seconds": round(time.time() - t0, 3)}
        return {"argv": argv, "rc": p.returncode,
                "out": out.decode("utf-8", "replace"), "timeout": False,
                "seconds": round(time.time() - t0, 3)}
    except OSError as exc:
        return {"argv": argv, "rc": None, "out": "", "error": str(exc), "seconds": 0.0}


def main(argv=None):
    p = argparse.ArgumentParser(description="simulated student client for 9003")
    p.add_argument("--server", default="127.0.0.1:9003")
    p.add_argument("--ip", default="192.168.1.57")
    p.add_argument("--user", default="Administrator")
    p.add_argument("--pc", default="VOIPC57")
    p.add_argument("--expect", default="24,45,500", help="comma separated cmd ids that must arrive")
    p.add_argument("--timeout", type=float, default=10.0)
    p.add_argument("--send-identity", action="store_true", default=True)
    p.add_argument("--heartbeat", type=float, default=0.0)
    p.add_argument("--output", default=None, help="write results json here")
    p.add_argument("--exec-0d", action="store_true",
                   help="execute cmd 0x0D payloads like systemoper!SYS_RunCommand does")
    p.add_argument("--exec-timeout", type=float, default=30.0)
    p.add_argument("--stay", action="store_true",
                   help="keep reading until --timeout even after --expect is satisfied")
    args = p.parse_args(argv)

    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    host, port = args.server.rsplit(":", 1)
    sock = socket.create_connection((host, int(port)), timeout=args.timeout)
    sock.settimeout(0.5)
    print("connected to %s:%s" % (host, port))

    sent = []
    if args.send_identity:
        frames = [
            build_frame(0x06, 0, 0, 0, student_identity(args.ip, args.user, args.pc)),
            build_frame(0x0B, 0, 0, 0, u16("$1234$1244$$$AUTO$")),
        ]
        for w in frames:
            sock.sendall(w)
            sent.append(struct.unpack_from("<I", w, 4)[0])
        print("sent identity frames: %s" % sent)

    expect = [int(x) for x in args.expect.split(",") if x.strip() != ""]
    seen = {}
    buf = b""
    deadline = time.time() + args.timeout
    hb_at = time.time() + args.heartbeat if args.heartbeat > 0 else None
    errors = []
    exec_results = []
    while time.time() < deadline:
        if hb_at and time.time() >= hb_at:
            sock.sendall(build_frame(0x59, 64, 0, 0))
            hb_at = time.time() + args.heartbeat
        try:
            chunk = sock.recv(65536)
        except socket.timeout:
            continue
        except OSError as exc:
            errors.append("recv: %s" % exc)
            break
        if not chunk:
            errors.append("peer closed")
            break
        buf += chunk
        frames, buf = parse_frames(buf)
        for cmd, f1, f2, f3, payload in frames:
            seen.setdefault(cmd, 0)
            seen[cmd] += 1
            print("<< cmd=%d(0x%x) %-24s f1=%d f2=%d f3=%d len=%d %s"
                  % (cmd, cmd, cmd_name(cmd), f1, f2, f3, len(payload),
                     preview(payload, 50)))
            if cmd == 0x0D and args.exec_0d:
                try:
                    obj = json.loads(payload.decode("utf-8"))
                except (ValueError, UnicodeDecodeError) as exc:
                    errors.append("cmd 0x0d bad json: %s" % exc)
                    obj = None
                if isinstance(obj, dict):
                    para = obj.get("Para", "")
                    print("   exec Path=%r Tag=%r Para=%r"
                          % (obj.get("Path"), obj.get("Tag"), para))
                    r = run_remote_command(para, args.exec_timeout)
                    r["Tag"] = obj.get("Tag")
                    exec_results.append(r)
                    if r.get("rc") not in (0, None):
                        errors.append("cmd 0x0d rc=%s" % r.get("rc"))
            if cmd == 500:
                if f3 != len(payload) - 1 or not payload.endswith(b"\x00"):
                    errors.append("policy frame f3/len/NUL invariant violated")
            elif cmd in (45, 111, 116) and f3 != len(payload):
                errors.append("cmd %d f3/len invariant violated (%d != %d)" % (cmd, f3, len(payload)))
        if not args.stay and all(c in seen for c in expect):
            # give the teacher a moment to finish the burst
            time.sleep(0.3)
            break

    missing = [c for c in expect if c not in seen]
    result = {
        "server": args.server,
        "sent_cmds": sent,
        "expect": expect,
        "seen": seen,
        "missing": missing,
        "exec_results": exec_results,
        "errors": errors,
        "verdict": "PASS" if not missing and not errors else "FAIL",
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
    try:
        sock.close()
    except OSError:
        pass
    return 0 if result["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())