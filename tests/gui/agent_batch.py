# -*- coding: utf-8 -*-
"""Agent 批量连接：手工投放不限 8 台，后台网络 + 分帧创建不阻塞 UI。"""
from __future__ import annotations

import time

from oseasy_toolkit.app.gui.pages.mmpc9030.agent.targetview import TargetView

from gui._util import pump, pump_until


def run(app):
    """回归 1.49.20 的两处现场问题。"""
    panel = app.mmpc.agent_panel
    original_deploy = TargetView.deploy
    try:
        panel.v_auth.set(True)

        # ---- 手工逐台投放：超过 8 台不能再被旧的 AGENT_MAX_TARGETS 拦住 ----
        manual_hosts = ["10.77.0.%d" % n for n in range(1, 10)]

        def busy_deploy(self, plan):
            self.host = plan["host"]
            self._deploying = True
            self.alog("模拟投放 %s" % self.host, "info")
            return True

        TargetView.deploy = busy_deploy
        for host in manual_hosts:
            panel.v_ahost.set(host)
            panel.deploy()
        pump(app, 0.1)
        landed = [one.host for one in panel._targets if one.host in manual_hosts]
        assert len(landed) == len(manual_hosts), (
            "手工投放仍被 8 台上限截断", len(landed), landed)
        assert all(one._deploying for one in panel._targets
                   if one.host in manual_hosts), "模拟投放没有进入忙态"
        for one in list(panel._targets):
            if one.host in manual_hosts:
                one._deploying = False
                panel._remove_target(one)
        pump(app, 0.1)

        # ---- 批量连接：入口必须立即返回，目标在事件循环中分帧创建 ----
        batch_hosts = ["10.78.0.%d" % n for n in range(1, 21)]
        called = []

        def record_deploy(self, plan):
            called.append(plan["host"])
            return True

        TargetView.deploy = record_deploy
        plan = panel.form.profile()
        plan["ip"] = app.local_ip()
        before = len(panel._targets)
        started = time.perf_counter()
        panel._deploy_batch(batch_hosts, plan)
        cost = time.perf_counter() - started
        assert panel._batch_active, "批量任务没有进入调度态"
        assert len(panel._targets) == before, "批量入口同步创建了目标，仍会阻塞 UI"
        assert cost < 0.2, "批量入口耗时 %.3fs，疑似同步创建" % cost
        assert pump_until(app, lambda: not panel._batch_active, 30), (
            "批量任务没有在限时内完成")
        assert len(called) == len(batch_hosts), (
            "批量投放少了目标", len(called), len(batch_hosts))
        assert len([one for one in panel._targets if one.host in batch_hosts]) == len(batch_hosts)
        for one in list(panel._targets):
            if one.host in batch_hosts:
                panel._remove_target(one)
        pump(app, 0.1)
    finally:
        TargetView.deploy = original_deploy


__all__ = ["run"]
