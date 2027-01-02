# -*- coding: utf-8 -*-
"""把被控机挂成本机网络驱动器：三种方案的定义、命令构造与错误翻译。

为什么把「方案」也放进 domain：三种做法的差别只是**连接方式**，用户看到的都是
「多一个盘符」。把方案表与 net use 命令拼装放在纯逻辑层，界面与 CLI 都只读这张表，
加第四种方案时不用改界面。

三种方案（按「被控机要不要动」排序，越靠前越安静）：

  1. admin_share  直接连 \\host\C$ / D$ …（管理员共享本来就存在，被控机零改动），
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
        "label": "管理员共享（C$ / D$ …）",
        "short": "直接连 \\host\C$（按目标盘）",
        "desc": "用 Windows 自带的管理员共享（随目标盘用 C$、D$ …），被控机零改动。"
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

#: 目标机盘符候选：C 到 Z（默认 C:）；管理员共享与远端根目录都按它取
TARGET_DRIVE_LETTERS = tuple("CDEFGHIJKLMNOPQRSTUVWXYZ")

#: 默认目标盘：老调用/老配置不写目标盘时仍按 C: 走
DEFAULT_TARGET_DRIVE = "C:"

#: 默认共享目录：方案 2 建共享、方案 3 的 DAV 根都从盘根开始
DEFAULT_SHARE_PATH = "C:" + BS

#: net use 的常见错误码 -> {原因, 下一步, 能否自动重试}。
#: 写「下一步该干什么」而不是复述错误：绝大多数失败是环境里的一条策略，用户不知道
#: 该去哪条策略上改。retry=True 的条目表示「断开旧会话后重试一次就能过」，
#: 由 platform/win/netuse.mount 自动做（Windows 一台目标机只认一个身份连接）。
ERRORS = (
    {"code": "1219",
     "human": "同一台目标机已有一条用别的账号建立的连接（Windows 一台机器只认一个身份）",
     "next": "断开那条旧连接再重连（挂载时会自动断开并重试一次）",
     "retry": True},
    {"code": "1326", "human": "用户名或口令不对",
     "next": "确认账号写法（本地账号不带前缀，域账号写 域\\账号）；Win10/11 默认"
             "禁用内置 Administrator，要用得先在目标机启用",
     "retry": False},
    {"code": "1327", "human": "这个账号不允许空口令经网络登录",
     "next": "给账号设口令，或把「帐户: 限制使用空密码的本地帐户只进行控制台登录」设为已禁用",
     "retry": False},
    {"code": "1331", "human": "该账号被禁用或已锁定",
     "next": "在目标机「本地用户和组」里启用/解锁", "retry": False},
    {"code": "1909", "human": "该账号已被锁定（多半是连续错口令）",
     "next": "等锁定计时结束，或换一个账号", "retry": False},
    {"code": "1385", "human": "该账号没有被授予「从网络访问这台计算机」的权限",
     "next": "目标机 secpol.msc → 本地策略 → 用户权限分配 → 从网络访问此计算机，"
             "把这个账号加进去；同时确认「拒绝从网络访问这台计算机」里没有它",
     "retry": False},
    {"code": "53", "human": "找不到网络路径：445 不通，或被目标机防火墙/安全软件挡住",
     "next": "确认目标机「文件和打印机共享」已开、445 未被拦；本页「诊断」会直接测端口",
     "retry": False},
    {"code": "67", "human": "共享名不存在：管理员共享（目标盘对应的 C$/D$ …）可能被策略删掉了",
     "next": "目标机执行 net share 看目标盘的管理员共享还在不在；没有就改用方案 2/3",
     "retry": False},
    {"code": "55", "human": "指定的共享名或设备名无效（共享可能已被删除）",
     "next": "重新建共享，或改用方案 1/3", "retry": False},
    {"code": "64", "human": "网络名不再可用（连接被目标机断开）",
     "next": "重试一次；仍然失败就检查目标机是否重启过、网线/无线是否掉过",
     "retry": True},
    {"code": "85", "human": "盘符已被占用",
     "next": "换一个盘符，或先卸载原有映射", "retry": False},
    {"code": "225", "human": "已存在同名映射",
     "next": "先卸载再挂载（会自动清一次）", "retry": True},
    {"code": "5", "human": "拒绝访问：凭据有效但权限不足",
     "next": "该账号要属于目标机的管理员组（连管理员共享需要管理员）", "retry": False},
    {"code": "1203", "human": "没有网络提供程序接受这个网络路径",
     "next": "目标地址写错了，或本机 Workstation 服务没运行", "retry": False},
    {"code": "2250", "human": "这个网络连接不存在",
     "next": "本机「Workstation」服务可能被禁用：services.msc 里启动它", "retry": False},
)

#: WebDAV 模式下同一个错误码含义不同，整条覆盖（原因 + 下一步都换掉）
WEBDAV_OVERRIDE = {
    "67": {"human": "找不到网络名：本机 WebClient 服务没起来/没注册，"
                    "或者 WebDAV 端点的根路径在目标机上打不开",
           "next": "先点「准备 WebClient」（需要管理员），再点「诊断」——它会分辨是"
                   "服务/策略问题还是根路径不可读",
           "retry": False},
    "59": {"human": "WebDAV 端点不可达：本机端点没起来，或端口被占用",
           "next": "重新挂载一次；仍然失败就换一个盘符再看「诊断」", "retry": False},
    "1202": {"human": "WebDAV 端点不可达", "next": "重新挂载一次，并看「诊断」里的端点自检",
             "retry": False},
    "1326": {"human": "WebDAV 端点拒绝了本机给的用户名/口令（本实现是随机生成的，"
                      "出现这条说明端点与 net use 之间对不上）",
             "next": "卸载后重新挂载，让两端用同一组随机凭据", "retry": True},
}

#: 兼容旧名字：老代码/文档按 (code, human) 读这张表
NET_ERRORS = tuple((one["code"], one["human"]) for one in ERRORS)
WEBDAV_ERRORS = tuple((one["code"], WEBDAV_OVERRIDE[one["code"]]["human"])
                      for one in ERRORS if one["code"] in WEBDAV_OVERRIDE)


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


def normal_target_drive(letter):
    """目标机盘符：把 c / D: / d:\\ 统一成 C: / D:；空值默认 C:；非法返回空串。"""
    text = (letter or "").strip().upper().rstrip("\\")
    if not text:
        return DEFAULT_TARGET_DRIVE
    if text.endswith(":"):
        text = text[:1]
    if len(text) != 1 or text not in TARGET_DRIVE_LETTERS:
        return ""
    return text + ":"


def drive_root(target_drive=DEFAULT_TARGET_DRIVE):
    """目标盘根路径：C: -> C:\\，D: -> D:\\；非法返回空串。"""
    letter = normal_target_drive(target_drive)
    return (letter + BS) if letter else ""


def admin_share_name(target_drive=DEFAULT_TARGET_DRIVE):
    """管理员共享名：C: -> C$，D: -> D$；非法返回空串。"""
    letter = normal_target_drive(target_drive)
    return (letter[:1] + "$") if letter else ""


def remote_root(target_drive=DEFAULT_TARGET_DRIVE, share_path=""):
    """远端根路径：目标盘根 + 可选的用户子目录。

    share_path 为空 -> 目标盘根（D:\\）；写相对子目录（data / data\\sub）->
    接到目标盘根下（D:\\data）；写完整盘符路径（E:\\data）-> 按用户写的原样用。
    这样默认根随目标盘变化，同时不会把用户手输的子目录丢掉。
    """
    letter = normal_target_drive(target_drive)
    if not letter:
        return ""
    raw = (share_path or "").strip()
    if not raw:
        return letter + BS
    if re.match(r"^[A-Za-z]:", raw):
        return raw.replace("/", BS)
    rel = raw.strip(BS + "/")
    if not rel:
        return letter + BS
    return letter + BS + rel.replace("/", BS)


def retarget_share_path(share_path, old_drive, new_drive):
    """切换目标盘时改写「共享目录」输入框，保留用户手输的子目录。

    * 空值 / 旧盘根（C:\\）-> 新盘根（D:\\）；
    * 相对子目录（data）-> 原样保留，由 remote_root 接到新目标盘下；
    * 旧盘符开头的完整路径（C:\\data）-> 只换盘符前缀（D:\\data）；
    * 其它盘符的完整路径（E:\\data）-> 原样保留，不替用户改盘。
    """
    raw = (share_path or "").strip()
    new_norm = normal_target_drive(new_drive)
    if not new_norm:
        return raw
    if not raw:
        return new_norm + BS
    old_norm = normal_target_drive(old_drive)
    if not re.match(r"^[A-Za-z]:", raw):
        return raw
    if old_norm and raw[:2].upper() == old_norm:
        return new_norm + raw[2:]
    return raw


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
                  webdav_password="", share="", webdav_path="/",
                  target_drive=DEFAULT_TARGET_DRIVE):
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
            remote = normal_target_drive(target_drive)
            if not remote:
                return [], "目标盘不合法（应为 C: 到 Z:）"
            share_name = (share or "").strip() or admin_share_name(remote)
            path = unc_path(target, share_name)
        else:
            if not (share or "").strip():
                return [], "临时共享名未就绪"
            path = unc_path(target, share)
        argv = ["use", letter, path]
        if password:
            argv.append(password)          # 官方语法：口令在前、/user: 在后
        if user:
            argv.append("/user:" + user)
        argv.append("/persistent:yes" if persistent else "/persistent:no")
        return argv, path
    if method_key == "webdav":
        if not normal_target_drive(target_drive):
            return [], "目标盘不合法（应为 C: 到 Z:）"
        port = int(webdav_port or 0)
        if port <= 0:
            return [], "WebDAV 端口未就绪"
        # Windows 的 WebDAV 重定向器不肯映射服务器根，默认给子目录 /dav/
        path = webdav_path or "/"
        if not path.startswith("/"):
            path = "/" + path
        url = "http://127.0.0.1:%d%s" % (port, path)
        argv = ["use", letter, url]
        if webdav_password:
            argv.append(webdav_password)   # 同上：口令在前、/user: 在后
        if webdav_user:
            argv.append("/user:" + webdav_user)
        argv.append("/persistent:no")
        return argv, url
    return [], "未知方案：%s" % (method_key,)


def build_smb_share_create(share, path="", target_drive=DEFAULT_TARGET_DRIVE):
    """在目标机建临时共享的命令（由 Agent 以 SYSTEM 执行 net.exe）。

    用 net.exe 而不是 PowerShell cmdlet：Python 模式下目标机的 PowerShell 可能被
    执行策略挡住，而 net share 在两种模式下都能用。
    """
    path = remote_root(target_drive, path)
    if not path:
        return ""
    return "net share %s=%s /grant:everyone,FULL" % (share, path)


#: 空口令网络登录策略（1327 的开关）：Lsa 下的 LimitBlankPasswordUse
LSA_POLICY_KEY = "SYSTEM" + BS + "CurrentControlSet" + BS + "Control" + BS + "Lsa"
BLANK_POLICY_VALUE = "LimitBlankPasswordUse"


def build_blank_password_policy(enable=True):
    """改「限制使用空密码的本地帐户只进行控制台登录」。

    1327 = 目标机账号没有口令，而 Windows 默认禁止空口令帐户做**网络**登录。
    对应注册表项就是 Lsa\LimitBlankPasswordUse：1=禁止（默认），0=允许。
    由 Agent（SYSTEM）执行，不需要另外的凭据。
    """
    return 'reg add "HKLM%s%s" /v %s /t REG_DWORD /d %d /f' % (
        BS, LSA_POLICY_KEY, BLANK_POLICY_VALUE, 0 if enable else 1)


def build_smb_share_delete(share):
    return "net share %s /delete" % share


def _hit(raw, code):
    """这段输出里是否提到了某个错误码（中文/英文两种写法）。"""
    return bool(re.search(r"(错误|error)\s*%s\b" % code, raw, re.I)
                or re.search(r"\b%s\b" % code, raw))


def classify(text, method_key=""):
    """把 net use 输出翻译成 {code, human, next, raw, retry}。

    原文一律留在 raw 里。只回人话的话，用户回头复述不出「原话是什么」，排查就断了
    —— 这条是被现实打过的：三种方案全失败，报错原文一句都没留下来。
    """
    raw = " ".join(str(text or "").split())
    if not raw:
        return {"code": "", "human": "命令没有任何输出（可能需要管理员权限）",
                "next": "以管理员身份运行工具箱后重试", "raw": "", "retry": False}
    for one in ERRORS:
        if not _hit(raw, one["code"]):
            continue
        hit = dict(one)
        if method_key == "webdav" and one["code"] in WEBDAV_OVERRIDE:
            hit.update(WEBDAV_OVERRIDE[one["code"]])
        hit["raw"] = raw[:240]
        return hit
    return {"code": "", "human": raw[:180], "next": "", "raw": raw[:240],
            "retry": False}


def render(verdict):
    """把 classify 的结果拼成一行给人看的说明（原因 + 下一步 + 原文）。"""
    parts = [verdict.get("human") or ""]
    if verdict.get("next"):
        parts.append("下一步：" + verdict["next"])
    if verdict.get("raw"):
        parts.append("原文：" + verdict["raw"])
    return "；".join(part for part in parts if part)


def explain_error(text, method_key=""):
    """兼容入口：一段 net use 输出 -> 一行说明（原因 + 下一步 + 原文）。"""
    return render(classify(text, method_key))


def _row_of(line):
    """从 net use 的一行里取出 (盘符, UNC)。

    真实输出带状态列（OK / 不可用 / Unavailable），行首不是盘符::

        OK           Z:        \\host\C$   Microsoft Windows Network
        状态         本地       远程           网络

    所以不能按「^盘符」匹配 —— 那样在真机上一行都匹配不到（老实现就是这个毛病，
    于是「打开」按钮永远说没挂载）。这里改成整行里找「X:  \\\\...」或裸 UNC。
    """
    hit = re.search(r"(?:^|\s)([A-Za-z]:)\s+(\\\\\S+)", line)
    if hit:
        return hit.group(1).upper(), hit.group(2)
    hit = re.search(r"(\\\\\S+)", line)
    return "", (hit.group(1) if hit else "")


def parse_sessions(text, host=""):
    """解析 net use 输出里的所有连接，含**没有盘符**的 \\host\IPC$ 会话。

    为什么需要：1219（一台机器只认一个身份）常常是某条无盘符的会话引起的，
    而 parse_net_use 只认「X:  \\...」这种带盘符的行，看不见它。
    """
    found = []
    want = (host or "").strip().lower()
    for line in (text or "").splitlines():
        _letter, remote = _row_of(line)
        if not remote:
            continue
        if want and want not in remote.lower():
            continue
        if remote not in found:
            found.append(remote)
    return found


def build_session_delete(host, share="IPC$"):
    """断开与目标机的一条会话：net use \\host\IPC$ /delete /y。"""
    path = unc_path(host, share)
    return ["use", path, "/delete", "/y"] if path else []


def build_share_probe(host, share="IPC$", user="", password=""):
    """只建会话、不占盘符的连接（体检用）：net use \\host\IPC$ [口令] [/user:x]。"""
    path = unc_path(host, share)
    if not path:
        return [], "目标机不合法"
    argv = ["use", path]
    if password:
        argv.append(password)
    if user:
        argv.append("/user:" + user)
    return argv, path


def parse_net_use(text):
    """解析 net use 输出，返回 [{"name": "Z:", "remote": "\\\\h\\C$", "ok": bool}]。

    只收**带盘符**的行；无盘符的 IPC$ 会话由 parse_sessions 收。
    """
    rows = []
    for line in (text or "").splitlines():
        letter, remote = _row_of(line)
        if not letter or not remote:
            continue
        low = line.lower()
        rows.append({"name": letter, "remote": remote,
                     "ok": "unavailable" not in low and "不可用" not in line
                           and "断开" not in line})
    return rows


def summary(method_key, target, drive):
    """挂载成功后给用户看的一句话（日志与状态栏共用）。"""
    one = method(method_key) or {}
    return "%s → %s（%s）" % (drive or "?", target or "?", one.get("label") or method_key)


__all__ = ["BS", "ERRORS", "METHODS", "METHOD_KEYS", "DRIVE_LETTERS", "NET_ERRORS",
           "WEBDAV_ERRORS", "WEBDAV_OVERRIDE", "method", "valid_host",
           "TARGET_DRIVE_LETTERS", "DEFAULT_TARGET_DRIVE", "DEFAULT_SHARE_PATH",
           "normal_drive", "normal_target_drive", "drive_root", "admin_share_name",
           "remote_root", "retarget_share_path", "free_letters", "unc_path",
           "share_name_for",
           "build_net_use", "build_smb_share_create", "build_smb_share_delete",
           "build_blank_password_policy", "LSA_POLICY_KEY", "BLANK_POLICY_VALUE",
           "build_session_delete", "build_share_probe", "classify", "render",
           "explain_error", "parse_net_use", "parse_sessions", "summary"]
