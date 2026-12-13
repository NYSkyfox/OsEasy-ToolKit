# -*- coding: utf-8 -*-
"""SYSTEM Agent 投放的默认值：目标端解释器、端口、等待与回退策略。

为什么单独一个文件：这些默认值原来散在 app/gui/pages/mmpc9030/agent/tab.py 的
构造函数里（"8080" / "4444" / "120" / "auto" / "PowerShell"），机房里每台机器都装
一样的 python，改一次默认值要改代码并重新打包；搬到 config 之后只改这一个文件。

与 preferences 的分工：config 是**出厂默认值**，用户改过的值存 prefs.json（键名见
每项的说明），启动时 prefs 优先、没有才用这里的值——所以升级不会覆盖现场填的值。
"""

#: 目标机 python 的绝对路径（prefs 键 py_exe）。
#: 客观事实：机房镜像统一把 Python 3.8 装在 Administrator 的 LocalAppData 下，
#: 而 SYSTEM 账户解析不到用户目录，也不一定继承 PATH，所以必须给绝对路径。
PY_EXE_DEFAULT = ("C:\\Users\\Administrator\\AppData\\Local\\Programs\\Python\\Python38\\python.exe")

#: 目标端模式（prefs 键 mode）：PowerShell 兼容性最好；Python 用来绕开 powershell 报毒
TARGET_MODE_DEFAULT = "PowerShell"

#: 「目标端模式」下拉可选值
MODE_CHOICES = ("PowerShell", "Python")

#: 解释器命令（prefs 键 interp）：仅 Python 模式用；auto = 按 python / py -3 / python3 依次试
INTERP_DEFAULT = "auto"

#: 首选方式失败时是否回退 PowerShell（prefs 键 ps_fallback）。
#: 默认关：换 Python 模式就是为了绕开 powershell 报毒，兜底里带 powershell 会把同样的
#: 拦截请回来，需要时再手动勾。
PS_FALLBACK_DEFAULT = False

#: 脚本分发用的本机 HTTP 端口（prefs 键 http_port，可留空表示自动挑）
HTTP_PORT_DEFAULT = "8080"

#: 反连监听端口（prefs 键 rev_port）
REV_PORT_DEFAULT = "4444"

#: 等待目标回连的秒数（prefs 键 wait_s）
WAIT_S_DEFAULT = "120"

#: 载荷目录（相对仓库根）：第三方 PoC / 工具放这里，不随包内置
PAYLOAD_DIR = "tools/payloads"

#: 借 CVE-2026-69451 提权用的 PoC 文件名（来源见 docs/CHANGELOG.md 的 1.28.7 条目）
FASTPROX_POC = "fastprox_eop.exe"

#: 「SYSTEM 执行」对话框里的默认命令（先用它验证提权是否成功）
ELEV_DEFAULT_CMD = "whoami"


__all__ = ["PY_EXE_DEFAULT", "TARGET_MODE_DEFAULT", "MODE_CHOICES", "INTERP_DEFAULT",
           "PS_FALLBACK_DEFAULT", "HTTP_PORT_DEFAULT", "REV_PORT_DEFAULT",
           "WAIT_S_DEFAULT",
           "PAYLOAD_DIR", "FASTPROX_POC", "ELEV_DEFAULT_CMD"]
