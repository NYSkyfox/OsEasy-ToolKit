# -*- coding: utf-8 -*-
"""PY 探测（GUI 侧）：本机起一个收集端口，下发一次探测，目标机把报告回传。

为什么单独一层：探测是「投放之前的一次性动作」，与目标列表、连接生命周期无关；
放到 tab.py 里会让那个类再多背 80 行。但它确实需要用到面板的几样东西，所以做成
mixin 而不是独立类 —— 宿主就是 AgentPanel。

为什么不用「脚本写文件」：机房里不可能去每台机器上翻 txt。这里由本机 HTTP 分发
一段 PowerShell 探测脚本（复用 ScriptServer），目标机执行完把 KEY=value 报告
base64 后 POST 回本机的收集端口，本机转成结论弹窗显示，会话日志里也留一份。

为什么探测用 PowerShell 而不是 python：要查的正是 python 为什么跑不起来，
不能依赖它；而 PS 模式在这些机器上已验证可用。

宿主需要提供：app / log / alog / v_auth / v_ahost / form / _probe_factory()。
"""
from __future__ import annotations

#: 供 tab.py 反向 re-export：回归测试按 tab.PyProbe 替换成立刻返回的替身，
#: 所以真实实例必须由宿主的 _probe_factory() 取，不能在这里写死。
from oseasy_toolkit.features.agent.probe import PyProbe, interpret
from oseasy_toolkit.features.udp import mmpc9030 as S


class ProbeMixin(object):
    """PY 探测：下发 → 等待回传 → 判读 → 弹结论窗。"""

    def probe_python(self):
        if not self.v_auth.get():
            self.log.log("探测目标机需勾选「已获授权」", "err")
            return
        host = self.v_ahost.get().strip()
        if not host:
            self.log.log("请先填写目标 IP", "err")
            return
        ip = self.app.local_ip()
        probe_cls = self._probe_factory()
        self.form.btn_probe.configure(state="disabled")
        self.alog("开始诊断目标机 python（%s）…" % host, "info")

        def work():
            probe = probe_cls(bind="0.0.0.0", on_log=self.alog)
            try:
                probe.start(ip)
                cmd3 = probe.cmd3(ip)
                self.alog("诊断命令：%s" % cmd3, "dim")
                res = S.deploy_agent_cmd3(host, cmd3)
                # 9030 没监听/目标不可达：目标机连命令都收不到，别等着回传
                blocker = S.deploy_blocker(host, res)
                if blocker:
                    return {"ok": False, "host": host, "report": "",
                            "error": blocker}
                got = probe.wait()
                return {"ok": got, "host": host,
                        "report": probe.report or "",
                        "error": "" if got else "等待目标机回传超时",
                        "hint": "" if got else probe.failure_hint()}
            finally:
                probe.stop()

        self.app.bg.submit(work, on_done=self._probe_done,
                           on_error=self._probe_failed)

    def _probe_done(self, payload):
        self.form.restore_probe()
        host = payload.get("host") or ""
        if not payload.get("ok"):
            self.alog("诊断失败：%s" % (payload.get("error") or "未知原因"), "err")
            hint = payload.get("hint") or ""
            if hint:
                self.alog(hint, "warn")
            self.log.log("诊断未收到回传：%s" % (hint or "检查本机端口与目标机是否可达"),
                         "err")
            return
        report = payload.get("report") or ""
        findings = interpret(report)
        for item in findings:
            self.alog("判读：%s" % item.get("title", ""), "done")
            if item.get("advice"):
                self.alog("建议：%s" % item["advice"], "info")
        try:
            from oseasy_toolkit.app.gui.dialog.probe import ProbeReportDialog
            ProbeReportDialog(self.winfo_toplevel(), report, findings, target=host)
        except Exception as exc:      # noqa: BLE001 - 弹窗失败不该拖垮会话
            self.alog("打开诊断结果窗口失败：%s" % exc, "err")

    def _probe_failed(self, exc):
        self.form.restore_probe()
        self.alog("诊断异常：%s" % exc, "err")


__all__ = ["ProbeMixin", "PyProbe", "interpret"]
