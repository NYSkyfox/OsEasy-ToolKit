# -*- coding: utf-8 -*-
"""Windows 构建号 → 某个漏洞是否受影响（纯逻辑：无 IO、无平台依赖）。

为什么单独一层：判定只依赖「构建号 + 修订号」这一对整数，但界面、CLI 与 Agent 三处
都要给出同一份结论；写在 GUI 里，测试就得起 Tk，而这段逻辑本该在任何地方都能断言。

目前只登记一个条目：**CVE-2026-69451**（Windows Management Instrumentation / fastprox
的 use-after-free，CWE-416）。数据取自 NVD 2026-09-08 的 affected 表 —— 每个 release
给出「低于该构建号即受影响」。字段含义：

    CVSS 3.1  AV:N/AC:H/PR:L/UI:R/S:U/C:H/I:H/A:H → 7.1 HIGH
    SSVC      exploitation: none / automatable: no

这两行是「不要指望拿它当现成提权梯子」的依据：网络向量、复杂度高、需要用户交互，
且公告发布时没有任何公开利用 —— 触发条件与 PoC 都不在公开资料里。
"""
from __future__ import annotations

#: 条目编号（日志与界面直接引用这一个常量）
CVE_2026_69451 = "CVE-2026-69451"

#: release 名 → (构建号, 修复基线)。基线为 None = 官方条目没给全（NVD 该行被截断）
TARGETS_2026_69451 = (
    ("Windows 10 1607", 14393, 9512),
    ("Windows 10 1809", 17763, 9245),
    ("Windows 10 21H2", 19044, 7725),
    ("Windows 10 22H2", 19045, 7725),
    ("Windows 11 23H2", 22631, 7582),
    ("Windows 11 24H2", 26100, 9445),
    ("Windows 11 25H2", 26200, 9445),
    ("Windows 11 26H1", 28000, None),
)


def parse_version(text):
    """把 "10.0.19045.7724" / "19045.7724" / "10.0.19045" 解析成 (build, revision)。

    revision 取不到时返回 0 —— 调用方要自己判断「0 是缺数据还是真值」，
    所以 status() 里把 revision<=0 与「缺 UBR」区分开（见下）。
    """
    parts = [one for one in str(text or "").strip().split(".") if one != ""]
    if not parts:
        return 0, 0
    if len(parts) >= 4:
        build, revision = parts[-2], parts[-1]
    elif len(parts) == 3:
        build, revision = parts[-1], 0
    elif len(parts) == 2:
        build, revision = parts[0], parts[1]
    else:
        build, revision = parts[0], 0
    try:
        return int(build), int(revision)
    except (TypeError, ValueError):
        return 0, 0


def status(build, revision=0):
    """判定某个构建号是否落在 CVE-2026-69451 的受影响区间。

    返回 dict：
      build / revision   传入值（int）
      release            匹配到的 release 名（不认识则空）
      fixed              修复基线构建号（int 或 None）
      affected           True / False / None（None = 无法判定）
      note               一句话结论（界面与日志直接贴）
    """
    try:
        build = int(build or 0)
        revision = int(revision or 0)
    except (TypeError, ValueError):
        build, revision = 0, 0
    out = {"build": build, "revision": revision, "release": "",
           "fixed": None, "affected": None, "note": ""}
    if build <= 0:
        out["note"] = "取不到构建号，无法判定"
        return out
    for name, base, fixed in TARGETS_2026_69451:
        if build != base:
            continue
        out["release"] = name
        out["fixed"] = fixed
        if fixed is None:
            out["note"] = ("%s 的修复基线未在公告里给出（NVD 记录该行被截断），"
                            "无法判定；升级到最新累积更新即可" % name)
            return out
        if revision <= 0:
            out["note"] = ("%s 缺修订号（UBR），无法判定；"
                            "请用 Agent 的「提权自检」带上 UBR 再看" % name)
            return out
        out["affected"] = revision < fixed
        out["note"] = ("%s 构建 %d.%d %s（修复基线 %d.%d）"
                        % (name, build, revision,
                           "受影响" if out["affected"] else "已修复",
                           build, fixed))
        return out
    out["note"] = ("构建号 %d 未登记在 %s 的受影响列表里"
                    % (build, CVE_2026_69451))
    return out


def describe(result):
    """把 status() 的结论压成一行，给日志用。"""
    if not isinstance(result, dict):
        return "无结论"
    return "%s：%s" % (CVE_2026_69451, result.get("note") or "无结论")


__all__ = ["CVE_2026_69451", "TARGETS_2026_69451", "parse_version", "status",
           "describe"]
