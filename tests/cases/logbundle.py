# -*- coding: utf-8 -*-
"""全部日志打包：一页一个 .log + index.txt，空页面只出现在索引里（1.28.11）。

钉住三件事：

1. **命名**——页面标题里的空白/非法字符要变成能当文件名的样子，序号按界面顺序走
   （序号是「界面第几页」，不是「第几个写进去的文件」）；
2. **内容**——UTF-8 往返、末尾补换行、空页面不写文件但必须留一行索引，
   否则看 zip 的人分不清「这页本来没日志」和「这页被漏收」；
3. **取面板**——各页挂日志的属性名不统一（log / panel / pane / agent_panel，还有
   pane.log 这种包一层的），探测顺序有优先级，且单个页面抛异常不能拖垮整包。
"""
from __future__ import annotations

import os
import tempfile
import zipfile


class _Panel(object):
    """假日志面板：只要 dump() 就行（真实的有 LogPanel / LogFanout 两种）。"""

    def __init__(self, text):
        self._text = text

    def dump(self):
        return self._text


class _BadPanel(object):
    """dump() 会抛：用来验证「单页坏了不影响整包」。"""

    def dump(self):
        raise RuntimeError("panel broken")


class _Page(object):
    """空壳页面：往里挂什么属性都行。"""


def _tmp_dir():
    return tempfile.mkdtemp(prefix="oe_logbundle_")


def test_log_bundle_zip():
    """命名规则、索引表、zip 内容（含空页跳过与序号连续性）。"""
    from oseasy_toolkit.reporting import logbundle as L

    # ---- 命名：空白压成下划线、非法字符换掉、空标题给 fallback、超长截断
    assert L.safe_title("9030 命令/Agent") == "9030_命令_Agent"
    assert L.safe_title("  补丁  ") == "补丁"
    assert L.safe_title('a<b>c:d"e|f?g*h') == "a_b_c_d_e_f_g_h"
    assert L.safe_title("", fallback="page") == "page"
    assert L.safe_title("...") == "page"
    assert len(L.safe_title("x" * 200)) == 60
    assert L.entry_name(1, "9003 教师") == "01_9003_教师.log"
    assert L.entry_name(12, "抓包") == "12_抓包.log"
    assert L.bundle_name("20261206-130000") == "OsEasyToolKit-logs-20261206-130000.zip"
    assert L.human_size(0) == "0 B"
    assert L.human_size(2048) == "2.0 KB"
    assert L.human_size(3 * 1024 * 1024) == "3.0 MB"

    items = [("9003 教师", "a\nb\n"), ("抓包", ""), ("ARP 二层", "x")]
    rows = L.plan(items)
    assert [row[0] for row in rows] == [1, 2, 3], rows          # 序号 = 界面顺序
    assert [row[2] for row in rows] == [False, True, False], rows
    assert [row[3] for row in rows] == ["01_9003_教师.log", "", "02_ARP_二层.log"], rows
    assert (rows[0][4], rows[0][5]) == (4, 2), rows[0]          # 字节 / 行数
    assert L.stats(items) == {"pages": 3, "written": 2, "empty": 1,
                              "bytes": 6, "lines": 3}, L.stats(items)

    # ---- 索引：空页面也要有一行，且标明未写入
    index = L.index_text(items, version="1.28.11", now="2026-12-06 13:00:00")
    assert "页面数  : 3（有内容 2，空 1）" in index, index
    assert "01 | 9003 教师 | 4 B | 2 行 | 01_9003_教师.log" in index, index
    assert "02 | 抓包 | 0 B | 0 行 | -（空，未写入）" in index, index
    assert "2026-12-06 13:00:00" in index and "1.28.11" in index
    assert "不上传" in index

    # ---- zip：两个 .log + index.txt，正文 UTF-8 往返且末尾补了换行
    path = os.path.join(_tmp_dir(), "all.zip")
    result = L.build_zip(path, items, version="1.28.11")
    assert result["entries"] == ["01_9003_教师.log", "02_ARP_二层.log"], result
    assert result["written"] == 2 and result["empty"] == 1, result
    with zipfile.ZipFile(path) as bundle:
        assert bundle.namelist() == ["01_9003_教师.log", "02_ARP_二层.log",
                                     L.INDEX_NAME], bundle.namelist()
        assert bundle.read("01_9003_教师.log").decode("utf-8") == "a\nb\n"
        assert bundle.read("02_ARP_二层.log").decode("utf-8") == "x\n", "末尾要补换行"
        assert bundle.read(L.INDEX_NAME).decode("utf-8").startswith(
            "OsEasy-ToolKit 全部页日志")

    # 全是空页面时也不炸：只写 index.txt
    empty_path = os.path.join(_tmp_dir(), "empty.zip")
    empty = L.build_zip(empty_path, [("抓包", ""), ("高级", "   \n")])
    assert empty["entries"] == [] and empty["empty"] == 2, empty
    with zipfile.ZipFile(empty_path) as bundle:
        assert bundle.namelist() == [L.INDEX_NAME], bundle.namelist()


def test_log_panel_probe():
    """各页挂日志面板的属性名不统一：探测顺序、异常兜底、菜单导出同一个函数。"""
    from oseasy_toolkit.app.gui.constants import TAB_SPECS
    from oseasy_toolkit.app.gui.shell import logs, menu

    assert logs.panel_of(None) is None
    assert logs.panel_of(_Page()) is None

    page = _Page()
    page.log = _Panel("via log")
    assert logs.panel_of(page).dump() == "via log"

    page = _Page()
    page.panel = _Panel("via panel")
    assert logs.panel_of(page).dump() == "via panel"

    page = _Page()
    page.pane = _Panel("via pane")
    assert logs.panel_of(page).dump() == "via pane"

    page = _Page()
    page.pane = _Page()
    page.pane.log = _Panel("via pane.log")
    assert logs.panel_of(page).dump() == "via pane.log"

    page = _Page()
    page.agent_panel = _Page()
    page.agent_panel.log = _Panel("via agent_panel.log")
    assert logs.panel_of(page).dump() == "via agent_panel.log"

    # 优先级：直挂的 log 先于 pane.log（同一页两种挂法时用更直接的那个）
    page = _Page()
    page.log = _Panel("direct")
    page.pane = _Page()
    page.pane.log = _Panel("nested")
    assert logs.panel_of(page).dump() == "direct"

    # collect：一页一条、顺序就是 TAB_SPECS；dump() 抛异常只让那一页变空
    class _App(object):
        pass

    app = _App()
    for index, (attr, _cls, _title) in enumerate(TAB_SPECS):
        holder = _Page()                      # 页面对象，日志挂在它的 .log 上
        holder.log = _BadPanel() if index == 0 else _Panel("page %d" % index)
        setattr(app, attr, holder)
    items = logs.collect(app)
    assert [title for title, _text in items] == [spec[2] for spec in TAB_SPECS]
    assert items[0][1] == "", items[0]
    assert items[1][1] == "page 1", items[1]
    assert logs.describe(items) == "%d 页，其中 %d 页有内容" % (len(TAB_SPECS),
                                                                len(TAB_SPECS) - 1)

    # 菜单与快捷键用的是同一个函数，不要为改名各自包一层
    assert menu.save_all_logs is logs.save_all_logs
