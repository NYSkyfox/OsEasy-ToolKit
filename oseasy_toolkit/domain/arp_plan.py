# -*- coding: utf-8 -*-
"""ARP 场景 → 投毒计划（纯逻辑：无 IO、无平台依赖、无 socket）。

为什么单独放一层：界面只该负责"问用户要什么"；"往哪个方向发什么帧、缺哪些信息、
恢复时还要知道什么"必须能在没有 root、没有网卡、甚至不在目标系统上的机器里被断言。
所以这里只做数据变换，界面、CLI、测试三方共用同一份判断，避免三处各写一套。

三个概念：

* **scenario**：用户想达到的效果（断外网 / 断教师机 / 双向 / 自定 / 中间人）。
* **direction**：一个具体的投毒方向 —— 对谁（victim）说、某个 IP（spoof）在本机 MAC 上。
  双向场景就是两个相反的方向，恢复也必须两个方向都恢复，少一个就只通一半。
* **real_mac**：该 IP 的**真实** MAC。恢复要用它；取不到就只能等对端缓存过期，
  所以计划里必须提前把这件事说清楚，而不是等用户点"恢复"时才报错。
"""
from __future__ import annotations

import re
from collections import namedtuple

#: MAC 的两种常见写法（aa:bb:.. / aa-bb-..），中间允许混用
MAC_RE = re.compile(r"^[0-9A-Fa-f]{2}(?:[:-][0-9A-Fa-f]{2}){5}$")

#: IP 只做"四段十进制"的形状校验；合法性交给调用方用真实网卡信息核对
IP_RE = re.compile(r"^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$")

#: 五个方向里的角色名（出现在 plan["dirs"][i]["role"]，界面据此配色/排序）
ROLE_FORWARD = "forward"   # 受害机 → 被冒充的 IP（下行流量被吞）
ROLE_REVERSE = "reverse"   # 网关 → 受害机（上行回程被吞，双向才有）

Scenario = namedtuple("Scenario", "key label one_line needs danger")

#: 场景表。needs 决定界面显示哪些输入行 —— 不相关的行不该出现，
#: 否则用户会填一堆"填了也没用"的字段，然后不知道哪个才是关键。
SCENARIOS = (
    Scenario("gateway", "只让它断外网",
             "冒充网关：出网全断，同网段仍通",
             ("victim", "gateway"), 2),
    Scenario("both", "上下行都断（更彻底）",
             "再反向冒充：上下行都断",
             ("victim", "gateway"), 3),
    Scenario("teacher", "只让它连不上教师机",
             "冒充教师机：只断教学系统",
             ("victim", "teacher"), 1),
    Scenario("custom", "冒充任意 IP",
             "自定要拦截哪个地址",
             ("victim", "custom"), 1),
    Scenario("mitm", "中间人（仅 Linux）",
             "加内核转发：流量经本机（仅 Linux）",
             ("victim", "gateway"), 3),
)

_BY_KEY = dict((item.key, item) for item in SCENARIOS)

#: 危险度（界面拿来上色/决定确认文案的强度）
DANGER_TEXT = {0: "无", 1: "轻微", 2: "明显", 3: "彻底断网"}

#: 这些条件会让投毒"点了没反应"。界面与 README 共用同一份措辞，避免两处说法不一致。
LIMITS = (
    "对方做过静态绑定（arp -s / netsh add neighbors）时毒不动",
    "必须同一广播域：跨 VLAN、跨网段、经路由器都不行",
    "交换机开了 DAI（动态 ARP 检测）+ DHCP Snooping 时伪造帧会被直接丢弃",
    "无线侧常开客户端隔离，且 802.11 有保护机制，成功率明显低",
    "对方走 IPv6 时 ARP 无效（那要毒 NDP）",
    "投毒是维持型：停发后对方缓存过期就自动恢复，所以「短暂断」很容易被忽略",
)


def scenarios():
    """场景表（界面按顺序渲染单选）。"""
    return SCENARIOS


def scenario(key):
    """按 key 取场景；不存在返回 None。"""
    return _BY_KEY.get(key)


def needs(key):
    """该场景需要哪些输入（"victim"/"gateway"/"teacher"/"custom"）。"""
    item = _BY_KEY.get(key)
    return item.needs if item else ()


def norm_mac(text):
    """统一成 AA:BB:CC:DD:EE:FF；非法返回空串（不抛异常，界面直接当"没填"）。"""
    raw = (text or "").strip()
    if not raw or not MAC_RE.match(raw):
        return ""
    return raw.replace("-", ":").upper()


def is_mac(text):
    return bool(norm_mac(text))


def valid_ip(text):
    """四段十进制形状校验（0-255）；空串与非法都返回 False。"""
    m = IP_RE.match((text or "").strip())
    if not m:
        return False
    return all(0 <= int(part) <= 255 for part in m.groups())


def same_subnet(ip_a, ip_b, prefix=24):
    """按前缀判断两个地址是否同网段（只用于提醒，不做路由判断）。"""
    if not (valid_ip(ip_a) and valid_ip(ip_b)):
        return False
    try:
        bits = int(prefix)
    except (TypeError, ValueError):
        bits = 24
    bits = max(0, min(32, bits))
    if bits == 0:
        return True
    mask = (0xFFFFFFFF << (32 - bits)) & 0xFFFFFFFF
    def _num(text):
        parts = [int(p) for p in text.strip().split(".")]
        return (parts[0] << 24) | (parts[1] << 16) | (parts[2] << 8) | parts[3]
    return (_num(ip_a) & mask) == (_num(ip_b) & mask)


def _real_mac_of(ip, ctx):
    """某个 IP 的真实 MAC：网关/教师机/自定三处里找，找不到返回空串。"""
    ip = (ip or "").strip()
    if not ip:
        return ""
    if ip == (ctx.get("gateway_ip") or "").strip():
        return norm_mac(ctx.get("gateway_mac"))
    if ip == (ctx.get("teacher_ip") or "").strip():
        return norm_mac(ctx.get("teacher_mac"))
    if ip == (ctx.get("custom_ip") or "").strip():
        return norm_mac(ctx.get("custom_mac"))
    for row in ctx.get("neighbors") or []:
        if (row.get("ip") or "").strip() == ip:
            return norm_mac(row.get("mac"))
    return ""


def _direction(victim_ip, victim_mac, spoof_ip, role, ctx, real_mac=None):
    # 反向方向里 spoof_ip 就是受害机自己，real_mac 由调用方直接给出 ——
    # 不去邻居表里绕一圈，否则会把“已知”误判成“未知”。
    real = norm_mac(real_mac) if real_mac else _real_mac_of(spoof_ip, ctx)
    return {"victim_ip": victim_ip, "victim_mac": victim_mac,
            "spoof_ip": spoof_ip, "real_mac": real,
            "role": role, "restorable": bool(real)}


def _spoof_target(key, ctx):
    """该场景要冒充的 IP（单向视角）。"""
    if key in ("gateway", "both", "mitm"):
        return (ctx.get("gateway_ip") or "").strip()
    if key == "teacher":
        return (ctx.get("teacher_ip") or "").strip()
    if key == "custom":
        return (ctx.get("custom_ip") or "").strip()
    return ""


def build(key, ctx):
    """把「场景 + 已填信息」变成可执行的 directions。

    返回 dict（永不为 None，调用方按 ok 分支）：

        ok        是否可执行；problems 为阻塞原因（空表示可执行）
        dirs      投毒方向列表
        forward   是否需要打开内核转发（中间人）
        steps     给人看的中文步骤（界面直接逐行显示）
        summary   一句话结论
        restore_hint  收尾提示
    """
    ctx = dict(ctx or {})
    item = _BY_KEY.get(key)
    out = {"key": key or "",
           "label": item.label if item else "",
           "ok": False, "problems": [], "warnings": [],
           "dirs": [], "forward": False, "steps": [],
           "summary": "", "restore_hint": "",
           "danger": item.danger if item else 0}
    if item is None:
        out["problems"].append("未知场景：%s" % (key,))
        return out

    problems, warnings = out["problems"], out["warnings"]
    my_mac = norm_mac(ctx.get("my_mac"))
    if not my_mac:
        problems.append("取不到本机 MAC：先在上面选一块网卡")
    my_ip = (ctx.get("my_ip") or "").strip()

    victims = []
    # 本机地址集合：my_ip 只是「选中那块网卡」的地址，多网卡/多 IP 的机器上其余的
    # 地址同样属于本机。把它们也当成受害机投毒 = 给自己的网关写一条假 ARP 条目，
    # 症状就是「目标断网了，我的机器也断网了」（1.28.4 真机 bug）。
    local_ips = set()
    for one in (ctx.get("local_ips") or []):
        ip = (one or "").strip() if isinstance(one, str) else ""
        if valid_ip(ip):
            local_ips.add(ip)
    if valid_ip(my_ip):
        local_ips.add(my_ip)
    local_ips.add("127.0.0.1")
    for row in ctx.get("victims") or []:
        ip = (row.get("ip") or "").strip() if isinstance(row, dict) else ""
        if not valid_ip(ip):
            continue
        mac = norm_mac(row.get("mac"))
        if not mac:
            warnings.append("受害机 %s 的 MAC 未知，将自动解析（也可以先扫描网段）" % ip)
            continue
        if ip in local_ips:
            warnings.append("跳过本机地址 %s（对它投毒会把自己的网关也改掉）" % ip)
            continue
        victims.append({"ip": ip, "mac": mac})
    if not victims:
        problems.append("至少选一台受害机（列表为空就先点「扫描网段」）")

    spoof_ip = _spoof_target(key, ctx)
    if not spoof_ip:
        label = {"gateway": "网关", "both": "网关",
                 "teacher": "教师机", "custom": "要冒充的 IP",
                 "mitm": "网关"}.get(key, "目标")
        problems.append("还没填「%s」" % label)
    elif not valid_ip(spoof_ip):
        problems.append("%s 不是合法 IP" % spoof_ip)
    elif spoof_ip in local_ips:
        problems.append("不能冒充本机自己的 IP（%s）" % spoof_ip)

    prefix = ctx.get("prefix") or 24
    dirs = []
    if victims and spoof_ip and valid_ip(spoof_ip) and my_mac:
        for v in victims:
            if v["ip"] == spoof_ip:
                warnings.append("受害机 %s 与要冒充的 IP 相同，已跳过" % v["ip"])
                continue
            if v["ip"] in local_ips:
                # 双保险：上面的过滤已经挡掉，这里再挡一次，避免以后改流程漏掉
                warnings.append("受害机 %s 是本机地址，已跳过" % v["ip"])
                continue
            dirs.append(_direction(v["ip"], v["mac"], spoof_ip,
                                  ROLE_FORWARD, ctx))
        if key in ("both", "mitm"):
            gw_mac = norm_mac(ctx.get("gateway_mac"))
            if not gw_mac:
                problems.append("双向需要网关 MAC：正在自动解析（解析不到就展开高级参数手填）")
            for v in victims:
                if v["ip"] in local_ips:
                    continue
                dirs.append(_direction(spoof_ip, gw_mac, v["ip"],
                                      ROLE_REVERSE, ctx, real_mac=v["mac"]))

    out["dirs"] = dirs
    out["forward"] = bool(key == "mitm" and ctx.get("forward_ok"))
    if key == "mitm" and not ctx.get("forward_ok"):
        warnings.append("当前系统不能开转发：中间人模式在本机会退化成「断网」")

    # 恢复能力：任一方向缺真实 MAC 就提前警告，别等点"恢复"才失败
    blind = [d["spoof_ip"] for d in dirs if not d["restorable"]]
    if blind:
        warnings.append("不知道 %s 的真实 MAC：恢复做不到，只能等对方缓存过期"
                        % "、".join(sorted(set(blind))))

    # 最后一道闸：计划里出现本机地址就是自断网，宁可什么都不发
    self_poison = sorted({ip for d in dirs for ip in (d["victim_ip"],)
                          if ip in local_ips})
    if self_poison:
        problems.append("计划里出现了本机地址（%s）：投毒会把自己断网，已阻止"
                        % "、".join(self_poison))
        out["dirs"] = dirs = []

    for d in dirs:
        if not same_subnet(d["victim_ip"], my_ip or d["victim_ip"], prefix):
            warnings.append("%s 与本机不在同一网段：帧可能发不到它" % d["victim_ip"])
            break

    out["ok"] = bool(dirs) and not problems
    out["steps"] = [
        "对 %s（%s）说：%s 在 %s 上" % (d["victim_ip"], d["victim_mac"],
                                    d["spoof_ip"], my_mac or "本机 MAC")
        for d in dirs
    ]
    out["summary"] = _summary(key, dirs, ctx, spoof_ip)
    out["restore_hint"] = (
        "做完点「恢复」：会按上面 %d 个方向逐条把正确的 MAC 发回去。" % len(dirs)
        if dirs and not blind else
        "做完点「恢复」；若有方向缺真实 MAC，那条只能等对方缓存过期。"
    )
    return out


def _summary(key, dirs, ctx, spoof_ip):
    """一句人话：谁会被影响、影响面多大。"""
    # 计“台数”而不是“方向数”：双向场景一个受害机会产生两个方向，说成两台是错的
    n = len(set(d["victim_ip"] for d in dirs if d["role"] == ROLE_FORWARD)) or 1
    who = "%d 台机器" % n if n > 1 else "这台机器"
    if not dirs:
        return "还没有可执行的方向"
    if key == "gateway":
        return "%s将上不了外网（同网段互 ping 仍通）：它的网关 %s 被指向本机" % (who, spoof_ip)
    if key == "both":
        return "%s将与网关之间双向不通：网关也把它的地址指向本机，回程进不来" % who
    if key == "teacher":
        return "%s将连不上教师机（%s）：教学系统掉线，上网正常" % (who, spoof_ip)
    if key == "custom":
        return "%s发往 %s 的流量会进本机后被丢弃" % (who, spoof_ip)
    if key == "mitm":
        if ctx.get("forward_ok"):
            return "%s的流量经本机转发（不断网）；用抓包页可看内容" % who
        return "%s会断网（本系统开不了转发，中间人退化为黑洞）" % who
    return "%s的 ARP 缓存将被改写" % who


def describe(key):
    """给界面用：三段说明（要什么 / 影响谁 / 收尾）。缺场景返回空串三元组。"""
    item = _BY_KEY.get(key)
    if item is None:
        return ("", "", "")
    need_text = {
        "gateway": "需要：受害机 + 网关（自动从默认路由取）",
        "both": "需要：受害机 + 网关 IP 与 MAC（双向必须知道网关 MAC）",
        "teacher": "需要：受害机 + 教师机 IP（可点「从 7777 发现」）",
        "custom": "需要：受害机 + 任意一个 IP",
        "mitm": "需要：受害机 + 网关；并且要能改内核转发（仅 Linux root）",
    }.get(key, "")
    impact = {
        "gateway": "影响：对方出网全断；同网段互访仍通。停发后缓存过期即恢复",
        "both": "影响：上下行都不通，最彻底；恢复时必须两个方向都发对",
        "teacher": "影响：只断教学系统，上网不受影响（最适合只演示「掉线」）",
        "custom": "影响：只影响发往该 IP 的流量；拿它试「到底是不是这条路」很方便",
        "mitm": "影响：不断网，但对方流量会经过本机（本页只看连通性，不解析内容）",
    }.get(key, "")
    tail = "收尾：点「恢复」；忘了恢复就等对方 ARP 缓存过期（通常几十秒到几分钟）"
    return (need_text, impact, tail)


__all__ = ["DANGER_TEXT", "LIMITS", "MAC_RE", "ROLE_FORWARD", "ROLE_REVERSE",
           "SCENARIOS", "build", "describe", "is_mac", "needs", "norm_mac",
           "same_subnet", "scenario", "scenarios", "valid_ip"]
