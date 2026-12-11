# -*- coding: utf-8 -*-
"""共享投放通道：一个脚本服务 + 一个反连端口，所有目标共用（1.29.0）。

为什么必须共享
--------------
目标端脚本把「回连地址 + 端口」写死在内存里。异常断开（断网/关机/工具箱被任务
管理器结束/闪退）之后，它会一直重连**这个**地址。要是每次投放都随机一个端口、
每台设备一个监听，脚本就永远回不来 —— 「等工具箱回来再恢复」这件事本身就不成立。

共享之后：端口只有一个且稳定，HELLO 里带主机名，既能区分是谁，也能在工具箱重启
后原地等它们回来。路由（这个连接属于哪个目标 / 要不要弹窗问）由上层 AgentPanel
决定，本模块只负责「收连接 → 解析 greeting → 回调」。

脚本服务也只有一个：两份脚本的内容只取决于 (srv, port)，与目标无关，所以
/agent.ps1 与 /agent.py 一直同时挂着 —— 换模式不需要重启服务。
"""
from __future__ import annotations

import uuid

from oseasy_toolkit.features.agent.listener import AgentListener
from oseasy_toolkit.features.agent.script_server import ScriptServer
from oseasy_toolkit.features.agent.templates import build_agent_cmd3, build_agent_script
from oseasy_toolkit.features.agent.templates_py import build_py_cmd3, build_py_script


class AgentHub(object):
    """共享通道。生命周期由面板掌握（面板销毁时 stop）。"""

    def __init__(self, bind="0.0.0.0", http_port=0, rev_port=0,
                 accept_timeout=120, on_agent=None, on_log=None,
                 on_error=None, loop=True):
        self.bind = bind
        self.want_http = int(http_port or 0)
        self.want_rev = int(rev_port or 0)
        self.accept_timeout = accept_timeout
        self.on_agent = on_agent or (lambda agent: None)
        self.on_log = on_log or (lambda text, tag="info": None)
        self.on_error = on_error or (lambda exc: None)
        self.loop = bool(loop)
        self.script_srv = None
        self.listener = None
        self.srv_ip = ""
        self.http_port = 0
        self.rev_port = 0
        self.error = ""
        #: 通道口令：写进两份脚本的握手里，拒绝"知道主机名就能顶替会话"（1.33.0）
        self.token = uuid.uuid4().hex[:16]

    # ------------------------------------------------------------------ 状态
    @property
    def running(self):
        return (self.listener is not None and self.listener.listening
                and self.script_srv is not None)

    def ports(self):
        return {"http": self.http_port, "rev": self.rev_port}

    def routes(self):
        if self.script_srv is None:
            return {}
        return self.script_srv.routes

    # ------------------------------------------------------------------ 起停
    def start(self, srv_ip):
        """起脚本服务与常开监听。已经在跑就直接返回（端口不变，脚本还能回来）。"""
        if self.running and self.srv_ip == srv_ip:
            return self.ports()
        self.stop()
        self.srv_ip = srv_ip or ""
        # 两份脚本一直同时挂：换目标端模式不需要重启任何服务
        ps_script = build_agent_script(self.srv_ip, 0)     # 端口占位，下面替换
        py_script = build_py_script(self.srv_ip, 0)
        # 先把监听绑上，拿到真实端口后再生成脚本（脚本里的端口必须是真的）
        self.listener = self._listen(self.want_rev)
        self.rev_port = self.listener.port
        ps_script = build_agent_script(self.srv_ip, self.rev_port,
                                       token=self.token)
        py_script = build_py_script(self.srv_ip, self.rev_port,
                                    token=self.token)
        self.script_srv = self._serve(self.want_http, ps_script, py_script)
        self.http_port = self.script_srv.port
        self.on_log("共享通道就绪：脚本 HTTP %d / 反连 %d（断线后保持监听，"
                    "等待目标机自己回来；通道口令 %s…）"
                    % (self.http_port, self.rev_port, self.token[:6]), "info")
        return self.ports()

    def _listen(self, want):
        try:
            return AgentListener(self.bind, want, on_agent=self.on_agent,
                                 on_log=self.on_log,
                                 accept_timeout=self.accept_timeout,
                                 loop=self.loop, on_error=self.on_error,
                                 token=self.token).start()
        except OSError:
            if not want:
                raise
            self.on_log("反连端口 %d 被占用，改用系统分配" % want, "warn")
            return AgentListener(self.bind, 0, on_agent=self.on_agent,
                                 on_log=self.on_log,
                                 accept_timeout=self.accept_timeout,
                                 loop=self.loop, on_error=self.on_error,
                                 token=self.token).start()

    def _serve(self, want, ps_script, py_script):
        extra = {"/agent.py": py_script, "/agent.ps1": ps_script}
        try:
            return ScriptServer(self.bind, want, ps_script, "/agent.ps1",
                                extra_paths={"/agent.py": py_script},
                                on_log=self.on_log).start()
        except OSError:
            if not want:
                raise
            self.on_log("脚本 HTTP 端口 %d 被占用，改用系统分配" % want, "warn")
            return ScriptServer(self.bind, 0, ps_script, "/agent.ps1",
                                extra_paths={"/agent.py": py_script},
                                on_log=self.on_log).start()

    def stop(self):
        for srv in (self.listener, self.script_srv):
            if srv is not None:
                try:
                    srv.stop()
                except Exception:
                    pass
        self.listener = None
        self.script_srv = None
        self.http_port = 0
        self.rev_port = 0

    # ------------------------------------------------------------------ cmd3
    def cmd3(self, srv_ip, mode="powershell", interp="auto", py_exe="",
             ps_fallback=False):
        """按本次投放选的模式生成启动命令；端口取共享通道的实际端口。"""
        ip = srv_ip or self.srv_ip
        if mode == "python":
            return build_py_cmd3(ip, self.http_port, interp, "/agent.py",
                                 ps_path="/agent.ps1" if ps_fallback else None,
                                 exe=py_exe)
        return build_agent_cmd3(ip, self.http_port, "/agent.ps1")


__all__ = ["AgentHub"]
