# -*- coding: utf-8 -*-
"""自省与一致性：架构分层、单一来源、config 包、截图新鲜度、CI 资产与打包范围。

从 tests/smoke.py 拆出（1.28.2）：原文件 5027 行塞了 109 个用例，改一处断言
要翻半屏。按主题分开之后单文件只装一个领域的用例，跳转与 review 都变短。
"""
from __future__ import annotations

from __future__ import annotations
import ast
import os
import socket
import subprocess
import sys
import threading
import time

from cases._shared import *  # noqa: F401,F403





def test_py38_syntax():
    bad = []
    for base, _dirs, files in os.walk(os.path.join(ROOT, "oseasy_toolkit")):
        for f in files:
            if not f.endswith(".py"):
                continue
            path = os.path.join(base, f)
            try:
                ast.parse(open(path, encoding="utf-8").read(), feature_version=(3, 8))
            except SyntaxError as exc:
                bad.append("%s: %s" % (path, exc))
    if bad:
        raise AssertionError("; ".join(bad))




def test_imports():
    import oseasy_toolkit.features.capture
    import oseasy_toolkit.domain.commands
    import oseasy_toolkit.app.cli
    import oseasy_toolkit.core
    import oseasy_toolkit.features.patch
    import oseasy_toolkit.features



def test_screenshots_fresh():
    """README 截图必须与当前界面一致：改了控件不重拍，这条直接红。"""
    import importlib.util

    # 本文件在 tests/cases/ 下，仓库根要往上三层
    root = os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__))))
    script = os.path.join(root, "scripts", "shots.py")
    assert os.path.isfile(script), "缺少 scripts/shots.py"

    spec = importlib.util.spec_from_file_location("_shots_for_test", script)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    # 1) 缺图 / 指纹过期都要被 check() 抓到
    assert not mod.missing_images(), "缺截图: %s" % mod.missing_images()
    assert mod.load_manifest().get("fingerprint"), "docs/.shots.json 里没有指纹"
    assert not mod.check(verbose=False), (
        "截图与界面不一致（先跑 python3 scripts/shots.py）：%s" % mod.check(verbose=False))

    # 2) 让分组指纹变样，模拟「界面改过但没重拍」，check() 必须报错
    #    1.28.12 起判定按脚本分组（只重拍改动到的页），不再用全量单指纹
    assert mod.load_manifest().get("groups"), "清单里没有分组指纹（旧格式）"
    real_group = mod.group_fingerprint
    try:
        mod.group_fingerprint = lambda script: "0" * 64
        problems = mod.check(verbose=False)
        assert problems, "分组指纹不匹配时 check() 竟然通过了"
        assert any("过期" in p for p in problems), problems
        assert mod.stale_groups(), "过期的截图脚本不该是空的"
        assert mod.stale_images(), "过期的图片名不该是空的"
    finally:
        mod.group_fingerprint = real_group



def test_test_suite_layout():
    """测试代码自身的结构：调度文件要短，用例按主题分模块。

    1.28.2 之前 smoke.py 有 5027 行、gui_smoke.py 有 1690 行，一个文件塞了半个
    测试套件——定位一条断言要翻半屏，评审时也没法只看一块。这里把拆分结果钉住。
    """
    root = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
    tests_dir = os.path.join(root, "tests")

    def line_count(name):
        with open(os.path.join(tests_dir, name), "r", encoding="utf-8") as fh:
            return len(fh.read().splitlines())

    smoke = line_count("smoke.py")
    assert smoke <= 260, "smoke.py 又长回 %d 行：用例请写进 tests/cases/" % smoke
    gui = line_count("gui_smoke.py")
    assert gui <= 140, "gui_smoke.py 又长回 %d 行：场景请写进 tests/gui/" % gui

    cases = [n for n in os.listdir(os.path.join(tests_dir, "cases"))
             if n.endswith(".py") and not n.startswith("__")]
    scenes = [n for n in os.listdir(os.path.join(tests_dir, "gui"))
              if n.endswith(".py") and not n.startswith("_")]
    assert len(cases) >= 10, "tests/cases 模块太少：%s" % cases
    assert len(scenes) >= 10, "tests/gui 场景太少：%s" % scenes

    # 单文件上限：拆完之后每块都该是「一屏能读完」的量级
    for folder in ("cases", "gui"):
        base = os.path.join(tests_dir, folder)
        for name in sorted(os.listdir(base)):
            if not name.endswith(".py"):
                continue
            n = len(open(os.path.join(base, name), encoding="utf-8").read().splitlines())
            assert n <= 700, "%s/%s 有 %d 行，该再按主题拆一次" % (folder, name, n)

    # 调度文件里必须真的在调度，而不是又长出一个 main
    with open(os.path.join(tests_dir, "gui_smoke.py"), encoding="utf-8") as fh:
        gui_src = fh.read()
    assert "SCENES" in gui_src, "gui_smoke.py 应保留场景注册表"
    assert gui_src.count("def run(") == 0, "场景实现不该写回 gui_smoke.py"

    # 每个用例都必须真的注册：没注册的用例等于不存在（1.28.3 就漏过一个）
    import re as _re
    cases_dir = os.path.join(ROOT, "tests", "cases")
    defined = set()
    for name in sorted(os.listdir(cases_dir)):
        if not name.endswith(".py"):
            continue
        with open(os.path.join(cases_dir, name), "r", encoding="utf-8") as fh:
            defined |= set(_re.findall(r"^def (test_\w+)\(", fh.read(), _re.M))
    registered = set(_re.findall(r"\bcheck\(\s*\"[^\"]*\"\s*,\s*(\w+)\)",
                                  open(os.path.join(tests_dir, "smoke.py"),
                                       encoding="utf-8").read()))
    missing = sorted(defined - registered)
    assert not missing, "这些用例没有在 smoke.py 里注册：%s" % missing


def test_architecture():
    """结构守卫：分层依赖、tkinter/print 越界、模块级循环依赖（tools/arch_check.py）。"""
    script = os.path.join(ROOT, "tools", "arch_check.py")
    proc = subprocess.run([sys.executable, script, "--strict"],
                          cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, (proc.stdout[-1500:], proc.stderr[-800:])




def test_platform_primitives_single_source():
    """进程枚举只有平台层一份实现：regress/observers 只做委托，不再自带绑定。"""
    import oseasy_toolkit.regress.observers as O
    from oseasy_toolkit.platform.win import process as P

    src = open(os.path.join(ROOT, "oseasy_toolkit", "regress", "observers.py"),
               encoding="utf-8").read()
    # 只查"绑定/结构体是否还自带"；注释里提到函数名是允许的
    for token in ("CreateToolhelp32Snapshot", "EnumProcesses", "_PE32"):
        assert token not in src, "observers.py 仍自带 Win32 绑定: %s" % token
    assert callable(P.list_processes) and callable(P.process_image_paths)
    assert callable(O.procs) and callable(O.image_paths)
    # 平台层公开原语存在且形状正确（非 Windows 上只检查可调用，不实际枚举）
    import inspect
    assert list(inspect.signature(P.list_processes).parameters) == []
    assert list(inspect.signature(P.process_image_paths).parameters) == []




def test_winapi_shim_delegates():
    """features/patch/winapi.py 只是一层 re-export，类型对象必须与平台层同一个。"""
    from oseasy_toolkit.features.patch import winapi
    from oseasy_toolkit.platform import win

    assert winapi.wintypes is win.wintypes
    assert winapi.IS_WINDOWS == win.IS_WINDOWS
    assert win.wintypes.DWORD is not None



def test_package_scope():
    """打包脚本的收录范围：latest 只含运行代码，不带 docs/tests/截图。"""
    import importlib.util
    path = os.path.join(ROOT, "scripts", "package.py")
    spec = importlib.util.spec_from_file_location("oseasy_package", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    core = list(mod.iter_core_files())
    full = list(mod.iter_files())

    # 入口文件必须在
    for must in ("main.py", "pyproject.toml"):
        assert must in core, must
    assert any(p.startswith("oseasy_toolkit/") for p in core)

    # 非运行内容一律不得进 latest
    for banned in ("docs", "tests", "tools", "scripts"):
        offenders = [p for p in core if p == banned or p.startswith(banned + "/")]
        assert not offenders, "%s 不应进精简包：%r" % (banned, offenders[:5])
    for name in ("README.md", ".gitignore"):
        assert name not in core, "%s 不应进精简包" % name
    icon_prefix = "oseasy_toolkit/app/gui/theme/icons/"
    bad_images = [p for p in core
                  if p.lower().endswith((".png", ".jpg", ".zip"))
                  and not (p.startswith(icon_prefix) and p.endswith(".png"))]
    assert not bad_images, "精简包里不该有图片/压缩包: %r" % bad_images[:5]
    # 主题图标是界面运行资源，必须随精简包分发
    icon_core = [p for p in core if p.startswith(icon_prefix)]
    assert len(icon_core) == 42, len(icon_core)
    # 内置 psutil 的二进制必须进包，否则 Windows 上只剩回落路径（1.44.0）
    pyd = "oseasy_toolkit/vendor/psutil/_psutil_windows.pyd"
    assert pyd in full, pyd
    assert pyd in core, pyd

    # 完整包应覆盖精简包
    assert set(core) <= set(full), set(core) - set(full)

    # 关键运行模块一个都不能少
    for must in ("oseasy_toolkit/app/gui/app.py",
                 "oseasy_toolkit/app/gui/shell/window.py",
                 "oseasy_toolkit/app/gui/dialog/scan.py",
                 "oseasy_toolkit/features/screencast/player.py",
                 "oseasy_toolkit/features/screencast/live.py",
                 "oseasy_toolkit/domain/castproto.py",
                 "oseasy_toolkit/features/unlock/engine.py",
                 "oseasy_toolkit/platform/win/keyboard_unlock.py"):
        assert must in core, must

    # 精简包必须真的比完整包小（防止白名单被放宽成全部）
    assert len(core) < len(full), (len(core), len(full))

    # BUILD-INFO.txt 只能由 build_info() 现生成：再把它当普通文件收录，zip 里就会出现
    # 两个同名条目，解压/读取拿到的是仓库里那份旧版本（1.28.13 前的实际缺陷）。
    assert "BUILD-INFO.txt" not in full, "BUILD-INFO.txt 不能从仓库复制进包"
    assert "BUILD-INFO.txt" not in core, "BUILD-INFO.txt 不能进精简包文件列表"
    info = mod.build_info("9.9.9", ["a"], False).decode("utf-8")
    assert "版本: 9.9.9" in info and "文件数: 1" in info, info[:120]



def test_vendor_psutil():
    """内置 psutil：文件齐全、非 Windows 上明确回落（1.44.0）。"""
    import io

    base = os.path.join(ROOT, "oseasy_toolkit", "vendor", "psutil")
    for name in ("__init__.py", "_psutil_windows.pyd", "_pswindows.py", "LICENSE"):
        assert os.path.isfile(os.path.join(base, name)), name
    text = io.open(os.path.join(base, "LICENSE"), encoding="utf-8").read()
    assert "BSD 3-Clause" in text, text[:60]

    from oseasy_toolkit.platform import psapi
    if os.name != "nt":
        assert psapi.psutil() is None, "非 Windows 上不该加载 Windows 扩展"
        assert psapi.process_rows() == [], psapi.process_rows()


def test_psutil_preferred():
    """有内置 psutil 时优先走它，没有时回落 ctypes（1.44.1）。"""
    from oseasy_toolkit.platform import psapi

    class _Proc(object):
        def __init__(self, pid, name):
            self.info = {"pid": pid, "name": name, "exe": "C:/oe/" + name}
            self.killed = False

        def kill(self):
            self.killed = True

    class _Svc(object):
        def __init__(self, name, status, path):
            self._name, self._status, self._path = name, status, path

        def name(self):
            return self._name

        def status(self):
            return self._status

        def binpath(self):
            return self._path

    class _Fake(object):
        def __init__(self):
            self.procs = [_Proc(11, "MMPC.exe"), _Proc(12, "Student.exe")]

        def process_iter(self, attrs=None):
            return list(self.procs)

        def win_service_get(self, name):
            return _Svc(name, "running", "C:/oe/MMPC.exe")

        def win_service_iter(self):
            return iter([_Svc("MMPC", "running", "C:/oe/MMPC.exe")])

        def virtual_memory(self):
            return type("M", (), {"total": 8 * 1024 ** 3})()

    fake = _Fake()
    psapi.use(fake)
    try:
        assert psapi.process_map() == {"mmpc.exe": [11], "student.exe": [12]}
        assert psapi.exe_map()[11] == "C:/oe/MMPC.exe"
        assert psapi.names() == {"mmpc.exe", "student.exe"}
        ok, detail = psapi.terminate("MMPC.exe")
        assert ok and fake.procs[0].killed, detail
        row = psapi.service("MMPC")
        assert row["running"] and row["binpath"].endswith("MMPC.exe"), row
        assert "MMPC" in psapi.services()
        assert psapi.memory_total() == 8 * 1024 ** 3
        # 服务查询整体改走 psutil：ok=True、msg 为空，说明没起 sc 子进程
        from oseasy_toolkit.platform.win import scm
        ok2, info, msg = scm.query("MMPC")
        assert ok2 and info["running"] and msg == "", (ok2, info, msg)
        assert scm.binary_path("MMPC").endswith("MMPC.exe")
    finally:
        psapi.use(None)


def test_doc_structure():
    """文档结构：README 主章节连续、引用的截图存在、当前版本有记录。

    1.42.1 起取消内部的 § 编号：README 使用连通的主章节号，CHANGELOG 使用版本号。
    因此不再要求两份文档的编号互相引用，只守住三条可机械校验的事实。
    """
    import io
    import re

    readme = io.open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    chan = io.open(os.path.join(ROOT, "docs", "CHANGELOG.md"), encoding="utf-8").read()

    heads = [int(n) for n in re.findall(r"^## (\d+)\. ", readme, re.M)]
    assert heads == list(range(1, len(heads) + 1)), heads
    assert "§" not in readme, "README 不应再出现 § 编号"

    shots = re.findall(r"\]\((docs/screenshot-[^)\s]+\.png)\)", readme)
    assert len(shots) >= 20, len(shots)
    for name in shots:
        assert os.path.isfile(os.path.join(ROOT, name)), name

    from oseasy_toolkit.config.version_info import VERSION
    assert VERSION in chan, "当前版本 %s 未写入变更日志" % VERSION


def test_ci_assets():
    """CI 资产自检：工作流能解析、只用 pwsh、脚本无 BOM 隐患。

    这份工作流要在别人的私有仓库里跑，本机验不了 GitHub 侧行为，
    所以至少把「文件结构 + YAML 可解析 + shell 是 pwsh」钉死：
    pwsh 默认按 UTF-8 读 .ps1，脚本里的中文才不会乱码（Windows PowerShell
    5.1 无 BOM 时按 ANSI 读，中文匹配会失效）。
    """
    import json

    wf = os.path.join(ROOT, ".github", "workflows", "mmpc-e2e-probe.yml")
    assert os.path.isfile(wf), wf
    text = open(wf, encoding="utf-8").read()
    try:
        import yaml
    except ImportError:
        yaml = None
    if yaml is not None:
        doc = yaml.safe_load(text)
        assert doc["jobs"], doc
        job = doc["jobs"]["probe"]
        assert job["runs-on"].startswith("windows"), job["runs-on"]
        assert job["defaults"]["run"]["shell"] == "pwsh", job["defaults"]
        names = [s.get("name", "") for s in job["steps"]]
        assert any("端到端探测" in n for n in names), names
    # 关键约定（不依赖 yaml 也能查）
    for must in ("workflow_dispatch", "scripts/ci/mmpc_e2e.ps1", "actions/upload-artifact"):
        assert must in text, must
    assert "shell: pwsh" in text

    script = os.path.join(ROOT, "scripts", "ci", "mmpc_e2e.ps1")
    assert os.path.isfile(script), script
    body = open(script, "rb").read()
    assert not body.startswith(b"\xef\xbb\xbf"), "ps1 不要带 BOM：由 pwsh 按 UTF-8 读"
    raw = body.decode("utf-8")
    for must in ("sc.exe create", "Get-NetUDPEndpoint", "--probe",
                 "--py-exe", "GITHUB_STEP_SUMMARY", "AllowServiceFailure"):
        assert must in raw, must
    # 端口范围必须加引号，否则 PowerShell 会把 8000-9100 当减法算
    assert '-LocalPort "8000-9100"' in raw
    # $args 是 PowerShell 的保留自动变量，脚本里不能用作自己的变量名
    assert "$args =" not in raw

    fake = os.path.join(ROOT, "scripts", "ci", "fake_target.py")
    assert os.path.isfile(fake), fake
    ast.parse(open(fake, encoding="utf-8").read(), feature_version=(3, 8))

    push = os.path.join(ROOT, "scripts", "ci", "push_workflow.sh")
    assert os.path.isfile(push), push
    sh = open(push, encoding="utf-8").read()
    # 令牌只能从环境变量来，不能硬编码；也不能出现在命令行参数里
    assert "GITHUB_TOKEN" in sh
    assert "ghp_" not in sh and "github_pat_" not in sh
    assert "http.extraheader" in sh



def test_no_undefined_globals():
    """静态检查：模块里不能有「用了但没定义」的全局名（专抓漏 import）。

    这条是真出过事：OtherTab 重写时漏了 `import time`，自动监听线程第一次循环就
    NameError 死掉，播放器永远拉不起来，界面上只留一行「内部错误」。
    """
    res = subprocess.run([sys.executable,
                          os.path.join(ROOT, "tools", "check_undefined.py")],
                         capture_output=True, text=True)
    assert res.returncode == 0, (res.stdout or "") + (res.stderr or "")





def test_config_package():
    """配置集中化：版本/标题/安装目录/间隔/限值都从 config 取，且与旧入口是同一份。"""
    import datetime
    import io
    import re

    from oseasy_toolkit import version
    from oseasy_toolkit.app.gui import constants
    from oseasy_toolkit.config import app_info, limits, oseasy, paths, timings, ui
    from oseasy_toolkit.core import ospaths
    from oseasy_toolkit.features.preferences import timing as pref_timing
    from oseasy_toolkit.platform.win import dpi

    # ---- 版本号唯一来源：pyproject / version.py / app_info 三处必须一致 ----
    text = io.open(os.path.join(ROOT, "pyproject.toml"), encoding="utf-8").read()
    found = re.search(r"^\s*version\s*=\s*\"([^\"]+)\"", text, re.M)
    assert found, "pyproject.toml 里找不到 version"
    assert found.group(1) == app_info.VERSION == version.__version__, (
        found.group(1), app_info.VERSION, version.__version__)
    assert version.BUILD == app_info.APP_NAME
    # 版本日期要是合法日期，且不能写成未来（发版日期写错是常见笔误）
    day = datetime.datetime.strptime(app_info.VERSION_DATE, "%Y-%m-%d").date()
    assert day <= datetime.date.today(), app_info.VERSION_DATE
    assert app_info.version_tuple() == tuple(int(x) for x in app_info.VERSION.split("."))

    # ---- 标题/尺寸/快捷键：改文案只动 config ----
    assert app_info.APP_NAME in app_info.title()
    assert app_info.VERSION in app_info.title()
    assert app_info.AUTHOR and app_info.PROJECT_URL.startswith("http")
    assert app_info.DISCLAIMER.strip() and app_info.USAGE_NOTICE.strip()
    assert constants.TITLE == app_info.title()
    assert constants.WINDOW_SIZE == ui.WINDOW_SIZE
    assert constants.MIN_SIZE == ui.MIN_SIZE
    assert constants.SHORTCUTS is ui.SHORTCUTS, "快捷键表不能各存一份"

    # ---- 安装目录：必须是规范 Windows 路径（历史 bug：单反斜杠被当转义） ----
    for path in oseasy.DEFAULT_INSTALL_DIRS:
        assert not any(ord(ch) < 32 for ch in path), repr(path)
        assert path[1:3] == ":\\", path
        assert path.endswith(oseasy.INSTALL_DIRNAME), path
    assert ospaths.DEFAULT_INSTALL_DIRS is oseasy.DEFAULT_INSTALL_DIRS
    assert ospaths.PREFERRED_INSTALL_DIR is oseasy.PREFERRED_INSTALL_DIR
    assert ospaths.SKIN_DIRNAME == oseasy.SKIN_DIRNAME
    base = oseasy.PREFERRED_INSTALL_DIR
    assert ospaths.core_conf_candidates(base)[0] == os.path.join(
        base, oseasy.SKIN_DIRNAME, oseasy.CORE_CONF_NAME)
    assert ospaths.core_conf_path(base, isfile=lambda p: False).endswith(oseasy.CORE_CONF_NAME)
    # 设备路径要能被 CreateFile 用：\\\\.\\Name
    for dev in (oseasy.DEVICE_NETLIMIT, oseasy.DEVICE_USBFLT, oseasy.DEVICE_KBD):
        assert dev.startswith(chr(92) * 2 + "." + chr(92)), repr(dev)

    # ---- 间隔默认值：config 与运行时入口是同一张表，不是各存一份 ----
    assert pref_timing.SPECS is timings.SPECS
    assert pref_timing.Spec is timings.Spec
    assert pref_timing.SECTION == timings.SECTION == "timing"
    assert len({spec.key for spec in timings.SPECS}) == len(timings.SPECS), "键名重复"
    for spec in timings.SPECS:
        assert spec.unit in ("ms", "s"), spec.unit
        assert spec.key.endswith("_" + spec.unit), spec.key
        assert spec.lo < spec.default <= spec.hi, (spec.key, spec.default)
        assert spec.label.strip() and spec.note.strip(), spec.key

    # ---- SYSTEM Agent 投放默认值：解释器路径必须可直接用于 CreateProcess ----
    from oseasy_toolkit.config import agent as agent_cfg
    py_exe = agent_cfg.PY_EXE_DEFAULT
    assert not any(ord(ch) < 32 for ch in py_exe), repr(py_exe)
    assert py_exe[1:3] == ":\\" and py_exe.lower().endswith(".exe"), py_exe
    assert agent_cfg.TARGET_MODE_DEFAULT in agent_cfg.MODE_CHOICES
    assert agent_cfg.INTERP_DEFAULT and not agent_cfg.PS_FALLBACK_DEFAULT
    for port in (agent_cfg.HTTP_PORT_DEFAULT, agent_cfg.REV_PORT_DEFAULT,
                 agent_cfg.WAIT_S_DEFAULT):
        assert str(int(port)) == port, port
    # 配置包的 __all__ 要把每个子模块都列上（漏一个就等于新加的配置没人知道）
    import oseasy_toolkit.config as config_pkg
    on_disk = {name[:-3] for name in os.listdir(os.path.dirname(config_pkg.__file__))
               if name.endswith(".py") and name != "__init__.py"}
    assert on_disk == set(config_pkg.__all__), (on_disk ^ set(config_pkg.__all__))

    # ---- 限值/路径 ----
    assert limits.LOG_TRIM_CHUNK < limits.LOG_MAX_LINES <= 100000
    assert 20 <= limits.HINT_MAX_CHARS <= 400
    assert limits.HINT_RESTORE_MS >= 100
    assert limits.LOG_SUB_HEIGHT < limits.LOG_PANEL_HEIGHT
    assert paths.LOG_DIRNAME == "logs"
    assert paths.log_dir("/tmp/x") == os.path.join("/tmp/x", "logs")
    assert paths.OUTPUT_DIRNAME and paths.DIST_DIRNAME
    assert dpi.ENV_SWITCH == paths.NO_DPI_ENV, "同一个开关不能有两个名字"
    assert paths.SCREENSHOT_ENV not in (paths.CACHE_ENV, paths.NO_DPI_ENV)
    old = os.environ.get(paths.CACHE_ENV)
    os.environ[paths.CACHE_ENV] = "/tmp/oseasy-cache-test"
    try:
        assert paths.cache_dir() == "/tmp/oseasy-cache-test"
    finally:
        if old is None:
            os.environ.pop(paths.CACHE_ENV, None)
        else:
            os.environ[paths.CACHE_ENV] = old




def test_tooltips_tables():
    """悬停说明表：页签/页面/分组/控件类四层齐全，且每句都是正经说明。"""
    from oseasy_toolkit.app.gui import constants
    from oseasy_toolkit.config import tooltips as T

    pages = {spec[0] for spec in constants.TAB_SPECS}
    assert set(T.PAGES) == pages, (set(T.PAGES) ^ pages)
    assert set(T.HINTS) == pages, (set(T.HINTS) ^ pages)
    # 每个页签（外层 11 + 内层 12）都要有说明，否则悬停页签会没反应
    for _attr, _cls, title in constants.TAB_SPECS:
        assert title in T.TABS, title
    assert len(T.TABS) >= 20, len(T.TABS)

    # 每句说明：非空、不是把控件名回声一遍、不超长
    for page, table in T.HINTS.items():
        for key, val in table.items():
            assert val.strip(), (page, key)
            assert val.strip() != key.strip(), "回声式说明没有意义: %s" % key
            assert len(val) <= 200, (page, key, len(val))
            assert not key.strip() != key, "键名不要带首尾空格: %r" % key
    for table in (T.GROUPS, T.BY_CLASS, T.MENU, T.PAGES):
        for key, val in table.items():
            assert val.strip(), key
            assert len(val) <= 200, (key, len(val))

    # 分组兜底要够用：页面上有 40 多个分组，少一个就有一块区域没说明
    assert len(T.GROUPS) >= 30, len(T.GROUPS)
    # 交互控件的四类兜底都要在（否则对话框里的新控件会没说明）
    for cls in ("TButton", "TEntry", "TCombobox", "Treeview", "Text", "TNotebook"):
        assert cls in T.BY_CLASS, cls
    # 抽查关键项，防止以后被误删
    for page, key in (("teacher", "启动"), ("capture", "开始抓包"),
                      ("unlock", "键盘放行一次"),
                      ("patch", "自动 Patch（全部内存补丁）"),
                      ("oseasy_config", "重启 MMPC 服务")):
        assert key in T.HINTS[page], (page, key)
    for key in ("文件", "帮助", "退出", "关于", "快捷键一览", "诊断信息（可复制）"):
        assert key in T.MENU, key




def test_tooltips_no_ambiguity():
    """悬停说明表：不能有重复键，跨页重名的分组必须有按页覆盖。"""
    import ast
    import io

    from oseasy_toolkit.config import tooltips as T

    path = os.path.join(ROOT, "oseasy_toolkit", "config", "tooltips.py")
    tree = ast.parse(io.open(path, encoding="utf-8").read())
    for node in ast.walk(tree):
        if not isinstance(node, ast.Dict):
            continue
        keys = [k.value for k in node.keys
                if isinstance(k, ast.Constant) and isinstance(k.value, str)]
        dup = sorted({k for k in keys if keys.count(k) > 1})
        # 重复键会被后者静默覆盖：曾经「下载」写了两条，前一条永远不生效
        assert not dup, "tooltips.py 第 %d 行有重复键：%s" % (node.lineno, dup)

    # 分组名跨页重名时必须有 GROUP_OVERRIDES，否则悬停会显示另一个页面的说明
    page_groups = {}
    for page, hints in T.HINTS.items():
        pass
    for page, table in T.GROUP_OVERRIDES.items():
        assert page in T.HINTS, page
        for key in table:
            assert key in T.GROUPS, (page, key)
    # 解锁页与配置页都有「网络」分组：两页的说明必须不同且都在覆盖表里
    assert "网络" in T.GROUP_OVERRIDES["unlock"]
    assert "网络" in T.GROUP_OVERRIDES["oseasy_config"]
    assert (T.GROUP_OVERRIDES["unlock"]["网络"]
            != T.GROUP_OVERRIDES["oseasy_config"]["网络"])


def test_startup_log():
    """启动日志：每行带本步与累计、关闭时一字不发、导入账本给的是自身耗时。"""
    import io

    from oseasy_toolkit.app import startup

    buf = io.StringIO()
    log = startup.StartupLog(enabled=True, stream=buf)
    log.banner("OsEasy-ToolKit 测试启动", ["Python 测试"])
    log.begin("载入界面层")
    log.mark("子步骤", indent=1)
    log.end("完成")
    log.took("建页 挂载", 0.0123, indent=1)
    log.summary()

    text = buf.getvalue()
    assert "OsEasy-ToolKit 测试启动" in text, text
    assert "-> 载入界面层" in text and "<- 载入界面层（完成）" in text, text
    assert "12.3 ms" in text, text
    assert "累计" in text and "启动完成" in text and "最慢" in text, text
    assert [row[0] for row in log.rows()] == ["子步骤", "载入界面层", "建页 挂载"], \
        log.rows()

    # 关闭时一个字都不写：输出被重定向到管道/文件时不能冒出日志
    quiet = io.StringIO()
    off = startup.StartupLog(enabled=False, stream=quiet)
    off.banner("x")
    off.begin("y")
    off.mark("z")
    off.end()
    off.summary()
    assert quiet.getvalue() == ""

    # 中文按两列算，表格才不会歪
    assert startup.display_width("中文abc") == 7
    assert startup.pad("中", 4) == "中  "

    # 开关优先级：显式关 > 显式开 > 有没有控制台
    for key, expect in (("OSEASY_NO_STARTUP_LOG", False),
                        ("OSEASY_STARTUP_LOG", True)):
        os.environ[key] = "1"
        try:
            assert startup.StartupLog(stream=io.StringIO()).enabled is expect, key
        finally:
            os.environ.pop(key, None)

    # 导入账本：装得上、还原得掉、记得到「自身耗时」
    import importlib
    import sys as _sys

    before = list(_sys.meta_path)
    token = startup.track_imports(prefix="")
    try:
        assert _sys.meta_path != before, "计时器没装上"
        importlib.reload(importlib.import_module("colorsys"))
    finally:
        startup.untrack_imports(token)
    assert _sys.meta_path == before, "meta_path 没还原"
    assert "colorsys" in token["book"].rows, list(token["book"].rows)[:5]
    rows = startup.slow_imports(token, limit=5, min_ms=0.0)
    assert rows and all(isinstance(ms, float) for _name, ms in rows), rows


def test_startup_lazy_imports():
    """启动只导入当前页：导窗口模块不许顺带导页面，pages 包自己也不许一次导全。"""
    import subprocess

    def run(code):
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT,
                             capture_output=True, text=True, timeout=180)
        assert out.returncode == 0, out.stderr[-800:]
        return out.stdout.strip()

    bad = run("import sys;"
              "import oseasy_toolkit.app.gui.shell.window;"
              "print(','.join(sorted(m for m in sys.modules"
              " if m.startswith('oseasy_toolkit.app.gui.pages.'))))")
    assert bad == "", bad

    pkg = run("import sys;"
              "import oseasy_toolkit.app.gui.pages;"
              "print(','.join(sorted(m for m in sys.modules"
              " if m.startswith('oseasy_toolkit.app.gui.pages.'))))")
    assert pkg == "", pkg

    # 惰性不等于拿不到：按名字取仍然要能导入那一个模块
    assert run("from oseasy_toolkit.app.gui.pages import MountTab;"
               "print(MountTab.__name__)") == "MountTab"
