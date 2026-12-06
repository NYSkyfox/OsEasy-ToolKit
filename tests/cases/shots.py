# -*- coding: utf-8 -*-
"""README 截图按脚本分组：只重拍改动到的那几页（1.28.12）。

以前整棵树一个指纹：改任意一页，23 张全过期、全量重拍四分钟。现在每个截图脚本只管
「自己 + 公共部分（界面壳层 + config）+ 它负责的页面目录」，所以：

  * 改 pages/patch/**      → 只有补丁那 5 张过期；
  * 改 shell/ 或 config/   → 全部过期（菜单、配色、状态栏每张图里都有）；
  * 改版本号               → 一张都不过期（改了看不见，见 config/version_info.py）；
  * 新增一个页面没配进表里 → unclaimed_pages() 抓到，这条用例直接红。

这里不跑 xvfb，只钉「责任范围怎么算」，真正的重拍由 scripts/shots.py 干。
"""
from __future__ import annotations

import importlib.util
import os

SHOTS_SCRIPT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "scripts", "shots.py")


def _load_shots():
    """按路径加载 scripts/shots.py（它不是包里的模块，避免走 import 污染 sys.path）。"""
    spec = importlib.util.spec_from_file_location("_shots_for_grouping", SHOTS_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_shots_grouping():
    """分组表与 SHOTS 对得上、责任范围算得对、公共兜底不漏、版本号不进指纹。"""
    mod = _load_shots()
    scripts = set(mod.groups())

    # ---- 分组表必须覆盖全部截图脚本，且每张图都有归属
    assert scripts == set(mod.GROUP_PAGES), scripts ^ set(mod.GROUP_PAGES)
    assert sum(len(names) for names in mod.groups().values()) == len(mod.SHOTS)
    # ---- 新增页面要么配进 GROUP_PAGES，要么显式进 PAGE_PUBLIC（不许悄悄逃过门禁）
    assert not mod.unclaimed_pages(), mod.unclaimed_pages()

    page_root = mod.PAGE_ROOT
    patch_pages = mod.GROUP_PAGES["shot_patch.py"]
    arp_pages = mod.GROUP_PAGES["shot_arp.py"]

    # ---- 页面改动只影响自己那一组
    assert mod._belongs(page_root + "patch/tab.py", "shot_patch.py", patch_pages, ())
    assert not mod._belongs(page_root + "patch/tab.py", "shot_arp.py", arp_pages, ())
    assert mod._belongs(page_root + "arp/target.py", "shot_arp.py", arp_pages, ())
    assert not mod._belongs(page_root + "arp/target.py", "shot_patch.py", patch_pages, ())

    # ---- 壳层与 config 是公共：任何一组的任何一张都得重拍
    for script in scripts:
        pages = mod.GROUP_PAGES[script]
        extra = mod.GROUP_EXTRA.get(script, ())
        assert mod._belongs(mod.UI_ROOT + "shell/menu.py", script, pages, extra), script
        assert mod._belongs("oseasy_toolkit/config/ui.py", script, pages, extra), script

    # ---- 命令表只算给渲染它的那几张（9030/8045 页把命令目录的文案画在界面上）
    commands = mod.COMMANDS_PREFIX + "/mmpc9030.py"
    assert mod._belongs(commands, "shot_pages.py",
                        mod.GROUP_PAGES["shot_pages.py"],
                        mod.GROUP_EXTRA["shot_pages.py"])
    assert not mod._belongs(commands, "shot_arp.py", arp_pages, ())

    # ---- 别人的截图脚本不该动我们的指纹
    agent_script = "tools/dev/shot_agent.py"
    assert mod._belongs(agent_script, "shot_agent.py",
                        mod.GROUP_PAGES["shot_agent.py"], ())
    assert not mod._belongs(agent_script, "shot_patch.py", patch_pages, ())

    # ---- 版本号不进指纹：改版本号不该触发任何重拍
    assert any(name.endswith("version_info.py") for name in mod.EXCLUDE_FILES)
    files = [mod._rel(path) for path in mod._iter_fingerprint_files()]
    assert files, "指纹文件列表不该是空的"
    assert not any(name.endswith("version_info.py") for name in files), "版本文件还在指纹里"

    # ---- 不同组的指纹必须不同（否则「只重拍一页」就退化成全量）
    assert mod.group_fingerprint("shot_patch.py") != mod.group_fingerprint("shot_arp.py")

    # ---- 当前清单必须新鲜（改了页面没重拍，这条直接红）
    assert not mod.stale_groups(), "截图过期：%s" % mod.stale_groups()
