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


def test_local_trusted_elevation():
    """本工具提到 TrustedInstaller 的编排（1.28.9）。

    TI 比 SYSTEM 高一级：CBS / WinSxS / Windows\servicing 的 ACL 里写的是
    NT SERVICE\TrustedInstaller。它是手动启动的服务、令牌在会话 0，所以链路是
    「管理员 → SYSTEM → 复制 TI 令牌 → 改会话 → 拉起」，再配一条不依赖窗口的 probe。
    这里钉住：任务名与 SYSTEM 分开、--as ti 只出现在阶段 2、sc/pid/身份解析、probe 形态。
    """
    import subprocess
    from oseasy_toolkit.platform.win import elevate as E
    from oseasy_toolkit.platform.win import trusted as T

    # 两个目标身份：任务名必须分开，否则先跑的会被后跑的 /f 覆盖掉
    assert E.TASK_NAME != E.TASK_NAME_TI
    assert E.task_name_for(E.TARGET_TI) == E.TASK_NAME_TI
    assert E.task_name_for(E.TARGET_SYSTEM) == E.TASK_NAME
    for alias in ("ti", "TRUSTED", "TrustedInstaller", "trusted-installer"):
        assert E.normalize_target(alias) == E.TARGET_TI, alias
    for junk in (None, "", "system", "who knows"):
        assert E.normalize_target(junk) == E.TARGET_SYSTEM, junk
    assert E.target_label(E.TARGET_TI) == "TrustedInstaller"

    # 阶段 1 永远以 SYSTEM 跑（TI 那一步在阶段 2 里做），但任务名与参数要带上目标
    argv = E.task_create_argv(r"C:\py\pythonw.exe", r"C:\app\main.py",
                              target=E.TARGET_TI)
    text = subprocess.list2cmdline(argv)
    assert "/ru SYSTEM" in text and "/rl HIGHEST" in text, text
    assert "--as ti" in text, text
    assert E.TASK_NAME_TI in text and E.TASK_NAME not in text, text
    # SYSTEM 路线保持原样：命令行里不出现 --as
    plain = subprocess.list2cmdline(E.task_create_argv("py.exe", "main.py"))
    assert "--as" not in plain, plain

    # 阶段 2 拉起的是 GUI：两种目标都不能再带阶段参数（否则自我循环）
    gui = " ".join(E.stage2_argv("py.exe", "main.py"))
    assert "--elevate-stage2" not in gui and "--as" not in gui, gui

    # 身份判定：TI 与 SYSTEM 不能互相误判
    assert T.is_ti_identity("nt service\\trustedinstaller")
    assert T.is_ti_identity("NT SERVICE\\TrustedInstaller\n")
    assert not T.is_ti_identity("nt authority\\system")
    assert not E.is_system_identity("nt service\\trustedinstaller")
    assert E.already_there(E.TARGET_TI, "nt service\\trustedinstaller")
    assert not E.already_there(E.TARGET_TI, "nt authority\\system")
    assert E.already_there(E.TARGET_SYSTEM, "nt authority\\system")
    assert not E.already_there(E.TARGET_SYSTEM, "nt service\\trustedinstaller")

    # sc queryex：在跑（有 PID）/ 没在跑（PID 0）/ 空输出
    running = ("SERVICE_NAME: TrustedInstaller\n"
               "        TYPE               : 10  WIN32_OWN_PROCESS\n"
               "        STATE              : 4  RUNNING\n"
               "        PID                : 4321\n")
    stopped = "        STATE              : 1  STOPPED\n        PID                : 0\n"
    assert T.parse_pid(running) == 4321
    assert T.parse_pid(stopped) == 0
    assert T.parse_pid("") == 0
    assert T.service_running(running) and not T.service_running(stopped)
    assert T.sc_query_argv()[-1] == T.TI_SERVICE
    assert T.sc_start_argv()[:2] == ["sc.exe", "start"]
    assert T.sc_stop_argv()[:2] == ["sc.exe", "stop"]

    # probe：cmd.exe /c 且不加引号（cmd 对 /c 后面的引号有自己的剥离规则）
    pargv = T.probe_argv()
    assert pargv[0] == "cmd.exe" and pargv[1] == "/c", pargv
    assert "whoami /all" in pargv[2] and T.PROBE_OUT in pargv[2], pargv
    assert '"' not in pargv[2], pargv
    assert T.probe_log_path("/tmp/x").startswith("/tmp/x"), T.probe_log_path("/tmp/x")
    # 复制令牌/改会话要的特权一个都不能少
    for name in ("SeDebugPrivilege", "SeTcbPrivilege", "SeAssignPrimaryTokenPrivilege",
                 "SeIncreaseQuotaPrivilege"):
        assert name in T.PRIVILEGES, name

    # 给人看的计划：两阶段 + 复制令牌 + 两种模式各自的落点
    plan = E.describe(E.TARGET_TI, dry_run=True)
    assert "阶段 1" in plan and "阶段 2" in plan and "dry-run" in plan, plan
    assert "DuplicateTokenEx" in plan and "TrustedInstaller" in plan, plan
    assert E.TASK_NAME_TI in plan, plan
    probe_plan = E.describe(E.TARGET_TI, dry_run=True, probe=True)
    assert "whoami /all" in probe_plan and "winsta0" not in probe_plan, probe_plan

    # dry-run 只打印，不执行；TI 路线的计划里必须有复制令牌那一步
    seen = []
    assert E.run_stage1(target=E.TARGET_TI, dry_run=True, log=seen.append) == 0
    assert any("DuplicateTokenEx" in line for line in seen), seen

    # 界面入口：二级菜单「尝试提权」下挂管理员/FodHelper 与两种高权限身份
    from oseasy_toolkit.app.gui.shell import menu as M
    assert M.ELEV_MENU_LABEL == "尝试提权"
    assert [label for _target, label in M.ELEV_ITEMS] == [
        "自动提取管理员权限（FodHelper）", "以 SYSTEM 重启",
        "以 TrustedInstaller 重启"]
    # 顺序从低到高：管理员（FodHelper）→ SYSTEM → TrustedInstaller
    assert [target for target, _label in M.ELEV_ITEMS] == [
        "admin", E.TARGET_SYSTEM, E.TARGET_TI]
    assert callable(M.restart_as) and callable(M.restart_as_trusted)
    assert callable(M.restart_as_admin)


def test_fodhelper_admin_elevation():
    """FodHelper 管理员提权：命令行拼装、注册表快照/恢复、失败也要清理。"""
    import os
    from oseasy_toolkit.platform.win import fodhelper as FH

    class FakeRegistry(object):
        def __init__(self):
            self.keys = set()
            self.values = {}

        def key_exists(self, path):
            return path in self.keys

        def get_value(self, path, name):
            if path not in self.keys:
                return None
            return self.values.get((path, name))

        def set_value(self, path, name, data, typ):
            parts = path.split("\\")
            cur = ""
            for part in parts:
                cur = part if not cur else cur + "\\" + part
                self.keys.add(cur)
            self.values[(path, name)] = (data, typ)

        def delete_value(self, path, name):
            self.values.pop((path, name), None)

        def delete_key(self, path):
            if path not in self.keys:
                return False
            if any(k == path for k, _n in self.values):
                return False
            if any(k.startswith(path + "\\") for k in self.keys):
                return False
            self.keys.remove(path)
            return True

    # 1) 原来没有 ms-settings 键：写入后清理掉，第二次清理仍幂等
    reg = FakeRegistry()
    snap = FH.snapshot(reg)
    assert snap["default"] is None and snap["delegate"] is None
    FH.write_hijack("cmd /c calc.exe", reg)
    assert reg.get_value(FH.COMMAND_KEY, "")[0] == "cmd /c calc.exe"
    assert reg.get_value(FH.COMMAND_KEY, "DelegateExecute")[0] == ""
    assert FH.restore(snap, reg)
    assert not any(reg.key_exists(p) for p in FH.KEY_CHAIN)
    assert FH.restore(snap, reg)

    # 2) 原来已有键/值：只还原被覆盖的两个值，其它值不动
    reg2 = FakeRegistry()
    reg2.set_value(FH.COMMAND_KEY, "", "old-handler", FH.REG_SZ)
    reg2.set_value(FH.COMMAND_KEY, "Other", "keep-me", FH.REG_SZ)
    snap2 = FH.snapshot(reg2)
    FH.write_hijack("new-handler", reg2)
    assert reg2.get_value(FH.COMMAND_KEY, "")[0] == "new-handler"
    assert FH.restore(snap2, reg2)
    assert reg2.get_value(FH.COMMAND_KEY, "")[0] == "old-handler"
    assert reg2.get_value(FH.COMMAND_KEY, "DelegateExecute") is None
    assert reg2.get_value(FH.COMMAND_KEY, "Other")[0] == "keep-me"
    assert reg2.key_exists(FH.COMMAND_KEY)

    # 3) payload 可逆，命令行里带提权回收入口
    payload = FH.encode_payload(snap2, r"C:\tmp\m.done")
    decoded = FH.decode_payload(payload)
    assert decoded["snapshot"] == snap2 and decoded["marker"] == r"C:\tmp\m.done"
    cmd = FH.build_command(r"C:\py\pythonw.exe", r"C:\app\main.py", payload)
    assert FH.FODHELPER_FLAG in cmd and payload in cmd
    assert r"C:\py\pythonw.exe" in cmd and r"C:\app\main.py" in cmd

    # 4) 成功：launcher 模拟提权进程执行 finish，注册表已恢复且 marker 到达
    reg3 = FakeRegistry()
    seen = {}

    def launcher(exe, one):
        seen["exe"] = exe
        seen["ok"] = FH.finish(one, reg=reg3)

    ok, msg = FH.elevate_current(
        python=r"C:\py\pythonw.exe", script=r"C:\app\main.py", reg=reg3,
        exe=r"C:\Windows\System32\fodhelper.exe", launcher=launcher,
        timeout=1.0, windows=True, admin_check=lambda: False)
    assert ok and seen["exe"].endswith("fodhelper.exe"), (ok, msg, seen)
    assert seen["ok"][0] is True
    assert not any(reg3.key_exists(p) for p in FH.KEY_CHAIN)

    # 5) launcher 抛错 / 超时没 marker：也不能留下注册表键
    for mode in ("raise", "timeout"):
        reg4 = FakeRegistry()

        def bad_launcher(exe, one, mode=mode):
            if mode == "raise":
                raise RuntimeError("blocked by policy")

        ok, msg = FH.elevate_current(
            python=r"C:\py\pythonw.exe", script=r"C:\app\main.py", reg=reg4,
            exe=r"C:\Windows\System32\fodhelper.exe", launcher=bad_launcher,
            timeout=0.25, windows=True, admin_check=lambda: False)
        assert not ok, (mode, msg)
        assert not any(reg4.key_exists(p) for p in FH.KEY_CHAIN), (mode, reg4.keys)

    # 6) 已经管理员时不写注册表
    reg5 = FakeRegistry()
    ok, msg = FH.elevate_current(reg=reg5, launcher=lambda e, p: None,
                                 timeout=0.1, windows=True,
                                 admin_check=lambda: True)
    assert not ok and "管理员" in msg and not reg5.values

    # 7) 启动提示：Windows 非管理员会问一次；选“是”后以 ask=False 提交提权
    from oseasy_toolkit.app.gui.shell import adminelev as AE
    _saved = (AE.is_windows, AE.is_admin, AE.request_elevation,
              AE.messagebox.askyesno)
    _ask_count = []
    _req = []
    try:
        AE.is_windows = lambda: True
        AE.is_admin = lambda: False
        AE.messagebox.askyesno = lambda *a, **k: _ask_count.append(1) or True
        AE.request_elevation = lambda app, ask=True: _req.append((app, ask)) or True
        os.environ.pop(FH.SKIP_PROMPT_ENV, None)

        class _App(object):
            pass

        app = _App()
        assert AE.maybe_prompt(app) is True
        assert len(_ask_count) == 1 and _req == [(app, False)]
        # 同一次启动只提示一次
        assert AE.maybe_prompt(app) is False and len(_ask_count) == 1
    finally:
        (AE.is_windows, AE.is_admin, AE.request_elevation,
         AE.messagebox.askyesno) = _saved
