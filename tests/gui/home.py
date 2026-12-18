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

    # ⑤ 启动即自动扫描教师机：不点按钮也要有结果（无教师端时为 0 台）
    assert "teachers" in home._values, sorted(home._values)
    count_text = home._labels[("teacher", "count")].cget("text")
    assert count_text.endswith("台"), count_text
    assert count_text != "读取中…", count_text

    # ⑥ 首页不再放独立扫描按钮；改由顶部「刷新教师机列表」清缓存重扫并更新卡片
    from oseasy_toolkit.features.home import status as st
    assert not hasattr(home, "btn_scan"), "首页顶部不该再有独立获取教师机按钮"
    bar = getattr(app, "globalbar", None)
    assert bar is not None and hasattr(bar, "btn_teachers"), "顶部栏缺少「刷新教师机列表」按钮"
    assert bar.btn_teachers.cget("text") == "刷新教师机列表", bar.btn_teachers.cget("text")
    original = st.teachers_of
    st.teachers_of = lambda **kw: {"count": 2, "ips": ["10.13.0.57", "10.13.0.58"],
                                   "channels": [2], "masks": [4], "reason": "ok",
                                   "text": "2 台教师机", "at": 1.0, "error": ""}
    try:
        bar.refresh_teachers()
        assert pump_until(app, lambda: home._labels[("teacher", "count")]
                          .cget("text") == "2 台"), \
            home._labels[("teacher", "count")].cget("text")
        assert pump_until(app, lambda: bar.btn_teachers.cget("text") == "刷新教师机列表")
        assert "10.13.0.57" in home._labels[("teacher", "ips")].cget("text")
        # 「听到的频道」显示频道号 2（掩码 4 在括号里），不是把掩码当频道念
        chans = home._labels[("teacher", "channels")].cget("text")
        assert chans.startswith("2"), chans
        assert "掩码 4" in chans, chans
        # 顶部栏读同一份缓存：本机地址、当前教师机、频道一起显示（1.43.0）
        if bar is not None:
            assert not hasattr(bar, "btn_admin"), \
                "管理员提权入口在文件→尝试提权菜单，不在顶部栏"
            bar.sync_info()
            info = bar.lbl_info.cget("text")
            assert "10.13.0.57" in info, info
            assert info.startswith("本机 "), info
            assert "频道" in info, info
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
    # 启动扫描期间点刷新会排队，等它补跑（扫描 3 秒 + 广播 1.5 秒 + 回填）
    assert pump_until(app, lambda: home._values.get("version", {}).get("found"),
                      timeout=12), \
        home._values.get("version")
    text = home._labels[("oseasy", "version")].cget("text")
    assert text.startswith("V"), text
