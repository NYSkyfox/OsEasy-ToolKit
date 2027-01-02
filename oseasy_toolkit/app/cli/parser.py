# -*- coding: utf-8 -*-
"""CLI 参数声明：build_parser 只做 argparse 装配，不含任何业务逻辑。"""
from __future__ import annotations

import argparse

from oseasy_toolkit.app.cli.agent import cmd_agent
from oseasy_toolkit.app.cli.arp import cmd_arp
from oseasy_toolkit.app.cli.common import cmd_gui, cmd_regress, cmd_selftest
from oseasy_toolkit.app.cli.net import cmd_liss, cmd_mmpc, cmd_scan
from oseasy_toolkit.app.cli.netcfg import cmd_netcfg
from oseasy_toolkit.app.cli.mount import cmd_mount
from oseasy_toolkit.app.cli.osconfig import cmd_osconfig
from oseasy_toolkit.app.cli.patch import cmd_patch
from oseasy_toolkit.app.cli.capture import cmd_capture
from oseasy_toolkit.app.cli.teacher9003 import cmd_student, cmd_teacher, cmd_zero
from oseasy_toolkit.app.cli.teacherfind import cmd_find_teacher
from oseasy_toolkit.app.cli.unlock import cmd_unlock
from oseasy_toolkit.app.cli.remote import cmd_remote_run


def _add_target_args(parser, default_port, default_timeout):
    """mmpc 与 liss 共用的目标参数（原先两处重复声明）。"""
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--targets", default="",
                        help="批量目标：逗号/分号/空格分隔，支持 10.0.0.5-20 或 10.0.0.5-10.0.0.9")
    parser.add_argument("--port", type=int, default=default_port)
    parser.add_argument("--json", default=None, help="字段 JSON，如 '{\"teaIp\":\"10.0.0.1\"}'")
    parser.add_argument("--timeout", type=float, default=default_timeout)


def build_parser():
    p = argparse.ArgumentParser(prog="oseasy", description="OsEasy-ToolKit CLI")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("selftest").set_defaults(func=cmd_selftest)
    sub.add_parser("gui").set_defaults(func=cmd_gui)

    t = sub.add_parser("teacher")
    t.add_argument("--listen", default="0.0.0.0:9003")
    t.add_argument("--handshake", action="store_true")
    t.add_argument("--teacher-ip")
    t.add_argument("--student-ip")
    t.add_argument("--student-name")
    t.add_argument("--controller-port", type=int, default=8040)
    t.add_argument("--policy", default="none", choices=["none", "clear", "default"])
    t.add_argument("--script")
    t.add_argument("--replay")
    t.add_argument("--heartbeat", type=float, default=5.0)
    t.add_argument("--duration", type=float, default=0)
    t.add_argument("--once", action="store_true")
    t.add_argument("--broadcast-channel", type=int, default=0,
                   help="7777 广播的频道号（1–30，0=不发）；报文里发的是掩码 2^n")
    t.add_argument("--broadcast-mask", type=int, default=None,
                   help="直接给掩码原值（4=频道2）；给了就忽略 --broadcast-channel")
    t.add_argument("--broadcast-interval", type=float, default=3.0)
    t.set_defaults(func=cmd_teacher)

    s = sub.add_parser("student")
    s.add_argument("--server", default="127.0.0.1:9003")
    s.add_argument("--ip")
    s.add_argument("--user")
    s.add_argument("--pc")
    s.add_argument("--mac")
    s.add_argument("--seat", type=int, default=10)
    s.add_argument("--heartbeat", type=float, default=0)
    s.add_argument("--jpeg", default=None)
    s.add_argument("--exec", action="store_true")
    s.add_argument("--exec-timeout", type=float, default=30)
    s.add_argument("--timeout", type=float, default=60)
    s.set_defaults(func=cmd_student)

    z = sub.add_parser("zero")
    z.add_argument("--listen", default="0.0.0.0:9003")
    z.add_argument("--teacher-ip", default=None)
    z.add_argument("--cmd", action="append", default=[])
    z.add_argument("--exfil", default="http", choices=["http", "smb", "none"])
    z.add_argument("--http-bind", default="0.0.0.0:8080")
    z.add_argument("--http-url")
    z.add_argument("--smb-share")
    z.add_argument("--policy", default="none", choices=["none", "clear", "default"])
    z.add_argument("--wait", type=float, default=120)
    z.add_argument("--linger", type=float, default=5)
    z.set_defaults(func=cmd_zero)

    m = sub.add_parser("mmpc")
    _add_target_args(m, 9030, 1.5)
    m.add_argument("--type", default=None)
    m.add_argument("--preset", default=None, help="执行预设组合（见 --list-presets）")
    m.add_argument("--workers", type=int, default=16,
                   help="批量并发目标数（同一目标内步骤仍按序）")
    m.add_argument("--list-presets", action="store_true")
    m.add_argument("--yes", action="store_true", help="预设风险为高/极高时确认已获授权")
    m.add_argument("--field", action="append", default=[], help="字段 name=value，可重复")
    m.add_argument("--reply", action="store_true")
    m.set_defaults(func=cmd_mmpc)

    r = sub.add_parser("mmpc-regress")
    r.add_argument("outdir", nargs="?", default=".")
    r.set_defaults(func=cmd_regress)

    ls = sub.add_parser("liss")
    _add_target_args(ls, 8045, 1.2)
    ls.add_argument("--type", default="check-liss-sdk")
    ls.add_argument("--probe", action="store_true")
    ls.add_argument("--outdir", default="probe8045_output")
    ls.add_argument("--workers", type=int, default=16,
                    help="批量并发目标数（界面远端批量会带这个参数）")
    ls.add_argument("--reply", action="store_true",
                    help="等回包（界面远端「等回复」会带这个参数）")
    ls.set_defaults(func=cmd_liss)

    # 二层：体检 / 扫网段 / 投毒 / 恢复 / netns 实验。
    # 刻意不给任何示例 IP：默认值对着不存在的地址发帧，报错会误导成「对方没响应」。
    a = sub.add_parser("arp", help="ARP 二层：体检 / 扫网段 / 投毒 / 恢复 / 实验")
    a_sub = a.add_subparsers(dest="action", required=True)

    arp_env = a_sub.add_parser("env", help="体检：后端、网卡、网关、内核转发")
    arp_env.set_defaults(func=cmd_arp)

    arp_scan = a_sub.add_parser("scan", help="主动扫描网段（发 ARP 请求，拿到 IP+MAC）")
    arp_scan.add_argument("--iface", default=None, help="网卡名（空=默认路由那块）")
    arp_scan.add_argument("--cidr", default="", help="网段如 192.168.1.0/24；空=本机网段")
    arp_scan.add_argument("--timeout", type=float, default=1.6, help="收回复的秒数")
    arp_scan.set_defaults(func=cmd_arp)

    arp_poison = a_sub.add_parser("poison", help="投毒（Ctrl-C 后默认自动恢复）")
    arp_poison.add_argument("--iface", default=None, help="网卡名（空=默认路由那块）")
    arp_poison.add_argument("--scene", default="gateway",
                            choices=["gateway", "both", "teacher", "custom", "mitm"],
                            help="gateway=断外网 both=上下行全断 teacher=只断教师机 "
                                 "custom=冒充任意IP mitm=中间人(仅Linux)")
    arp_poison.add_argument("--victim", required=True, help="受害机 IP，逗号分隔可多台")
    arp_poison.add_argument("--gateway", default="", help="网关 IP（空=从网卡取）")
    arp_poison.add_argument("--gateway-mac", default="", help="网关真实 MAC（双向需要）")
    arp_poison.add_argument("--teacher", default="", help="教师机 IP（scene=teacher）")
    arp_poison.add_argument("--teacher-mac", default="")
    arp_poison.add_argument("--spoof", default="", help="要冒充的 IP（scene=custom）")
    arp_poison.add_argument("--spoof-mac", default="", help="该 IP 的真实 MAC（恢复用）")
    arp_poison.add_argument("--interval", type=float, default=2.0, help="每轮间隔秒")
    arp_poison.add_argument("--count", type=int, default=0, help="帧数上限，0=一直发")
    arp_poison.add_argument("--dry-run", action="store_true", help="只打印帧，不发")
    arp_poison.add_argument("--no-restore", action="store_true", help="结束时不要自动恢复")
    arp_poison.add_argument("--yes", action="store_true", help="跳过交互确认")
    arp_poison.set_defaults(func=cmd_arp)

    arp_restore = a_sub.add_parser("restore", help="恢复：把正确的 MAC 发回去")
    arp_restore.add_argument("--victim", required=True, help="受害机 IP，逗号分隔")
    arp_restore.add_argument("--spoof", required=True, help="之前冒充的那个 IP")
    arp_restore.add_argument("--spoof-mac", default="",
                             help="该 IP 的真实 MAC（邻居表查不到时手填）")
    arp_restore.add_argument("--iface", default=None)
    arp_restore.add_argument("--repeat", type=int, default=3, help="每个方向发几遍")
    arp_restore.set_defaults(func=cmd_arp)

    arp_lab = a_sub.add_parser("lab", help="netns 链路复现实验")
    arp_lab.add_argument("--out", default="/tmp/arp_lab.json")
    arp_lab.add_argument("--keep", action="store_true", help="保留 netns 便于调试")
    arp_lab.set_defaults(func=cmd_arp)

    sc = sub.add_parser("scan")
    # 两者都省略 = 自动识别本机所在网段；同时给出会被 argparse 直接拒绝
    # （以前只是 help 里写着"互斥"，实际两个都传时按 cidr 生效并静默忽略 targets）。
    scope = sc.add_mutually_exclusive_group()
    scope.add_argument("--cidr", default="", help="网段，如 192.168.1.0/24；空=自动识别")
    scope.add_argument("--targets", default="",
                       help="显式目标（逗号/范围），与 --cidr 互斥")
    sc.add_argument("--mode", default="udp9030",
                    choices=["udp9030", "udp8045", "os-easy", "auto", "icmp", "arp"])
    sc.add_argument("--timeout", type=float, default=0.7)
    sc.add_argument("--workers", type=int, default=64)
    sc.add_argument("--mmpc-port", type=int, default=9030)
    sc.add_argument("--liss-port", type=int, default=8045)
    sc.add_argument("--teacher-port", type=int, default=9003)
    sc.add_argument("--os-easy-only", action="store_true")
    sc.add_argument("--print-hosts", action="store_true", help="每行一个 IP，便于管道")
    sc.add_argument("--json", default=None)
    sc.add_argument("--yes", action="store_true", help="跳过授权确认（脚本用）")
    sc.set_defaults(func=cmd_scan)

    ag = sub.add_parser("agent")
    ag.add_argument("--host", required=True, help="目标 IP（已获授权）")
    ag.add_argument("--bind", default="0.0.0.0")
    ag.add_argument("--local-ip", default=None, help="本机回连地址（多网卡时指定）")
    ag.add_argument("--no-auto-port", action="store_true", help="关闭自动端口")
    ag.add_argument("--http-port", type=int, default=8080)
    ag.add_argument("--rev-port", type=int, default=4444)
    ag.add_argument("--wait", type=int, default=120, help="等待反连秒数")
    ag.add_argument("--mode", default="powershell", choices=["powershell", "python"],
                    help="目标端脚本模式")
    ag.add_argument("--interp", default="auto", choices=["auto", "python", "py -3", "python3"],
                    help="python 模式下使用的解释器")
    ag.add_argument("--py-exe", dest="py_exe", default="",
                    metavar="PATH",
                    help="目标机 python 的绝对路径（SYSTEM 的 PATH 里通常没有 python）")
    ag.add_argument("--ps-fallback", dest="ps_fallback", action="store_true",
                    help="python 模式失败后回退 PowerShell（默认关：会引入 powershell 进程）")
    ag.add_argument("--probe", action="store_true",
                    help="只诊断目标机 python 环境：结果自动回传并判读，不投放 Agent")
    ag.add_argument("--probe-report", dest="probe_report", default="",
                    metavar="PATH", help="把诊断原始报告写到该文件（CI 留档用）")
    ag.add_argument("--probe-script", dest="probe_script", default="",
                    metavar="PATH",
                    help="只导出目标端探测脚本（占位 URL），供 CI 做 PowerShell 语法自检")
    ag.add_argument("--probe-require-ok", dest="probe_require_ok",
                    action="store_true",
                    help="判读结论不含 ok 时以退出码 3 结束（给 CI 断言用）")
    ag.add_argument("--info", action="store_true", help="打印目标身份信息")
    ag.add_argument("--exec", dest="exec_cmd", action="append", metavar="CMD")
    ag.add_argument("--ls", default=None, metavar="PATH")
    ag.add_argument("--get", nargs="+", metavar=("REMOTE", "LOCAL"))
    ag.add_argument("--put", nargs="+", metavar=("LOCAL", "REMOTE"))
    ag.add_argument("--shot", default=None, metavar="PNG")
    ag.add_argument("--yes", action="store_true", help="确认已获授权")
    ag.set_defaults(func=cmd_agent)

    pa = sub.add_parser("patch")
    pa.add_argument("--dir", default=".")
    # 所有操作互斥：否则同时给 --apply 与 --restore 时后者会被静默忽略
    op = pa.add_mutually_exclusive_group()
    op.add_argument("--list", action="store_true", help="列出可应用项与当前状态")
    op.add_argument("--verify", action="store_true", help="打印完整体检报告")
    op.add_argument("--apply", default=None, help="应用指定 key（逗号分隔）")
    op.add_argument("--apply-safe", action="store_true",
                    help="应用全部文件方案与扩展目标（不含需停服务的 MMPC 文件 patch）")
    op.add_argument("--restore", default=None, help="还原指定 key（逗号分隔）")
    op.add_argument("--backups", action="store_true", help="列出 .bak 备份")
    op.add_argument("--rollback-all", action="store_true", help="用全部 .bak 回滚")
    op.add_argument("--export", default=None, help="导出 JSON 报告，- 表示标准输出")
    op.add_argument("--mem", default=None, help="内存补丁：key 或编号（如 maxconnect / ⑥）")
    op.add_argument("--mem-restore", default=None, help="还原内存补丁：key 或编号")
    op.add_argument("--mmpc-file", action="store_true")
    op.add_argument("--fake-screen", default=None, help="假截图：BMP 路径")
    op.add_argument("--usb-unlock", action="store_true")
    op.add_argument("--net-unlock", action="store_true")
    op.add_argument("--crypto-read", action="store_true")
    op.add_argument("--crypto-set", default=None)
    op.add_argument("--broadcast", nargs=2, metavar=("IN", "OUT"))
    pa.add_argument("--scheme", default="E", choices=["B", "C", "E"])
    pa.add_argument("--conf", default="core.conf")
    pa.add_argument("--student-exe", default=None)
    pa.add_argument("--dry-run", action="store_true")
    pa.add_argument("--allow-unverified", action="store_true",
                    help="允许写入尚未通过真机验证的 payload（当前仅假截图），"
                         "会破坏学生端内存，只应在虚拟机里实验")
    pa.set_defaults(func=cmd_patch)

    # 实时抓包（取代原来的离线 pcap 解析：现场抓不到包，事后解析没意义）
    cp = sub.add_parser("capture")
    cp.add_argument("--mode", default="auto", choices=["auto", "raw", "listen"],
                    help="raw=Windows 管理员抓本机全部进出流量并写 pcap；"
                         "listen=免管理员只收广播/组播；auto=自动选")
    cp.add_argument("--ports", default="",
                    help="端口过滤，逗号或范围（如 7777,8040-8045）；空=端口表默认集合")
    cp.add_argument("--hosts", default="",
                    help="IP 过滤（任一端命中即抓）：10.13.0.66 / 10.13.0.0/24 / "
                         "10.13.0.5-20 / !10.13.0.1 排除；空=全部 IP")
    cp.add_argument("--join-groups", default="",
                    help="listen 模式要加入的组播组（如 229.9.1.200,229.229.1.1）；"
                         "空=按本机网段自动推导（229.9.<网段>.200 / 229.1.<网段>.200 / 229.229.<网段>.200）")
    cp.add_argument("--no-multicast", action="store_true",
                    help="listen 模式不加入任何组播组")
    cp.add_argument("--join-iface", default=None,
                    help="加入组播所用的本机 IP（多网卡时指定；默认自动）")
    cp.add_argument("--all", action="store_true", help="不过滤端口（raw 模式才有意义）")
    cp.add_argument("-o", "--out", default=None,
                    help="输出文件：raw 写 .pcap；listen 写 .log（无 IP 头，产不出合法 pcap）")
    cp.add_argument("-t", "--time", type=float, default=0,
                    help="抓包秒数，0=一直抓到 Ctrl-C（默认 0）")
    cp.add_argument("--ip", default=None, help="raw 模式绑定的本机 IP（默认自动识别）")
    cp.add_argument("--quiet", action="store_true", help="不逐包打印，只在结束时给统计")
    cp.add_argument("--list-ports", action="store_true", help="只打印端口表后退出")
    cp.add_argument("--no-upload", action="store_true",
                    help="显式声明不上传（不给 --upload-url 时本来也不上传）")
    cp.add_argument("--upload-url", default=None,
                    help="上传接收端，如 http://<host>:<port>/upload；不给则只保存到本地")
    cp.add_argument("--upload-name", default=None,
                    help="上传会话名（默认 <本机IP>_<时间>_<随机>，接收端按它写同一个日志）")
    cp.add_argument("--upload-interval", type=float, default=5.0,
                    help="攒批间隔秒数（默认 5；满 200 条也会立即发）")
    cp.set_defaults(func=cmd_capture)

    ft = sub.add_parser("find-teacher", help="从 7777 广播里取教师机 IP（全局能力）")
    ft.add_argument("--timeout", type=float, default=8.0, help="监听秒数（默认 8）")
    ft.add_argument("--port", type=int, default=7777, help="广播端口（默认 7777）")
    ft.add_argument("--channel", default="auto",
                    help="auto=读 core.conf 的频道；off=不过滤；也可直接给频道号（如 3）")
    ft.add_argument("--mask", type=int, default=None,
                    help="直接按掩码过滤（如 8 对应频道 3）；给了就忽略 --channel")
    ft.add_argument("--student-dir", default=None, help="学生端安装目录（找 skin/core.conf）")
    ft.add_argument("--allow-loopback", action="store_true",
                    help="也接受 127.0.0.1 的广播（本机自测用）")
    ft.add_argument("--json", action="store_true", help="输出 JSON")
    ft.set_defaults(func=cmd_find_teacher)

    nc = sub.add_parser("netcfg", help="改本机 IP（手动/自动）")
    nc.add_argument("--list", action="store_true", help="列出网卡")
    nc.add_argument("--show", metavar="ADAPTER", help="显示某网卡的当前配置")
    nc.add_argument("--adapter", default=None, help="要修改的网卡名")
    nc.add_argument("--set", dest="set_ip", metavar="IP", help="设成这个静态 IP")
    nc.add_argument("--seat", type=int, default=None,
                    help="按座位号算 IP（配合 --base，如 --seat 23 --base 192.168.1）")
    nc.add_argument("--base", default="192.168.1", help="座位号所在网段前三段")
    nc.add_argument("--mask", default=None, help="子网掩码（默认按 /24 推荐）")
    nc.add_argument("--prefix", type=int, default=None,
                    help="前缀长度，如 24（与 --mask 二者取一）")
    nc.add_argument("--gateway", default=None, help="默认网关（默认按惯例推荐）")
    nc.add_argument("--dns", default=None, help="DNS（逗号分隔；默认同网关）")
    nc.add_argument("--dhcp", action="store_true", help="恢复自动获取 (DHCP)")
    nc.add_argument("--dry-run", action="store_true", help="只预览命令，不执行")
    nc.add_argument("--yes", action="store_true", help="确认真正应用")
    nc.set_defaults(func=cmd_netcfg)

    oc = sub.add_parser("osconfig", help="读写 OsEasy 的 core.conf（远端配置落地端）")
    oc.add_argument("--dir", default="", help="安装目录（含 core.conf）；空=自动探测")
    oc.add_argument("--set", action="append", default=[], metavar="K=V",
                    help="要写入的键值，可重复：--set 频道=1")
    oc.add_argument("--teaside", action="store_true", help="同时写 TeaSide.ini")
    oc.add_argument("--dry-run", action="store_true", help="只报要改什么，不写盘")
    oc.add_argument("--json", action="store_true", help="追加一行 JSON 结果")
    oc.set_defaults(func=cmd_osconfig)

    mt = sub.add_parser("mount", help="挂载网络驱动器（管理共享；远端挂载落地端）")
    mt.add_argument("--method", default="admin_share",
                    choices=["admin_share", "smb_share", "webdav"])
    mt.add_argument("--target", default="", help="目标机地址，如 10.13.0.5")
    mt.add_argument("--drive", default="Z:", help="盘符，如 Z:")
    mt.add_argument("--target-drive", dest="target_drive", default="C:",
                    help="目标机盘符（C: 到 Z:，默认 C:）；管理员共享按它取 C$/D$…")
    mt.add_argument("--user", default="", help="用户名（可选）")
    mt.add_argument("--password", default="", help="口令（可选）")
    mt.add_argument("--unmount", action="store_true", help="卸载当前挂载")
    mt.add_argument("--json", action="store_true", help="追加一行 JSON 结果")
    mt.set_defaults(func=cmd_mount)

    ul = sub.add_parser("unlock", help="解锁：键盘/桌面/网络/USB/服务（只改运行时状态）")
    ul.add_argument("--list", action="store_true", help="列出全部解锁动作")
    ul.add_argument("--status", action="store_true", help="体检：每项当前是否可用（默认行为）")
    ul.add_argument("--run", default=None, metavar="WHAT",
                    help="要执行的动作：all（默认）/ input,net,usb,service / 具体 key")
    ul.add_argument("--dry-run", action="store_true", help="只打印将执行哪些动作")
    ul.add_argument("--stop-on-error", action="store_true", help="第一个失败就停")
    ul.add_argument("--json", action="store_true", help="输出 JSON")
    ul.set_defaults(func=cmd_unlock)

    rr = sub.add_parser("remote-run", help="在目标机上执行一条工具箱 CLI 任务（远端执行落地端）")
    rr.add_argument("task", help="任务 JSON 路径")
    rr.add_argument("--out", default=None, help="结果 JSON 路径（默认与任务同目录）")
    rr.set_defaults(func=cmd_remote_run)

    return p
