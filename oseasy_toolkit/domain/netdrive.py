# -*- coding: utf-8 -*-
"""把被控机挂成本机网络驱动器：三种方案的定义、命令构造与错误翻译。

为什么把「方案」也放进 domain：三种做法的差别只是**连接方式**，用户看到的都是
「多一个盘符」。把方案表与 net use 命令拼装放在纯逻辑层，界面与 CLI 都只读这张表，
加第四种方案时不用改界面。

三种方案（按「被控机要不要动」排序，越靠前越安静）：

  1. admin_share  直接连 \\host\C$（管理员共享本来就存在，被控机零改动），
                  需要 445 可达 + 有管理员凭据，首选；
  2. smb_share    让 Agent（SYSTEM 权限）在被控机建一个临时共享，用完删掉，
                  被控机多一条共享记录，能静默建但会留痕；
  3. webdav       本机起一个 WebDAV 端点，内部转发到已有的反连 Agent 通道，
                  被控机完全不动、不开端口、不加账户，代价是实现复杂、吞吐较低。

本模块不碰网络、不跑命令，只产出 argv 与判断，便于在任何平台上单测。
"""
from __future__ import annotations

import ipaddress
import re

#: 方案表：界面按这个顺序渲染，key 是持久化/CLI 用的稳定标识
METHODS = (
    {
        "key": "admin_share",
        "label": "管理员共享（C$）",
        "short": "直接连 \\host\C$",
        "desc": "用 Windows 自带的管理员共享，被控机零改动。"
                "需要 445 端口可达，且本机有被控机的管理员账号口令。",
        "needs": ("445 端口", "管理员口令"),
        "touches_target": False,
    },
    {
        "key": "smb_share",
        "label": "临时 SMB 共享",
        "short": "让 Agent 在目标机建共享",
        "desc": "由 Agent（SYSTEM 权限）在被控机临时建一个共享，卸载时删除。"
                "仍然需要 445 与凭据，并会在目标机留下一条共享记录（可见、可审计）。",
        "needs": ("445 端口", "管理员口令", "Agent 在线"),
        "touches_target": True,
    },
    {
        "key": "webdav",
        "label": "WebDAV 代理",
        "short": "本机转发到反连通道",
        "desc": "在本机起一个 WebDAV 端点，所有请求经已有反连通道转给 Agent。"
                "被控机完全不动、不开端口、不加账户；需要本机 WebClient 服务，吞吐低于 SMB。",
        "needs": ("Agent 在线", "本机 WebClient 服务"),
        "touches_target": False,
    },
)

#: 方案键集合（校验用）
METHOD_KEYS = tuple(one["key"] for one in METHODS)

#: 反斜杠：用常量拼接而不用字面量，避免在多层转义里数错
BS = chr(92)

#: 盘符候选：从后往前，避开 A/B（软驱）
DRIVE_LETTERS = tuple("ZYXWVUTSRQPONMLKJIHGFED")

#: net use 的常见错误码 -> 人话。翻译成「下一步该干什么」，而不只是复述错误
NET_ERRORS = (
    ("1219", "已有同名连接用不同凭据打开：先卸载那个盘符，或换一个盘符"),
    ("1326", "用户名或口令不对（也可能目标机禁用了该账户）"),
    ("1327", "该账户不允许空口令登录"),
    ("1331", "该账户被禁用或已锁定"),
    ("1909", "该账户已被锁定，稍后再试或换账户"),
    ("53", "找不到网络路径：445 被防火墙/安全组挡住，或目标机的文件共享服务没开"),
    ("67", "共享名不存在：管理员共享可能被策略关闭（C$ 被删）"),
    ("55", "指定的共享名或设备名无效（多半是共享已被删除）"),
    ("64", "网络名不再可用（连接被目标机断开）"),
    ("85", "盘符已被占用：换一个或先卸载"),
    ("225", "已存在同名映射"),
    ("5", "拒绝访问：凭据有效但权限不足（需要管理员组）"),
)

#: WebDAV 模式下 net use 报的错更含糊，单独给几条（同一码含义不同）
WEBDAV_ERRORS = (
    ("67", "Windows 的 WebClient 服务没启动，或基本认证被禁用（BasicAuthLevel 太严）"),
    ("59", "WebDAV 端点不可达：本机服务没起来，或端口被占用"),
    ("1202", "WebDAV 端点不可达"),
)


def method(key):
    """按 key 取方案信息；未知返回 None。"""
    for one in METHODS:
        if one["key"] == key:
            return one
    return None


def valid_host(text):
    """目标机：IP 或主机名（不接受带反斜杠/端口/共享名的写法）。"""
    host = (text or "").strip()
    if not host or len(host) > 255:
        return False
    if any(ch in host for ch in "\\/:*?\"<>|"):
        return False
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        pass
    return bool(re.match(r"^[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?$", host))


def normal_drive(letter):
    """把 z / Z: / z:\ 统一成 Z:；非法返回空串。"""
    text = (letter or "").strip().upper().rstrip("\\")
    if text.endswith(":"):
        text = text[:1]
    if len(text) != 1 or text not in DRIVE_LETTERS:
        return ""
    return text + ":"


def free_letters(used=()):
    """未被占用的盘符（保持 DRIVE_LETTERS 顺序）。"""
    taken = set((one or "").strip().upper().rstrip("\\")[:1] for one in used)
    return [letter + ":" for letter in DRIVE_LETTERS if letter not in taken]


def unc_path(host, share):
    """\\host\\share 形式（两个反斜杠开头）。"""
    host = (host or "").strip().strip(BS)
    share = (share or "").strip().strip(BS)
    if not host or not share:
        return ""
    return BS * 2 + host + BS + share


def share_name_for(host):
    """方案 2 用的共享名：带主机末段，多台目标机并存时一眼认得出。"""
    host = (host or "").strip()
    tail = host.rsplit(".", 1)[-1] if host else "x"
    tail = re.sub(r"[^0-9A-Za-z]", "", tail) or "x"
    return ("OsEasyTmp_" + tail)[:32]


def build_net_use(method_key, target, drive, user="", password="",
                  persistent=False, webdav_port=0, webdav_user="",
                  webdav_password="", share=""):
    """构造 net use 的 argv（不含 net.exe 本身）。返回 (argv, 说明)。

    密码作为独立 argv 元素传入，**不要**拼成一条字符串交给 shell：口令里的
    & | ^ 会被 cmd.exe 解释，等于自己给自己开注入口。
    """
    letter = normal_drive(drive)
    if not letter:
        return [], "盘符不合法"
    if method_key in ("admin_share", "smb_share"):
        if not valid_host(target):
            return [], "目标机不是合法 IP / 主机名"
        if method_key == "admin_share":
            path = unc_path(target, "C$")
        else:
            if not (share or "").strip():
                return [], "临时共享名未就绪"
            path = unc_path(target, share)
        argv = ["use", letter, path]
        if user:
            argv.append("/user:" + user)
        if password:
            argv.append(password)
        argv.append("/persistent:yes" if persistent else "/persistent:no")
        return argv, path
    if method_key == "webdav":
        port = int(webdav_port or 0)
        if port <= 0:
            return [], "WebDAV 端口未就绪"
        url = "http://127.0.0.1:%d/" % port
        argv = ["use", letter, url]
        if webdav_user:
            argv.append("/user:" + webdav_user)
        if webdav_password:
            argv.append(webdav_password)
        argv.append("/persistent:no")
        return argv, url
    return [], "未知方案：%s" % (method_key,)


def build_smb_share_create(share, path="C:\\"):
    """在目标机建临时共享的命令（由 Agent 以 SYSTEM 执行 net.exe）。

    用 net.exe 而不是 PowerShell cmdlet：Python 模式下目标机的 PowerShell 可能被
    执行策略挡住，而 net share 在两种模式下都能用。
    """
    path = path or ("C:" + BS)
    return "net share %s=%s /grant:everyone,FULL" % (share, path)


def build_smb_share_delete(share):
    return "net share %s /delete" % share


def explain_error(text, method_key=""):
    """把 net use 的输出翻译成「下一步该干什么」。认不出就返回原文一行。"""
    raw = " ".join(str(text or "").split())
    table = WEBDAV_ERRORS if method_key == "webdav" else NET_ERRORS
    for code, human in table:
        if re.search(r"(错误|error)\s*%s\b" % code, raw, re.I) or \
                re.search(r"\b%s\b" % code, raw):
            return human
    if not raw:
        return "命令没有任何输出（可能需要管理员权限）"
    return raw[:180]


def parse_net_use(text):
    """解析 net use 输出，返回 [{"name": "Z:", "remote": "\\\\h\\C$", "ok": bool}]。"""
    rows = []
    for line in (text or "").splitlines():
        hit = re.match(r"^\s*([A-Za-z]:)\s+(\\\\\S+)", line)
        if hit:
            rows.append({"name": hit.group(1).upper(), "remote": hit.group(2).strip(),
                         "ok": "unavailable" not in line.lower()})
    return rows


def summary(method_key, target, drive):
    """挂载成功后给用户看的一句话（日志与状态栏共用）。"""
    one = method(method_key) or {}
    return "%s → %s（%s）" % (drive or "?", target or "?", one.get("label") or method_key)


__all__ = ["BS", "METHODS", "METHOD_KEYS", "DRIVE_LETTERS", "NET_ERRORS", "WEBDAV_ERRORS",
           "method", "valid_host", "normal_drive", "free_letters", "unc_path",
           "share_name_for", "build_net_use", "build_smb_share_create",
           "build_smb_share_delete", "explain_error", "parse_net_use", "summary"]

