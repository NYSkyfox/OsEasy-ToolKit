# -*- coding: utf-8 -*-
"""教师端功能区报文与外部组件启动器（纯标准库，便于单测）。

证据来源：MainLogic.dll 反编译伪代码与现场抓包报告。
- 屏幕广播/区域广播：cmd 0x1D；全屏/窗口 f1=0，区域 f1=3，开始 f2=1，停止 f1=1。
- 学生演示/遥控转播：cmd 0x13（Quit 分支 f1=1，f2=0/2）；停止 f1=1,f2=1。
- 击鼓传花/音乐：cmd 0x51（f1/f2 组合见 StartMusical @0x10074e00）。
- 电子抢答：cmd 0x52，JSON 键 Question/Answer/CurName/ElectronicAnswer。
- 远程关机/重启：cmd 0x28/0x29，f1=延迟秒，UTF-16LE JSON {text,second}。
- 电子白板 0x71；收取作业 0x61/0x67；下发作业通知 0x19；下发试卷通知 0x68；
  在线考试控制 0x32/0x33/0x34/0x35；固定位置 0x6F；遥控监看 0x7B。
"""
from __future__ import annotations

import json
import os
import socket
import struct
import subprocess

from oseasy_toolkit.core import ospaths as OSPATHS
from oseasy_toolkit.core import protocol as P

#: 官方广播码表（MainLogic!MMPCSendBroadcastType）
BROADCAST_CODES = {
    "pmgb-full": (0, 6), "pmgb-window": (2, 8), "pmgb-rect": (1, 7),
    "yygb": (3, 9), "xsys": (4, 10), "hpsj": (5, 11), "closeall": (12, 12),
}

#: 官方固定端口（skin/core.conf 出厂值）
MULTICAST_PORT = 7778
SCREEN_VERITY_PORT = 7788
STUDENT_DEMO_PORT = 9201
STUDENT_DEMO_VERITY_PORT = 9202


def broadcast_group(local_ip=None):
    """按官方 229.1.<子网>.<主机> 规则生成屏幕广播组播组。"""
    ip = (local_ip or P.local_ip() or "").strip()
    parts = ip.split(".")
    if len(parts) == 4:
        try:
            return "229.1.%d.%d" % (int(parts[2]) & 0xFF, int(parts[3]) & 0xFF)
        except ValueError:
            pass
    return "229.1.0.1"


def screen_broadcast_payload(group="229.1.0.1", port=MULTICAST_PORT,
                             encoder="h264", verity_port=SCREEN_VERITY_PORT):
    """0x1D 广播帧负载：/<组播组>/<端口>/<编码器>/<校验端口>（ASCII）。"""
    return ("/%s/%d/%s/%d" % (group, int(port), encoder, int(verity_port))).encode("ascii")


def screen_sender_config(remote="229.1.0.1", port=MULTICAST_PORT,
                         local="0.0.0.0", encoder="h264",
                         data_source="display", transfer_type="multicast",
                         verity_port=SCREEN_VERITY_PORT, quality=1, mouse=1,
                         outer_port=0, host="", waitseconds=80, extend_string="",
                         left=0, top=0, width=1920, height=1080):
    """按官方 FUN_10073280 的 17 个键构造 ScreenSender.exe 启动参数。"""
    return {
        "remote": remote, "port": int(port), "local": local,
        "encoderType": encoder, "dataSource": data_source,
        "transferType": transfer_type, "verfityPort": int(verity_port),
        "quality": int(quality), "mouse": int(mouse),
        "outer_port": int(outer_port), "host": host,
        "waitseconds": int(waitseconds), "extendString": extend_string,
        "left": int(left), "top": int(top),
        "width": int(width), "height": int(height),
    }


def screen_sender_json(config):
    """官方参数是紧凑 JSON（jsoncpp 默认无空格），整段作为一个命令行参数。"""
    return json.dumps(config, ensure_ascii=False, separators=(",", ":"))


def find_component(name, install_dir=None, isfile=None):
    """在安装目录 / 当前目录 / OSEASY_COMPONENT_DIR 中查找外部 exe。"""
    probe = os.path.isfile if isfile is None else isfile
    dirs = []
    if install_dir:
        dirs.append(install_dir)
    else:
        dirs.append(OSPATHS.cached_install_dir())
    env_dir = os.environ.get("OSEASY_COMPONENT_DIR", "")
    if env_dir:
        dirs.append(env_dir)
    dirs.append(os.getcwd())
    seen = set()
    for base in dirs:
        base = (base or "").rstrip("/\\")
        if not base or base in seen:
            continue
        seen.add(base)
        for candidate in (os.path.join(base, name),
                          os.path.join(base, "skin", name)):
            if probe(candidate):
                return candidate
    return ""


def launch_screen_sender(config, popen=None, finder=None, cwd=None):
    """拉起 ScreenSender.exe；返回 (Popen|None, 错误说明)。"""
    exe = (finder or find_component)("ScreenSender.exe")
    if not exe:
        return None, "未找到 ScreenSender.exe（请放到安装目录或设置 OSEASY_COMPONENT_DIR）"
    runner = subprocess.Popen if popen is None else popen
    args = [exe, screen_sender_json(config)]
    try:
        proc = runner(args, cwd=cwd or os.path.dirname(exe))
    except Exception as exc:  # noqa: BLE001
        return None, "启动 ScreenSender.exe 失败: %s" % exc
    return proc, ""


def stop_process(proc):
    """结束由本页拉起的子进程（容错，不抛异常）。"""
    if proc is None:
        return False
    try:
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=1.0)
            except Exception:
                proc.kill()
        return True
    except Exception:  # noqa: BLE001
        return False


def screen_broadcast_frame(mode="full", start=True, group="229.1.0.1",
                           port=MULTICAST_PORT, encoder="h264",
                           verity_port=SCREEN_VERITY_PORT):
    """返回 (cmd, f1, f2, f3, payload)：0x1D 全屏/窗口/区域开始与停止。"""
    if not start:
        return (0x1D, 1, 0, 0, b"")
    f1 = 3 if mode == "rect" else 0
    payload = screen_broadcast_payload(group, port, encoder, verity_port)
    return (0x1D, f1, 1, 0, payload)


def student_demo_frame(kind="xsys", start=True):
    """学生演示/遥控转播：0x13 f1=1 f2=0/2；停止 f1=1 f2=1。"""
    if not start:
        return (0x13, 1, 1, 0, b"")
    f2 = 2 if kind == "ykzb" else 0
    return (0x13, 1, f2, 0, b"")


def remote_watch_frame(start=True):
    """遥控监看 0x7B：f1=1 开始 / 2 停止（RemoteWatch 导出）。"""
    return (0x7B, 1 if start else 2, 0, 0, b"")


def drum_frame(start=True):
    """击鼓传花：StartMusical("")=0x51/f1=1/f2=1；("close")=f2=0。"""
    return (0x51, 1, 1 if start else 0, 0, b"")


def music_frame(path=None):
    """音乐播放：有路径发 0x51/f1=0/f2=0 + UTF-16LE "/路径/"；停止 f1=1/f2=0。"""
    if not path:
        return (0x51, 1, 0, 0, b"")
    payload = P.utf16("/%s/" % path)
    return (0x51, 0, 0, 0, payload)


#: 电子抢答状态（StartElectronicAnswer @0x10074240）
ANSWER_STATES = {
    "start": "ElectronicAnswer-Begin",
    "stop": "ElectronicAnswer-Close",
    "yes": "Answer-Yes",
    "no": "Answer-No",
    "selected": "ElectronicAnswer-Selected",
    "not_selected": "ElectronicAnswer-NotSelected",
    "reload": "ElectronicAnswer-ReLoad-Begin",
    "publish": "ElectronicAnswer-Publish-Answer",
}


def electronic_answer_payload(action="start", question="", answer="",
                              cur_name=""):
    """0x52 JSON 载荷：Question/Answer/CurName/ElectronicAnswer（UTF-8）。"""
    state = ANSWER_STATES.get(action, action)
    obj = {"Question": question or "", "Answer": answer or "",
           "CurName": cur_name or "", "ElectronicAnswer": state}
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def electronic_answer_frame(action="start", question="", answer="",
                            cur_name=""):
    payload = electronic_answer_payload(action, question, answer, cur_name)
    return (0x52, 1, 1, len(payload), payload)


def call_sign_payload(student):
    """点名 0x0B 的 / 分隔 UTF-16LE 学生信息（按 FUN_10077700 字段顺序）。"""
    info = student or {}
    fields = [
        info.get("pc") or info.get("name") or "",
        info.get("user") or "",
        info.get("seat") or "",
        info.get("time") or "",
        info.get("mac") or "",
        info.get("ip") or "",
        info.get("class") or "",
        "1" if info.get("shownum", True) else "0",
        "1" if info.get("autosign", False) else "0",
    ]
    text = "/" + "/".join(str(x).strip("/") for x in fields) + "/"
    return P.utf16(text)


def call_sign_frame(student):
    return (0x0B, 1, 0, 0, call_sign_payload(student))


def fixed_position_payload(student, shownum=True, autosign=False):
    """固定位置上机 0x6F：JSON 键与 SendFixedPosition @0x1006c300 一致。"""
    info = student or {}
    obj = {
        "autosign": bool(autosign), "ip": info.get("ip") or "",
        "mac": info.get("mac") or "", "name": info.get("user") or "",
        "pcname": info.get("pc") or "", "shownum": bool(shownum),
        "stunum": str(info.get("seat") or ""),
    }
    return P.json_text(obj, trailing_newline=False).encode("utf-8")


def fixed_position_frame(student, shownum=True, autosign=False):
    return (0x6F, 0, 0, 0, fixed_position_payload(student, shownum, autosign))


def remote_power_frame(kind="shutdown", text="", second=0):
    """远程关机/重启：0x28/0x29，f1=延迟秒，UTF-16LE JSON {text,second}。"""
    cmd = 0x29 if kind == "restart" else 0x28
    seconds = max(0, int(second or 0))
    obj = {"text": text or "", "second": seconds}
    payload = P.utf16(P.json_text(obj, trailing_newline=False))
    return (cmd, seconds, 0, 0, payload)


def whiteboard_frame(enable=True):
    """电子白板：SwitchOnWhiteboard @0x10076ac0，0x71 f1=1 开 / 0 关。"""
    return (0x71, 1 if enable else 0, 0, 0, b"")


def collect_homework_frame(auto_path=None):
    """收取作业：0x61 接受提交；一键收取 0x67 附带 UTF-16LE 路径。"""
    if auto_path:
        return (0x67, 0, 0, 0, P.utf16(auto_path))
    return (0x61, 0, 0, 0, b"")


def homework_notify_frame():
    """下发作业通知：Quit 的 wjcs 分支发 0x19 f1=1。"""
    return (0x19, 1, 0, 0, b"")


def exam_file_notify_frame():
    """下发试卷通知：Quit 的 xfsj 分支发 0x68 f1=1。"""
    return (0x68, 1, 0, 0, b"")


def exam_control_frame(action="start"):
    """在线考试控制：0x32 开始 / 0x33 暂停 / 0x34 继续 / 0x35 结束。"""
    cmd = {"start": 0x32, "pause": 0x33, "continue": 0x34,
           "end": 0x35}.get(action, 0x35)
    return (cmd, 0, 0, 0, b"")


def wake_on_lan_packet(mac):
    """Wake-on-LAN 魔术包：6×0xFF + MAC×16。"""
    raw = "".join(ch for ch in str(mac or "") if ch in "0123456789abcdefABCDEF")
    if len(raw) != 12:
        raise ValueError("MAC 地址无效: %r" % (mac,))
    data = bytes.fromhex(raw)
    return b"\xff" * 6 + data * 16


def send_wake_on_lan(mac, broadcast="255.255.255.255", port=9, sock=None):
    """发送 WOL 魔术包（UDP 广播）；返回字节数。"""
    packet = wake_on_lan_packet(mac)
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM) if sock is None else sock
    own = sock is None
    try:
        udp.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        return udp.sendto(packet, (broadcast, int(port)))
    finally:
        if own:
            udp.close()


__all__ = [
    "BROADCAST_CODES", "MULTICAST_PORT", "SCREEN_VERITY_PORT",
    "STUDENT_DEMO_PORT", "STUDENT_DEMO_VERITY_PORT", "ANSWER_STATES",
    "broadcast_group", "screen_broadcast_payload", "screen_sender_config",
    "screen_sender_json", "find_component", "launch_screen_sender",
    "stop_process", "screen_broadcast_frame", "student_demo_frame",
    "remote_watch_frame", "drum_frame", "music_frame",
    "electronic_answer_payload", "electronic_answer_frame",
    "call_sign_payload", "call_sign_frame", "fixed_position_payload",
    "fixed_position_frame", "remote_power_frame", "whiteboard_frame",
    "collect_homework_frame", "homework_notify_frame",
    "exam_file_notify_frame", "exam_control_frame", "wake_on_lan_packet",
    "send_wake_on_lan"
]
