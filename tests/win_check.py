# -*- coding: utf-8 -*-
"""Windows 冒烟（GitHub Actions 用）：只跑不依赖 GUI / 抓包驱动的纯逻辑检查。

为什么单独一个脚本：tests/smoke.py 里有大量用例需要 Linux 路径、xvfb 或抓包驱动，
在 windows-latest 上会红一片，看不出真问题。这里只挑「Windows 上也必须过」的那些：

  1. 全量编译（语法/缩进问题，最便宜也最常出错）
  2. main.py --selftest（页签与命令目录结构）
  3. 分层门禁 + 未定义名（架构不退化）
  4. 远端执行四条（真部署/真子进程/真取结果）—— 这条在 Windows 上意义更大，
     因为它跑的就是目标端将来要跑的那条链路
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


def step(name, fn):
    print("== %s" % name, flush=True)
    fn()
    print("   ok", flush=True)


def check_compile():
    ok = compileall.compile_dir(os.path.join(ROOT, "oseasy_toolkit"),
                                quiet=1, force=True)
    ok = compileall.compile_file(os.path.join(ROOT, "main.py"), quiet=1,
                                 force=True) and ok
    assert ok, "有文件编译不过"


def check_selftest():
    out = subprocess.run([sys.executable, os.path.join(ROOT, "main.py"), "--selftest"],
                         cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = out.stdout.decode("utf-8", "replace")
    assert out.returncode == 0, text[-800:]
    assert "selftest OK" in text, text[-400:]


def check_arch():
    for script, token in (("tools/arch_check.py", "违规"),
                          ("tools/check_undefined.py", "有问题")):
        out = subprocess.run([sys.executable, os.path.join(ROOT, script)]
                             + (["--strict"] if "arch" in script else []),
                             cwd=ROOT, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT)
        text = out.stdout.decode("utf-8", "replace")
        assert out.returncode == 0, text[-600:]
        assert token in text, text[-300:]


def check_remote():
    from cases import remote_exec as R
    R.test_remote_task_roundtrip()
    R.test_remote_bundle_contents()
    R.test_remote_executor_local()
    R.test_remote_executor_over_agent()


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
    assert proc.returncode == 0, proc.stdout.decode("utf-8", "replace")[-600:]
    res = T.read_json(out_path)
    assert res.get("rc") == 0, res
    assert "selftest OK" in (res.get("stdout") or ""), res.get("stdout", "")[-300:]


def main():
    step("compileall", check_compile)
    step("main.py --selftest", check_selftest)
    step("arch/undefined", check_arch)
    step("remote exec (4)", check_remote)
    step("main.py remote-run", check_remote_run_cli)
    print("WIN CHECK OK")


if __name__ == "__main__":
    main()

