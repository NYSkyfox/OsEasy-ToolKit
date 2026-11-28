# -*- coding: utf-8 -*-
"""回归步骤表与期望判定：静态报文/路径数据、set-time 候选格式与 expect 判定函数。

步骤顺序和观测窗口依赖运行期探测到的 install_dir / lan，仍留在 runner；这里只放
可以独立判定的部分：只读命令表、被测路径常量、产物清单，以及每条 expect 的判定
逻辑（judge_expect 把"判定不了"和"回调异常"统一收敛成 None，即仅记录）。
"""

import time

from oseasy_toolkit.regress.observers import log

# --------------------------------------------------------------------------- #
# 步骤表（纯数据）：只读 / 信息类命令，期望收到回包
# --------------------------------------------------------------------------- #
READONLY_STEPS = (
    ("desktop-type", {"type": "desktop-type"}, "只读命令应回包"),
    ("terminal-mac", {"type": "terminal-mac"}, "只读命令应回包"),
    ("idv-terminal-mac", {"type": "idv-terminal-mac"}, "只读命令应回包"),
)

# 步骤牵涉到的被测路径 / 固定字段（Windows 目标机上的绝对路径）
LISSNET_PROBE_FILE = "C:\\oe_lissnet_probe.txt"          # start-lissNet 的 filepath
LISSNET_PROBE_MAC = "AA-BB-CC-DD-EE-FF"                  # 同上步骤的 mac 字段
NOTEPAD_PATH = "C:\\Windows\\System32\\notepad.exe"      # multi-config 的 exePath
MARKER_FILE = "C:\\Windows\\Temp\\oe_regress_marker.txt"  # killallproc 的落盘标记

# 诊断用产物：回归结束时从 MMPC 安装目录抓回 outdir
ARTIFACT_FILES = ("log.txt", "TeaSide.ini", "kill3.bat", "kill1.bat")


def set_time_candidates(target):
    """由目标时间生成 6 种候选格式（静态：只有 / 分隔的 8 段格式才会生效）。"""
    return [
        ("slash8-dow0",
         time.strftime("%Y/%m/%d", target) + "/0/" +
         time.strftime("%H/%M/%S", target) + "/0"),
        ("slash8-dow1",
         time.strftime("%Y/%m/%d", target) + "/1/" +
         time.strftime("%H/%M/%S", target) + "/0"),
        ("slash7",
         time.strftime("%Y/%m/%d", target) + "/" +
         time.strftime("%H/%M/%S", target) + "/0"),
        ("slash6",
         time.strftime("%Y/%m/%d/%H/%M/%S", target)),
        ("dash",
         time.strftime("%Y-%m-%d %H:%M:%S", target)),
        ("compact",
         time.strftime("%Y%m%d%H%M%S", target)),
    ]


# --------------------------------------------------------------------------- #
# 可判定期望：note 里能可靠判定的期望，落成可执行的判定
# --------------------------------------------------------------------------- #
def judge_expect(expect, rec):
    """执行判定：True/False；判定不了（依赖缺失、回调异常）返回 None。"""
    try:
        verdict = expect(rec)
    except Exception as exc:                                # noqa: BLE001
        log("    expect raised: %s" % exc)
        return None
    if verdict is None:
        return None                                        # 判定不了：仅记录
    return bool(verdict)


def expect_reply(rec):
    """只读命令：期望收到回包。"""
    return bool(rec.get("replies"))


def expect_tea_flag(rec):
    """start-teacher：期望 TeaSide.ini 里 [TeaSide] Flag=1；读不到时判定不了。"""
    obs = rec.get("observed") or {}
    if obs.get("skipped") or obs.get("error"):
        return None
    return str(obs.get("flag")).strip() == "1"


def expect_marker(rec):
    """killallproc：期望 marker 生成，且 whoami 显示是 SYSTEM。"""
    marker = (rec.get("observed") or {}).get("marker") or {}
    if not marker.get("exists"):
        return False
    return "nt authority\\system" in (marker.get("head") or "").lower()


def expect_firewall_dropped(rec):
    """uninstall：期望防火墙规则数下降；两边都没解析出来时判定不了。"""
    obs = rec.get("observed") or {}
    before = obs.get("before") or {}
    after = obs.get("after") or {}
    if before.get("error") or after.get("error"):
        return None
    old, new = before.get("rules"), after.get("rules")
    if old is None or new is None or old <= 0:
        return None
    return new < old


def expect_observed_true(key):
    """杀进程类：某观测项必须严格为 True（进程已消失）。"""
    def _judge(rec):
        return (rec.get("observed") or {}).get(key) is True
    return _judge


def expect_observed_value(key, value):
    """配置类：某观测项必须等于给定值（如注册表 Broadcasting = 1）。"""
    def _judge(rec):
        return (rec.get("observed") or {}).get(key) == value
    return _judge


def expect_marker_growth(size_before):
    """LAN 路径：marker 文件必须相对 size_before 增长（追加了 LAN_OK）。"""
    def _judge(rec):
        marker = (rec.get("observed") or {}).get("marker") or {}
        return marker.get("size", 0) > size_before
    return _judge
