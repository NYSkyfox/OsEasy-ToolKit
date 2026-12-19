# -*- coding: utf-8 -*-
"""Windows 冒烟（GitHub Actions 用）：只跑不依赖 GUI / 抓包驱动的纯逻辑检查。

为什么单独一个脚本：tests/smoke.py 里有大量用例需要 Linux 路径、xvfb 或抓包驱动，
在 windows-latest 上会红一片，看不出真问题。这里只挑「Windows 上也必须过」的那些：

  1. 全量编译（语法/缩进问题，最便宜也最常出错）
  2. main.py --selftest（页签与命令目录结构）
  3. 分层门禁 + 未定义名（架构不退化）
  4. 远端执行四条（真部署/真子进程/真取结果）—— 这条在 Windows 上意义更大，
     因为它跑的就是目标端将来要跑的那条链路
  5. Windows 内置 GDI/GDI+ 缩略图抓屏（不依赖 ffmpeg/Pillow）
"""
from __future__ import annotations

import compileall
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for _path in (os.path.join(ROOT, "tests"), ROOT):
    if _path not in sys.path:
        sys.path.insert(0, _path)


def _summary(text):
    """把关键信息写进 GitHub 的 step summary。

    为什么需要：Actions 的 job 日志要 admin 权限才读得到，而 step summary 会显示在
    run 页面上（无需鉴权）。失败时把 traceback 写进去，排查不用再猜。
    """
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        return
    try:
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(text + chr(10))
    except OSError:
        pass


def step(name, fn):
    print("== %s" % name, flush=True)
    _summary("### %s" % name)
    try:
        fn()
    except BaseException:
        import traceback
        _summary("```" + chr(10) + traceback.format_exc()[-4000:] + chr(10) + "```")
        raise
    _summary("ok")
    print("   ok", flush=True)


def check_compile():
    ok = compileall.compile_dir(os.path.join(ROOT, "oseasy_toolkit"),
                                quiet=1, force=True)
    ok = compileall.compile_file(os.path.join(ROOT, "main.py"), quiet=1,
                                 force=True) and ok
    assert ok, "有文件编译不过"


def _decode(raw):
    """Windows 控制台是 GBK：先按系统首选编码解，再退回 UTF-8（否则中文全是替换符）。"""
    import locale
    for enc in (locale.getpreferredencoding(False), "gbk", "utf-8"):
        if not enc:
            continue
        try:
            return (raw or b"").decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return (raw or b"").decode("utf-8", "replace")


def check_selftest():
    out = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), "--selftest"],
                         cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = _decode(out.stdout)
    assert out.returncode == 0, text[-800:]
    assert "selftest OK" in text, text[-400:]


def _run_tool(script, extra=()):
    out = subprocess.run([sys.executable, os.path.join(ROOT, script)] + list(extra),
                         cwd=ROOT, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT)
    text = _decode(out.stdout)
    # 只认退出码：中文在 Windows 控制台里可能被代码页截断，不该由文案决定成败
    assert out.returncode == 0, text[-800:]
    return text


def check_arch():
    _run_tool("tools/arch_check.py", ("--strict",))


def check_undefined():
    _run_tool("tools/check_undefined.py")


def check_student_capture():
    """Windows 自带 GDI/GDI+ 抓屏必须产出 64×64 JPEG，且 screen_jpeg 默认走它。"""
    if os.name != "nt":
        print("  (非 Windows，跳过；由 GitHub Actions windows-latest 验证)", flush=True)
        return
    from oseasy_toolkit.features.proto9003.screen_win import capture_desktop_jpeg
    data = capture_desktop_jpeg(64)
    assert data and data[:2] == b"\xff\xd8" and data[-2:] == b"\xff\xd9", \
        "内置 GDI/GDI+ 抓屏未返回 JPEG（桌面会话是否不可见？）"
    # 从 SOF 段解析实际尺寸，确认是按请求边长缩放后的 64×64
    i = 2
    size = None
    while i + 5 <= len(data):
        if data[i] != 0xFF:
            break
        marker = data[i + 1]
        if marker in (0xD8, 0xD9):
            i += 2
            continue
        seglen = (data[i + 2] << 8) | data[i + 3]
        if marker in (0xC0, 0xC1, 0xC2, 0xC3):
            size = ((data[i + 5] << 8) | data[i + 6],
                    (data[i + 7] << 8) | data[i + 8])
            break
        i += 2 + seglen
    assert size == (64, 64), "内置抓屏 JPEG 尺寸不是 64×64：%r" % (size,)

    from oseasy_toolkit.features.proto9003 import student as S
    cli = S.StudentClient(S.StudentOptions(
        server="127.0.0.1:1", jpeg_path=None, ffmpeg_path=None),
        on_log=lambda *_a, **_k: None)
    try:
        live = cli.screen_jpeg(64)
        assert live and live[:2] == b"\xff\xd8", "screen_jpeg 未返回 JPEG"
    finally:
        cli.stop()


def _load_remote_cases():
    """按文件路径加载用例，绕开 tests/cases/__init__.py。

    那个 __init__ 会把**全部**用例模块都导进来（含只适用于 Linux 的依赖：netns、
    抓包后端等），在 windows-latest 上会直接 ImportError —— 这不是被测代码的问题，
    而是导入方式的问题。
    """
    import importlib.util
    path = os.path.join(ROOT, "tests", "cases", "remote_exec.py")
    spec = importlib.util.spec_from_file_location("oe_win_remote_exec", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _remote_case(name):
    R = _load_remote_cases()
    getattr(R, name)()


def check_remote_task():
    _remote_case("test_remote_task_roundtrip")


def check_remote_bundle():
    _remote_case("test_remote_bundle_contents")


def check_remote_local():
    _remote_case("test_remote_executor_local")


def check_remote_agent():
    _remote_case("test_remote_executor_over_agent")


def check_remote_run_cli():
    """远端入口本身：写一个任务文件，用 CLI 跑一遍并检查结果 JSON。"""
    from oseasy_toolkit.features.remote import task as T
    work = tempfile.mkdtemp(prefix="oe_wintask_")
    task_path = os.path.join(work, T.TASK_FILE)
    out_path = os.path.join(work, T.RESULT_FILE)
    T.write_json(task_path, T.make_task(["selftest"]))
    proc = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"),
                           "remote-run", task_path, "--out", out_path],
                          cwd=ROOT, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
    assert proc.returncode == 0, _decode(proc.stdout)[-600:]
    res = T.read_json(out_path)
    assert res.get("rc") == 0, res
    assert "selftest OK" in (res.get("stdout") or ""), res.get("stdout", "")[-300:]


#: 检查项：名字 → 函数。workflow 把它拆成独立步骤，失败时能从 API 看出是哪一项
STEPS = (
    ("compile", check_compile),
    ("selftest", check_selftest),
    ("arch", check_arch),
    ("undefined", check_undefined),
    ("student-capture", check_student_capture),
    ("remote-task", check_remote_task),
    ("remote-bundle", check_remote_bundle),
    ("remote-local", check_remote_local),
    ("remote-agent", check_remote_agent),
    ("remote-cli", check_remote_run_cli),
)


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    only = ""
    if "--only" in argv:
        idx = argv.index("--only")
        only = argv[idx + 1] if idx + 1 < len(argv) else ""
    if only:
        table = dict(STEPS)
        if only not in table:
            print("未知检查项 %r（可选：%s）" % (only, "、".join(table)), flush=True)
            return 2
        step(only, table[only])
        print("WIN CHECK OK (%s)" % only)
        return 0
    for name, fn in STEPS:
        step(name, fn)
    print("WIN CHECK OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
