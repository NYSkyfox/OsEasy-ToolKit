# -*- coding: utf-8 -*-
"""Python 模式诊断：在目标机的 SYSTEM 上下文里探测解释器，并把结果**回传**本机。

为什么需要它
------------
`kill3.bat` 由 9030 服务以 SYSTEM 身份执行，与用户在桌面开的 cmd 至少有四处差异：

  ① 服务的 PATH 是它启动那一刻的快照（python 装得比服务晚 → 看不见）；
  ② 32 位进程访问 C:\\Program Files 会被 WOW64 重定向到 (x86)；
  ③ Install Now 默认 per-user（%LOCALAPPDATA%\\Programs\\Python）或 Store 别名；
  ④ AppLocker/WDAC 拦 python.exe（能看到文件，但一执行就「拒绝访问」）。

早期版本把诊断结果写在目标机的 txt 里，需要人工去那台机器上翻文件——机房里不现实。
这里改成：探测脚本由本机 HTTP 分发（复用 ScriptServer），目标机执行完把结果
base64 后 POST 回本机的收集端口，本机拿到原文后自动判读，界面直接给结论。

为什么用 PowerShell 而不是 python 去做探测：探测的目的就是查 python 为什么
跑不起来，自然不能依赖 python；而 PS 模式在这些机器上已验证可用。

脚本与回传内容全部走 ASCII/base64：目标机控制台是 GBK，中文在 .ps1/.bat 里
会乱码（校方已明确要求 bat 必须全英文），base64 传输不受任何代码页影响。
"""
from __future__ import annotations

import base64
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from oseasy_toolkit.features.agent.listener import free_port
from oseasy_toolkit.features.agent.script_server import ScriptServer
from oseasy_toolkit.features.agent.templates import build_agent_cmd3

#: 探测脚本在脚本服务上的路径
PROBE_SCRIPT_PATH = "/pyprobe.ps1"
#: 结果回传路径（POST，body = base64(UTF-8 报告)）
REPORT_PATH = "/pyprobe/report"
#: 回传内容上限：报告只有几十行，8 KB 足够；超出直接丢弃，避免被灌大包
MAX_REPORT_BYTES = 8192

URL_TOKEN = "__OE_REPORT_URL__"

# 注意：这是要发到目标机的脚本，必须**纯 ASCII**。
# 内容用 .replace() 注入，不用 % 格式化（PS 代码里 % 不常见，但 $_/$() 很多，
# 用 % 格式化迟早踩坑）。
PROBE_PS = r"""$ErrorActionPreference = 'SilentlyContinue'
$out = New-Object System.Collections.ArrayList
function A($k, $v) { [void]$out.Add($k + '=' + (([string]$v).Trim() -replace "\r?\n", ' | ')) }

A 'WHOAMI'      (cmd /c whoami 2>&1)
A 'IS64PROC'    ([Environment]::Is64BitProcess)
A 'OS64'        ([Environment]::Is64BitOperatingSystem)
A 'ARCH'        $env:PROCESSOR_ARCHITECTURE
A 'ARCHWOW'     $env:PROCESSOR_ARCHITEW6432
A 'PF'          $env:ProgramFiles
A 'PF64'        $env:ProgramW6432
A 'WHERE_PYTHON' (cmd /c "where python 2>&1")
A 'WHERE_PY'     (cmd /c "where py 2>&1")
A 'PY_V'         (cmd /c "python -V 2>&1")
A 'PY3_V'        (cmd /c "py -3 -V 2>&1")
A 'DIR_PF64'     (((Get-ChildItem -Path ($env:ProgramW6432 + '\Python*') -Name) -join ';'))
A 'DIR_C'        (((Get-ChildItem -Path 'C:\Python*' -Name) -join ';'))
A 'REG_INSTALL'  (((Get-ChildItem 'HKLM:\SOFTWARE\Python\PythonCore' | ForEach-Object { $_.PSChildName + '=' + (Get-ItemProperty ($_.PSPath + '\InstallPath')).'(default)' }) -join ';'))
A 'ENV_PATH'     $env:PATH
A 'REG_PATH'     ((Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Environment').Path)

$text = $out -join "`r`n"
$b64 = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
$wc = New-Object Net.WebClient
$wc.Proxy = $null          # labs often set a system proxy; keep the callback direct
try { $wc.UploadString('__OE_REPORT_URL__', $b64) } catch { }
"""


def build_probe_script(report_url):
    """生成目标端探测脚本（ASCII 字节）。"""
    text = PROBE_PS.replace(URL_TOKEN, str(report_url))
    return text.encode("ascii")


def build_probe_cmd3(http_host, http_port, path=PROBE_SCRIPT_PATH):
    """拉起探测脚本的命令行——与 PowerShell 版 Agent 同一条链路。"""
    return build_agent_cmd3(http_host, http_port, path)


class _ReportHandler(BaseHTTPRequestHandler):
    """接收目标机回传的诊断报告（base64 文本）。"""

    def _take(self, raw):
        owner = getattr(self.server, "owner", None)
        ok = False
        try:
            if raw and len(raw) <= MAX_REPORT_BYTES:
                text = base64.b64decode(raw).decode("utf-8", "replace")
                if owner is not None:
                    owner._deliver(text)
                ok = True
        except Exception:
            ok = False
        return ok

    def do_POST(self):  # noqa: N802
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            length = 0
        body = self.rfile.read(length) if 0 < length <= MAX_REPORT_BYTES else b""
        ok = self._take(body)
        self.send_response(200 if ok else 400)
        self.send_header("Content-Length", "2")
        self.end_headers()
        try:
            self.wfile.write(b"OK" if ok else b"NO")
        except Exception:
            pass

    def do_GET(self):  # noqa: N802
        # WebClient.UploadString 走 POST；GET 分支只为排错时用浏览器直接看
        ok = self._take(b"")
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        try:
            self.wfile.write(b"OK")
        except Exception:
            pass

    def log_message(self, fmt, *args):
        pass


class PyProbe(object):
    """一次「探测目标机 Python」的完整过程：分发脚本 → 收报告 → 判读。

    生命周期与 AgentSession 类似：start() 建两个服务，cmd3() 取命令行，
    wait() 等结果，stop() 回收。报告文本放在 .report，判读结果由 interpret() 给出。
    """

    def __init__(self, bind="0.0.0.0", timeout=25.0, on_log=None):
        self.bind = bind
        self.timeout = float(timeout)
        self.on_log = on_log or (lambda text, tag="info": None)
        self.script_srv = None
        self.collector = None
        self.http_port = 0
        self.report_port = 0
        self.report = None
        #: 目标机是否真的把探测脚本下载走了——用于区分「PS 没跑起来」与
        #: 「脚本跑了但回连被拦」，这两种的处置完全不同。
        self.downloaded = False
        self._event = threading.Event()
        self._lock = threading.Lock()

    # ---- 生命周期 ----
    def start(self, srv_ip):
        """建脚本分发与报告收集两个服务；返回端口信息。"""
        http_port = free_port(0, self.bind)
        report_port = free_port(0, self.bind)
        url = "http://%s:%d%s" % (srv_ip, report_port, REPORT_PATH)
        script = build_probe_script(url)
        self.script_srv = ScriptServer(self.bind, http_port, script,
                                       PROBE_SCRIPT_PATH,
                                       on_log=self._srv_log).start()
        self.http_port = self.script_srv.port
        self.collector = ThreadingHTTPServer((self.bind, report_port),
                                             _ReportHandler)
        self.collector.owner = self
        self.report_port = self.collector.server_address[1]
        self._thread = threading.Thread(target=self.collector.serve_forever,
                                        name="pyprobe-collector", daemon=True)
        self._thread.start()
        self.on_log("探测服务就绪：脚本 %d / 回传 %d"
                    % (self.http_port, self.report_port), "info")
        return {"http": self.http_port, "report": self.report_port}

    def cmd3(self, srv_ip):
        """在目标机拉起探测脚本的命令行（PowerShell 链路）。"""
        return build_probe_cmd3(srv_ip, self.http_port)

    def wait(self, timeout=None):
        """等目标机回传；返回是否收到。"""
        return self._event.wait(self.timeout if timeout is None else timeout)

    def failure_hint(self):
        """没收到回传时，按「脚本是否被下载」给出不同的排查方向。"""
        if self.downloaded:
            return ("目标机已下载探测脚本，但报告没回传：多为本机收集端口不通或"
                    "被安全软件拦截（脚本已禁用代理，仍失败就查防火墙入站规则）。")
        return ("目标机没有下载探测脚本：PowerShell 链路本身没跑起来"
                "（ExecutionPolicy / 杀软拦截 IEX / 目标机访问不到本机 HTTP 端口）。")

    def stop(self):
        for srv in (self.collector, self.script_srv):
            if srv is None:
                continue
            try:
                srv.shutdown()
            except Exception:
                pass
            try:
                srv.server_close()
            except Exception:
                pass
        self.collector = None
        self.script_srv = None

    # ---- 内部 ----
    def _srv_log(self, text, tag="info"):
        if PROBE_SCRIPT_PATH in str(text):
            self.downloaded = True
        try:
            self.on_log(text, tag)
        except Exception:
            pass

    def _deliver(self, text):
        with self._lock:
            self.report = text
        self._event.set()
        self.on_log("已收到目标机诊断报告（%d 字节）" % len(text), "done")

# --------------------------------------------------------------------------
# 判读：把报告翻成结论 + 建议（纯函数，可单测）
# --------------------------------------------------------------------------
def parse_report(report):
    """把 `KEY=value` 形式的报告解析成 dict（键大写）。"""
    data = {}
    for line in (report or "").splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip().upper()
        if key:
            data[key] = value.strip()
    return data


def _has(text, *needles):
    low = (text or "").lower()
    return any(n.lower() in low for n in needles)


def _python_dirs(data):
    """从三处线索里收集「python 可能装在哪」的目录名。"""
    names = []
    for key in ("DIR_PF64", "DIR_C"):
        for part in (data.get(key) or "").split(";"):
            part = part.strip()
            if part:
                names.append(part)
    for part in (data.get("REG_INSTALL") or "").split(";"):
        part = part.strip()
        if "=" in part:
            path = part.split("=", 1)[1].strip()
            if path:
                names.append(path)
    return names


def interpret(report):
    """把探测报告翻成按可能性排序的结论列表。

    每项是 {"code", "title", "advice"}；列表第一项是主因。
    """
    data = parse_report(report)
    if not data:
        return [{"code": "empty",
                 "title": "报告为空或无法解析",
                 "advice": "目标机没执行到探测脚本，或回传被拦。先确认本机端口可达"
                           "（PS 模式能否投放）。"}]

    who = data.get("WHOAMI") or ""
    where_python = data.get("WHERE_PYTHON") or ""
    where_py = data.get("WHERE_PY") or ""
    py_v = data.get("PY_V") or ""
    env_path = data.get("ENV_PATH") or ""
    reg_path = data.get("REG_PATH") or ""
    is64 = (data.get("IS64PROC") or "").strip().lower() == "true"
    pf = data.get("PF") or ""
    pf64 = data.get("PF64") or ""
    dirs = _python_dirs(data)
    found = bool(where_python) and not _has(where_python, "could not find", "info:")

    out = []

    # ④ 策略拦截：文件在，但一执行就拒绝访问
    if _has(py_v, "access is denied", "denied", "拒绝访问", "权限"):
        out.append({"code": "blocked",
                    "title": "python 能被找到，但执行被拒绝（AppLocker/WDAC 或杀软拦截）",
                    "advice": "这类拦截按发布者或路径策略生效，换安装目录往往无效；"
                              "需要管理员为该 python.exe 放行，或改用 PS 模式。"})

    # ② WOW64：32 位进程看不到 64 位 Program Files
    if not is64 and pf and pf64 and pf.lower() != pf64.lower():
        out.append({"code": "wow64",
                    "title": "目标端是 32 位会话（PF=%s，真实 64 位目录=%s）" % (pf, pf64),
                    "advice": "32 位进程访问 C:\\Program Files 会被重定向到 (x86)，"
                              "于是 64 位安装路径找不到。把 %s 下的 python.exe 绝对路径"
                              "填进「解释器路径」即可（64 位 python 由它自己解释）。"
                              % (pf64 or "C:\\Program Files")})

    # ③ per-user / Store
    if _has(where_python, "windowsapps"):
        out.append({"code": "store",
                    "title": "PATH 里的 python 是 Microsoft Store 应用别名",
                    "advice": "Store 版按用户注册，SYSTEM 下不可用；改装 python.org 的"
                              "per-machine 版本，或填真实 python.exe 的绝对路径。"})
    elif _has(where_python, "\\users\\", "appdata"):
        out.append({"code": "user_path",
                    "title": "python 只在某个用户的目录里（%LOCALAPPDATA%）",
                    "advice": "把该 python.exe 的绝对路径填进「解释器路径」；机房批量部署"
                              "建议改装 per-machine 版。"})

    # ① PATH 快照过期：注册表里有、服务继承的 PATH 里没有
    stale = None
    low_env = env_path.lower()
    for d in dirs:
        if d and d.lower() in reg_path.lower() and d.lower() not in low_env:
            stale = d
            break
    if stale and not found:
        out.append({"code": "stale_path",
                    "title": "系统 PATH 里有 python，但服务继承的 PATH 里没有（%s）" % stale,
                    "advice": "python 是在 9030 服务启动之后才装的。重启目标机的 9030 服务"
                              "或整机即可，不需要改任何配置。"})

    if not found and not dirs:
        out.append({"code": "not_installed",
                    "title": "目标机没有找到任何 python 安装",
                    "advice": "装 python.org 版本，安装时选 Install for all users"
                              "（per-machine），再重启 9030 服务。"})

    # 解释器本身可用
    if _has(py_v, "python 3", "python 2") and not _has(py_v, "denied", "拒绝"):
        out.append({"code": "ok",
                    "title": "python 在 SYSTEM 下可执行：%s" % py_v,
                    "advice": "解释器没问题；若仍连不上，检查目标机能否访问本机的脚本"
                              "HTTP 端口（防火墙）以及反连端口。"})

    if not out:
        out.append({"code": "unknown",
                    "title": "未命中已知模式，请直接看原始报告",
                    "advice": "把下方报告原文发我，可继续定位。"})

    if "system" not in who.lower():
        out.insert(0, {"code": "not_system",
                       "title": "执行身份不是 SYSTEM（%s）" % (who or "未知"),
                       "advice": "9030 服务身份异常，先排查服务本身。"})

    return out


__all__ = ["MAX_REPORT_BYTES", "PROBE_SCRIPT_PATH", "PROBE_PS", "PyProbe",
           "REPORT_PATH", "build_probe_cmd3", "build_probe_script", "interpret",
           "parse_report"]