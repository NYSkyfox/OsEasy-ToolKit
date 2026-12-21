# -*- coding: utf-8 -*-
"""启动：页签按需构建（只建第一页；访问/点开才建；顺序不变；退出不全建）。

这条用例守的是「功能越多、启动越慢」这个坑：以后谁再往启动期塞页面/系统调用，
built_tabs() 的数量会立刻变，用例直接红。用**第二个 ToolKitApp 实例**测，
因为主 app 在其它场景里早被建满了。
"""
from __future__ import annotations

from oseasy_toolkit.app.gui.app import ToolKitApp
from oseasy_toolkit.app.gui.constants import TAB_SPECS
from oseasy_toolkit.app.gui.shell import shutdown


def run(app):
    fresh = ToolKitApp()
    try:
        # 首页要做的是「读一堆状态」，但构造函数里必须**零 I/O**：
        # 还没跑事件循环（after_idle 尚未执行）时，取值表就该是空的。
        assert fresh.home._values == {}, list(fresh.home._values)
        # 这个测试实例只验证按需建页，不让它启动首页后台首扫：否则它的结果
        # 会在后续场景里写回同一份全局教师机缓存，造成随机覆盖。
        fresh.home.refresh = lambda *a, **kw: None
        fresh.update_idletasks()
        attrs = [spec[0] for spec in TAB_SPECS]
        titles = [spec[2] for spec in TAB_SPECS]
        # ① 启动只建第一页
        assert len(fresh.built_tabs()) == 1, [
            page.__class__.__name__ for page in fresh.built_tabs()]
        assert fresh.built_tabs()[0] is fresh.built_page(attrs[0])
        # ② 没建的页面：built_page 返回 None，且**不**触发构建
        assert fresh.built_page("mount") is None
        assert fresh.built_page("other") is None
        # ③ 页签数量/顺序/标题与 TAB_SPECS 完全一致（占位页不改变索引）
        assert [fresh.nb.tab(i, "text") for i in range(len(TAB_SPECS))] == titles
        # ④ 访问即建，索引不变
        mount = fresh.mount
        assert fresh.built_page("mount") is mount
        assert fresh.nb.index(mount) == attrs.index("mount")
        assert len(fresh.built_tabs()) == 2
        # ④.5 页签按下前预构建：命中坐标即先把目标页建好，且不改变当前选中页；
        # 占位页必须是主题 ttk.Frame（背景与页面一致，不再白屏一闪）
        for _attr, (_cls, _title, _holder) in fresh._tab_pending.items():
            assert _holder.winfo_class() == "TFrame", ("%s" % _attr,
                                                       _holder.winfo_class())

        def _tab_x(index):
            for _x in range(0, 1400, 2):
                try:
                    if fresh.nb.index("@%d,%d" % (_x, 10)) == index:
                        return _x
                except Exception:
                    continue
            return None

        _arp_index = attrs.index("advanced")
        _x = _tab_x(_arp_index)
        assert _x is not None, "找不到 advanced 页签坐标"
        _before = len(fresh.built_tabs())
        _page = fresh.prefetch_tab_at(_x, 10)
        assert _page is not None and fresh.built_page("advanced") is _page
        assert len(fresh.built_tabs()) == _before + 1, fresh.built_tabs()
        assert fresh.nb.select() == str(fresh.home), "预构建不该改变选中页"

        # ④.6 真实点击未建页签：建页后必须一次点击就选中（不能要点两遍）
        _other_index = attrs.index("other")
        _x2 = _tab_x(_other_index)
        assert _x2 is not None, "找不到 other 页签坐标"
        fresh.nb.event_generate("<ButtonPress-1>", x=_x2, y=10)
        fresh.nb.event_generate("<ButtonRelease-1>", x=_x2, y=10)
        fresh.update()
        other_page = fresh.built_page("other")
        assert other_page is not None and fresh.nb.select() == str(other_page), \
            "首次点击未建页签应一次切换成功"

        # ⑤ 点开占位页也会建（<<NotebookTabChanged>> 那条路径）
        fresh.nb.select(attrs.index("unlock"))
        fresh.materialize_visible()
        unlock = fresh.built_page("unlock")
        assert unlock is not None and fresh.nb.select() == str(unlock)
        # ⑥ 退出只停已建的：不许为了「停它」把十二页全建一遍
        before = len(fresh.built_tabs())
        shutdown.shutdown_tabs(fresh)
        assert len(fresh.built_tabs()) == before, len(fresh.built_tabs())
    finally:
        # 先停看门狗/后台泵再销毁：否则它们排着的 after 回调会在销毁后触发，
        # 打出 "invalid command name ..._tick" —— 那是噪声，不是失败
        for name in ("grab_watch", "bg"):
            holder = getattr(fresh, name, None)
            try:
                if holder is not None:
                    holder.stop()
            except Exception:        # noqa: BLE001 - 收尾不该抛
                pass
        fresh.destroy()
