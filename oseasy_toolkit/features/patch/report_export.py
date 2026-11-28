# -*- coding: utf-8 -*-
"""补丁体检报告导出（Markdown / JSON）—— 纯逻辑，不 import tkinter。

为什么单独一个文件：拼报告与落盘是**数据**职责，界面只该负责选文件与提示结果。
原先这段写在 app/gui/pages/patch/tab.py 里（约 25 行），CLI 与测试都碰不到。
"""
from __future__ import annotations

import json

from oseasy_toolkit.features.patch import verify

#: 三个 ASCII 96（代码块围栏）
_FENCE = chr(96) * 3


def build_markdown(dir_path, rows, rep):
    """一行一行拼出 Markdown 报告，返回完整文本。"""
    lines = ["# 补丁体检报告", "", "目录: %s" % dir_path, "",
             _FENCE, verify.format_report(rep), _FENCE, ""]
    for row in rows or []:
        lines.append("## %s（%s）" % (row.get("name"), row.get("kind")))
        lines.append("")
        lines.append("- 状态: %s" % row.get("state"))
        lines.append("- 文件: %s" % ", ".join(row.get("files") or []))
        lines.append("- 说明: %s" % (row.get("desc") or "-"))
        lines.append("")
    return "\n".join(lines)


def build_json(dir_path, rep):
    """结构化报告（供脚本消费）。"""
    return {"dir": dir_path, "summary": verify.summary(rep), "report": rep}


def write(path, dir_path, rows, rep):
    """按扩展名选格式写盘（.md → Markdown，其余 → JSON）。返回实际写的路径。"""
    if str(path).lower().endswith(".md"):
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(build_markdown(dir_path, rows, rep))
    else:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(build_json(dir_path, rep), fh, ensure_ascii=False,
                      indent=1, default=str)
    return path


__all__ = ["build_markdown", "build_json", "write"]
