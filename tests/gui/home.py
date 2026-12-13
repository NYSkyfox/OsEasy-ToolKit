# -*- coding: utf-8 -*-
"""首页：第一个页签、构造期零 I/O、后台逐项回填、扫描教师机（打桩）。"""
from __future__ import annotations

import os

from gui._util import pump_until


def run(app):
    # ① 首页位于第一个页签
    home = app.home
    assert app.nb.index(home) == 0, app.nb.index(home)
    assert app.nb.tab(0, "text") == "首页", app.nb.tab(0, "text")

    # ② 五张卡片齐全（字段表就是契约，少一行界面上就少一行）
    from oseasy_toolkit.app.gui.pages.home import tab as home_mod
    for key, fields in home_mod.CARD_FIELDS.items():
        for field, _label in fields:
            assert (key, field) in home._labels, (key, field)

    # ③ 构造期零 I/O 的证明在 tests/gui/startup.py（新实例 update 之前 _values 为空）

    # ④ 后台回填：等到「完成」，本机信息必须落地
    assert pump_until(app, lambda: home.lbl_state.cget("text") == "完成"), \
        home.lbl_state.cget("text")
    assert home._labels[("device", "host")].cget("text") not in ("", "读取中…")
    assert home._labels[("device", "system")].cget("text") not in ("", "读取中…")
    assert home._labels[("toolkit", "version")].cget("text") not in ("", "-")

    # ⑤ 没扫描教师机时明确写「未扫描」，而不是永远「读取中」
    assert home._labels[("teacher", "count")].cget("text") == "未扫描"

    # ⑥ 扫描：打桩成「听到 2 台」，点按钮后标签要跟着变（不真的绑 7777）
    from oseasy_toolkit.features.home import status as st
    original = st.teachers_of
    st.teachers_of = lambda **kw: {"count": 2, "ips": ["10.13.0.57", "10.13.0.58"],
                                   "channels": [2], "masks": [4], "reason": "ok",
                                   "text": "2 台教师机", "error": ""}
    try:
        home.scan_teachers()
        assert pump_until(app, lambda: home._labels[("teacher", "count")]
                          .cget("text") == "2 台"), \
            home._labels[("teacher", "count")].cget("text")
        assert "10.13.0.57" in home._labels[("teacher", "ips")].cget("text")
        # 「听到的频道」显示频道号 2（掩码 4 在括号里），不是把掩码当频道念
        chans = home._labels[("teacher", "channels")].cget("text")
        assert chans.startswith("2"), chans
        assert "掩码 4" in chans, chans
    finally:
        st.teachers_of = original
        st.cache_clear()

    # ⑦ 复制报告有反馈
    home.copy_report()
    assert pump_until(app, lambda: "已复制" in home.panel.dump()
                      or "复制失败" in home.panel.dump()), home.panel.dump()[-200:]

    # ⑧ 指定安装目录后能读到样本的版本/频道（Linux 上没有 C:\Program Files）
    home.set_install_dir(os.environ.get("OSESAMPLE",
                                        "/opt/dockers/ghidra/ghidra/samples/os-easy"))
    home.refresh(force=True)
    assert pump_until(app, lambda: home._values.get("version", {}).get("found")), \
        home._values.get("version")
    text = home._labels[("oseasy", "version")].cget("text")
    assert text.startswith("V"), text
