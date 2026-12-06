# -*- coding: utf-8 -*-
"""Windows 构建号判定：CVE-2026-69451 的受影响区间（纯逻辑，可在任何系统上跑）。

从 tests/cases/agent.py 拆出（1.28.7）：agent.py 涨到 718 行，超过了「单文件 700 行」
的守护线。这条用例只依赖 domain/win_build.py 与两个模板，与 Agent 会话无关。

判定是「能不能用这个漏洞」的唯一依据，而 platform.version() 不带 UBR —— 缺了它，
19045.7724（受影响）与 19045.7725（已修复）在界面上长得一模一样。
"""
from __future__ import annotations

def test_cve_2026_69451_gate():
    """CVE-2026-69451 的构建号判定：受影响 / 已修复 / 缺 UBR / 未登记（1.28.7）。

    这是「能不能用这个漏洞」的唯一依据：NVD 的 affected 表只给「低于某构建号受影响」，
    而 `platform.version()` 不带 UBR —— 缺了它，19045.7724（受影响）与 19045.7725（已修复）
    在界面上长得一模一样。
    """
    from oseasy_toolkit.domain import win_build as WB

    assert WB.CVE_2026_69451 == "CVE-2026-69451"
    assert WB.parse_version("10.0.19045.7724") == (19045, 7724)
    assert WB.parse_version("19045.7724") == (19045, 7724)
    assert WB.parse_version("10.0.19045") == (19045, 0)
    assert WB.parse_version("") == (0, 0)
    assert WB.parse_version("garbage") == (0, 0)

    hit = WB.status(19045, 7724)
    assert hit["affected"] is True and hit["release"] == "Windows 10 22H2", hit
    assert hit["fixed"] == 7725
    assert WB.status(19045, 7725)["affected"] is False
    assert WB.status(26100, 9444)["affected"] is True
    assert WB.status(26100, 9445)["affected"] is False
    # 缺 UBR 时不能当成「已修复」
    unknown = WB.status(19045, 0)
    assert unknown["affected"] is None and "UBR" in unknown["note"], unknown
    # 26H1 在 NVD 记录里被截断（没有基线）→ 不许猜
    cut = WB.status(28000, 12345)
    assert cut["affected"] is None and "截断" in cut["note"], cut
    assert WB.status(99999, 1)["affected"] is None
    assert "CVE-2026-69451" in WB.describe(hit)

    # 两个模板都必须有 ELEV，且 Python 版从注册表取 UBR（不是 platform.version）
    from oseasy_toolkit.features.agent import templates as PS
    from oseasy_toolkit.features.agent import templates_py as AP
    assert "ELEV" in PS.AGENT_PS and "CurrentVersion" in PS.AGENT_PS
    import ast
    py = AP.build_py_script("127.0.0.1", 4444).decode("utf-8")
    ast.parse(py, feature_version=(3, 8))
    assert "def _elev_info" in py and "UBR" in py and "ELEV" in py
    from oseasy_toolkit.features.agent.client import Agent
    assert callable(getattr(Agent, "elev", None))


def test_fastprox_poc_pipeline():
    """CVE-2026-69451 的 PoC 编排层：命令怎么拼、输出怎么判、找不到时怎么报（1.28.7）。

    PoC 本身是第三方二进制（fastprox_eop.exe），本仓库不内置；这条用例只钉住我们自己的
    那半边 —— 拼错一个引号，目标机就会把 `--out` 当成命令的一部分，症状是「跑完没输出」，
    现场很难看出来。
    """
    import os
    import tempfile
    from oseasy_toolkit.features.agent import elevate as ELEV

    assert ELEV.win_join(r"C:\Temp", "a.exe") == r"C:\Temp\a.exe"
    assert ELEV.win_join("C:\\", "a.exe") == r"C:\a.exe"
    assert ELEV.win_join("", "a.exe") == "a.exe"

    cmd = ELEV.poc_command(r"C:\Temp\fastprox_eop.exe", "whoami /all",
                           r"C:\Temp\out.txt")
    assert cmd == ('"C:\\Temp\\fastprox_eop.exe" --cmd "whoami /all" '
                   '--out "C:\\Temp\\out.txt"'), cmd
    # 命令里本身带双引号：必须转义，而不是把后半截拆成新参数
    quoted = ELEV.poc_command("a.exe", 'cmd /c "echo hi"', "o.txt")
    assert quoted.count('--out') == 1 and '\\"echo hi\\"' in quoted, quoted

    assert ELEV.looks_like_system("nt authority\\system")
    assert ELEV.looks_like_system("NT AUTHORITY\\SYSTEM\r\n")
    assert ELEV.looks_like_system("lab-pc\\SYSTEM")       # 本机名 + \\SYSTEM 也算
    assert ELEV.looks_like_system("system")
    assert not ELEV.looks_like_system("lab-pc\\student")
    assert not ELEV.looks_like_system("")
    assert not ELEV.looks_like_system(None)

    # 找不到 PoC 时不能猜、不能静默：返回空串，由界面写一句「放哪里」
    with tempfile.TemporaryDirectory() as tmp:
        missing = ELEV.find_poc(extra=[os.path.join(tmp, "nope.exe")])
        assert missing == "", missing
        fake = os.path.join(tmp, "fastprox_eop.exe")
        with open(fake, "wb") as fh:
            fh.write(b"MZ")
        assert ELEV.find_poc(extra=[fake]) == fake

    # 界面接线：两个入口都在面板上（装配在 tab.py，实现在 elevui.py）
    from oseasy_toolkit.app.gui.pages.mmpc9030.agent.tab import AgentPanel
    assert callable(getattr(AgentPanel, "elev_check", None))
    assert callable(getattr(AgentPanel, "elev_run", None))



def test_local_system_elevation():
    """本工具自身提到 SYSTEM 的两阶段引导（1.28.8）。

    阶段 1 建一次性 SYSTEM 任务跑 `main.py --elevate-stage2`；阶段 2 以 SYSTEM 把令牌
    会话改到控制台会话，再用 CreateProcessAsUser 拉起 GUI —— 否则任务进程落在会话 0，
    界面根本看不见。这条用例钉住「命令怎么拼」和「别把阶段 2 拉成阶段 1」。
    """
    import os
    import subprocess
    from oseasy_toolkit.platform.win import elevate as E

    argv = E.task_create_argv(r"C:\py\pythonw.exe", r"C:\app\main.py")
    assert argv[:2] == ["schtasks", "/create"], argv
    text = subprocess.list2cmdline(argv)
    assert "/ru SYSTEM" in text and "/rl HIGHEST" in text, text
    assert "--elevate-stage2" in text, text
    assert "/sc once" in text and "/f" in text, text
    assert E.task_run_argv()[-1] == E.TASK_NAME
    assert E.task_delete_argv()[-1] == "/f"

    # 阶段 2 拉起的是 GUI，不能再带阶段 2 参数（否则会自己又跑一遍阶段 1）
    assert E.stage2_argv("py.exe", "main.py") == ["py.exe", "main.py"]
    assert "--elevate-stage2" not in " ".join(E.stage2_argv("py.exe", "main.py"))

    assert E.is_system_identity("nt authority\\system")
    assert E.is_system_identity("NT AUTHORITY\\SYSTEM\n")
    assert not E.is_system_identity("lab\\student")
    assert not E.is_system_identity("")

    # 入口脚本兜底：从 python -c 进来时 argv[0] 是 "-c"，必须退回仓库根的 main.py
    import sys as _sys
    _saved = _sys.argv[:]
    try:
        _sys.argv[0] = "-c"
        assert E._script_path().endswith("main.py"), E._script_path()
        assert os.path.isfile(E._script_path())
        import tempfile as _tf
        _dir = _tf.mkdtemp(prefix="oe_entry_")
        _entry = os.path.join(_dir, "fake_entry.py")
        with open(_entry, "w", encoding="utf-8") as _fh:
            _fh.write("# dummy\n")
        _sys.argv[0] = _entry
        assert E._script_path() == _entry, E._script_path()
    finally:
        _sys.argv[:] = _saved

    # dry-run 只打印，不执行任何命令
    seen = []
    assert E.run_stage1(dry_run=True, log=seen.append) == 0
    text = "\n".join(seen)
    assert "阶段 1" in text and "阶段 2" in text and "dry-run" in text
    assert "schtasks" in text

    # 菜单入口存在（装配在 shell/menu.py）
    from oseasy_toolkit.app.gui.shell.menu import restart_as_system
    assert callable(restart_as_system)

