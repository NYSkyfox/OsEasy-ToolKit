# -*- coding: utf-8 -*-
"""共享通道与恢复（GUI 侧 mixin）：connection 的来处、恢复弹窗、一键连接全部。

为什么单独一层：这三件事都属于「多目标 + 断线后自己回来」这套编排，与「谁来投放、
参数怎么存」无关。AgentPanel 只当宿主（提供 app / log / alog / note / v_auth /
form / _targets / _new_target / _pick_deploy_target / confirm / _refresh_buttons）。

宿主必须提供：app / log / alog / note / v_auth / form / hub / _targets /
_new_target / _select_target / _pick_deploy_target / confirm / _refresh_buttons。
"""
from __future__ import annotations

from oseasy_toolkit.app.gui.pages.mmpc9030.agent.targetview import STATE_CANCELLED
from oseasy_toolkit.config import agent as agent_cfg
from oseasy_toolkit.features.agent.hub import AgentHub
from oseasy_toolkit.features.scan import scan as scan_lan

#: 批量投放每创建一个目标后让出主线程的间隔（毫秒）。
#: 一次只建 1 台，避免几十台连续构造 Tk 工作区把界面冻结。
BATCH_UI_DELAY_MS = 1


class HubMixin(object):
    """共享投放通道：创建、路由回连、恢复确认、一键连接全部。"""

    def _init_batch_state(self):
        """初始化批量投放状态（AgentPanel 构造时调用，字段不散落在外壳）。"""
        self._batch_active = False
        self._batch_queue = []
        self._batch_plan = {}
        self._batch_sent = 0
        self._batch_failed = 0
        self._batch_last = None
        self._batch_job = None

    def _cancel_batch(self):
        """取消尚未跑完的 after 队列；页面关闭/退出时调用。"""
        if self._batch_job is not None:
            try:
                self.after_cancel(self._batch_job)
            except Exception:          # noqa: BLE001
                pass
            self._batch_job = None
        self._batch_queue = []
        self._batch_plan = {}
        self._batch_active = False

    def _hub_ports(self):
        """共享通道用哪一对端口。

        默认就用配置里的 8080 / 4444，而不用随机端口：目标端脚本把端口写死在内存里，
        异常断开后它只会重连这个端口。端口每次变，「工具箱重启后等它自己回来」就永远
        等不到。用户勾了「自动端口」也一样给这对默认值——它表示「不必手填」，
        不代表「每次换一个」。
        """
        ports = self.form.ports() or {}
        http = int(ports.get("http") or 0) or int(agent_cfg.HTTP_PORT_DEFAULT)
        rev = int(ports.get("rev") or 0) or int(agent_cfg.REV_PORT_DEFAULT)
        return http, rev

    def ensure_hub(self):
        """懒创建共享通道（第一次投放时起，之后一直用到面板销毁）。"""
        if self.hub is None:
            http, rev = self._hub_ports()
            self.hub = AgentHub(bind="0.0.0.0", http_port=http, rev_port=rev,
                                accept_timeout=120, on_log=self.alog,
                                on_agent=self._on_hub_agent,
                                on_error=lambda exc: self.note(
                                    "共享通道异常：%s" % exc, "err"))
        return self.hub

    def _on_hub_agent(self, agent):
        """共享通道收到一条回连（accept 线程）：切回主线程再决定归属。"""
        self.app.bg.post(lambda: self._route_agent(agent))

    def _find_view_for(self, agent):
        """找这条回连属于哪个目标：**先按对端 IP**，再按目标机自报的计算机名。

        为什么 IP 优先：目标列表里填的是 IP（用户输入/扫描结果），而 greeting 里是
        COMPUTERNAME。以前先比名字，于是每台首次回连都匹配不上、被当成「陌生目标」
        弹窗（1.30.2 现场问题）。
        """
        peer = ""
        if getattr(agent, "peer", None):
            peer = str(agent.peer[0]).strip()
        name = (getattr(agent, "host", "") or "").strip().lower()
        for one in self._targets:
            if peer and (one.host or "").strip() == peer:
                return one
        for one in self._targets:
            if name and (getattr(one, "host_name", "") or "").strip().lower() == name:
                return one
        return None

    def _agent_label(self, agent):
        info = getattr(agent, "greeting_info", None) or {}
        return info.get("host") or (agent.peer[0] if agent.peer else "未知目标")

    def _reject_agent(self, agent, label):
        """用户拒绝恢复/接入 = 主动断开：通知目标端清理痕迹后退出。"""
        self.alog("已拒绝 %s，通知目标端退出并清理脚本" % label, "warn")

        def work():
            try:
                return agent.bye()
            except Exception as exc:      # noqa: BLE001
                self.alog("通知 %s 退出失败：%s" % (label, exc), "err")
                return False

        self.app.bg.submit(work, on_done=lambda ok: self.alog(
            "目标端已确认清理退出" if ok else "目标端未确认（老脚本），连接已关闭",
            "done" if ok else "warn"))

    def _route_agent(self, agent):
        """把一条回连分配到目标：已在线的直接替换，断过的弹窗问恢复，陌生的问接入。"""
        label = self._agent_label(agent)
        info = getattr(agent, "greeting_info", {}) or {}
        note = info.get("note") or getattr(agent, "greeting", "") or ""
        view = self._find_view_for(agent)
        if view is not None and view.online:
            if not getattr(agent, "authenticated", True):
                # 同 IP/同名但握手没带通道口令：可能是冒充，也可能是 1.33 之前的老脚本。
                # 两种都不能静默顶掉在线连接——否则对面一句 HELLO 就能接管会话。
                self.alog("%s 想接替在线连接，但握手没有通道口令（老脚本或冒充），"
                          "已拒绝并让它退出；确认是本人设备就手动断开后重新投放" % label,
                          "err")
                self.app.bg.submit(lambda: agent.bye())
                return
            # 同一目标又来一条（重复投放 / 旧脚本重连）：先探当前连接是否还活着，
            # 别像以前那样直接顶掉——两个脚本会互相顶来顶去，日志刷屏（1.45.3）
            self._dedupe_online(view, agent, label)
            return
        if view is not None and view.accepts_first_contact:
            # 我们刚投出去的机器第一次连回来：这是**正常握手**，不是恢复请求。
            # 这里绝不能弹窗：弹窗会阻塞主线程，一关窗还会发 BYE 把脚本踢掉
            # （1.30.2 现场“点了一堆确认、最后全部等待回连”就是这么来的）。
            view.attach(agent)
            self.alog("%s 已回连（%s）" % (view.host or label, note), "done")
            return
        if view is not None:
            question = "\n".join([
                "目标 %s 请求恢复连接：" % label,
                note,
                "",
                "是否恢复？",
                "",
                "选「否」= 主动断开：目标端脚本会退出并清理自身痕迹。",
            ])
            if not self.confirm(question):
                view._set_state(STATE_CANCELLED, "● 已拒绝恢复", "#666666")
                self._reject_agent(agent, label)
                return
            view.attach(agent)
            self.alog("已恢复与 %s 的连接（%s）" % (label, note), "done")
            return
        # 工具箱里没有这个目标的记录（常见于工具箱异常退出后重启）
        question = "\n".join([
            "目标 %s 请求接入（工具箱里没有它的记录）：" % label,
            note,
            "",
            "是否接入？",
            "",
            "选「否」会通知它退出并清理脚本。",
        ])
        if not self.confirm(question):
            self._reject_agent(agent, label)
            return
        hosts = [one for one in self._targets if not one.busy and not one.host]
        view = hosts[0] if hosts else self._new_target(label)
        view.host = label
        self._select_target(view.iid, force=True)
        view.attach(agent)
        self.alog("已接入 %s（%s）" % (label, note), "done")

    def _dedupe_online(self, view, agent, label):
        """在线时又来一条已认证回连：先探当前连接，活着就让新来者退出。

        直接替换会关掉当前连接；对端脚本 10 秒后又会重连回来，于是两个脚本互相顶掉，
        日志里只剩「断开 / 连接成功」来回刷屏。只有当前连接真的不回 PONG 时才换人。
        """
        old = view.agent
        if old is None or old is agent:
            view.attach(agent)
            return

        def work():
            alive = False
            try:
                alive = bool(old.ping(2.0))
            except Exception:                     # noqa: BLE001 - 探测失败按已死处理
                alive = False
            if alive:
                try:
                    agent.bye()
                except Exception:                 # noqa: BLE001 - 退出通知失败不影响主线
                    pass
                self.app.bg.post(lambda: self.alog(
                    "%s 再次连入：现有连接正常，已让新连接退出（重复脚本）" % label,
                    "warn"))
                return
            self.app.bg.post(lambda: self._attach_recovered(view, agent, label))

        self.app.bg.submit(work)

    def _attach_recovered(self, view, agent, label):
        """探测确认旧连接已死：接上新的；若期间已有别的连接接上，把这条也辞退。"""
        current = getattr(view, "agent", None)
        if current is not None and current is not agent and getattr(current, "alive", True):
            self.app.bg.submit(lambda: agent.bye())
            return
        view.attach(agent)
        self.alog("%s 建立了新连接，已替换旧连接" % label, "info")

    # ========================================================== 批量连接
    def batch_connect(self):
        """批量连接：弹出扫描对话框勾选设备，再把选中的投出去。

        为什么不再「一键全部」：扫到多少就连多少太不可控（现场 100+ 台里混着不该连的
        机器），而且没有二次核对的机会。这里复用 9030 命令页的扫描对话框，勾选后才连。
        """
        if not self.v_auth.get():
            self.log.log("批量连接需勾选「已获授权」", "err")
            return
        if self._batch_active:
            self.log.log("批量连接仍在进行，请等待当前批次结束", "warn")
            return
        from oseasy_toolkit.app.gui.dialog.scan import ScanDialog
        ScanDialog(self.winfo_toplevel(), self._connect_selected,
                   title="批量连接：勾选要投放 Agent 的设备",
                   defaults={"mode": "udp9030"},
                   use_label="连接选中")

    def _connect_selected(self, hosts):
        """扫描对话框的回调：把勾选的 IP 交给批量投放。"""
        hosts = [str(one).strip() for one in (hosts or []) if str(one).strip()]
        if not hosts:
            return
        plan = self.form.profile()
        plan["ip"] = self.app.local_ip()
        self.form.remember()
        shown = "、".join(hosts[:6]) + ("…" if len(hosts) > 6 else "")
        self.log.log("批量连接：%d 台（%s）" % (len(hosts), shown), "info")
        self._deploy_batch(hosts, plan)

    # ---------------- 兼容旧入口：扫描并全部连接（不弹对话框，测试/脚本用）
    def deploy_all(self):
        """一键连接全部：扫当前局域网 9030 在线设备，逐台投放并等待回连。

        复用 9030 命令页的扫描（features/scan，mode=udp9030）：只认「9030 有应答」
        的机器——那正是能执行 killallproc 的机器，别的证据（ICMP/ARP）投不进去。
        """
        if not self.v_auth.get():
            self.log.log("一键连接需勾选「已获授权」", "err")
            return
        if self._batch_active:
            self.log.log("一键连接已经在跑了，等它结束", "warn")
            return
        self._batch_active = True
        self.log.log("开始扫描局域网（9030 寻呼），找可以投放的机器…", "info")
        self._refresh_buttons()

        def work():
            return scan_lan(mode="udp9030")

        def done(rows):
            self._batch_active = False
            self._refresh_buttons()
            hosts = [rec["ip"] for rec in (rows or [])
                     if "mmpc" in (rec.get("evidence") or [])]
            if not hosts:
                self.log.log("没有扫到 9030 在线的设备：确认目标机 MMPC 服务在跑、"
                             "本机与目标同网段", "err")
                return
            # 批量连接按扫描/勾选数量全部投递；手工 8 台上限已移除。
            plan = self.form.profile()
            plan["ip"] = self.app.local_ip()
            self.form.remember()
            self.log.log("开始向 %d 台设备投放 Agent…" % len(hosts), "info")
            self._deploy_batch(hosts, plan)
            self._refresh_buttons()

        def failed(exc):
            self._batch_active = False
            self._refresh_buttons()
            self.log.log("扫描失败：%s" % exc, "err")

        self.app.bg.submit(work, on_done=done, on_error=failed)

    def _deploy_batch(self, hosts, plan):
        """批量投放：只登记队列并排一个 after，不在调用栈里连续创建目标。

        旧实现用一个 for 循环一次构造几十个 TargetView，每 8 台才让一次事件循环；
        实测 30 台会主线程冻结约 1.5 秒。这里每个 UI tick 只建一台，实际网络投放仍
        由 TargetView.deploy 的 bg.submit 在后台线程执行，主线程不等待网络。
        """
        hosts = [str(one).strip() for one in (hosts or []) if str(one).strip()]
        if not hosts:
            return
        if self._batch_active:
            self.log.log("批量连接仍在进行，请等待当前批次结束", "warn")
            return
        self._batch_queue = hosts
        self._batch_plan = dict(plan)
        self._batch_sent = 0
        self._batch_failed = 0
        self._batch_last = None
        self._batch_active = True
        self._refresh_buttons()
        self._batch_job = self.after(0, self._deploy_batch_step)

    def _deploy_batch_step(self):
        """批量投放的一帧：只处理一台，然后立即让出事件循环。"""
        self._batch_job = None
        if not self._batch_active:
            return
        try:
            if not self.winfo_exists():
                return
        except Exception:              # noqa: BLE001 - 窗口已销毁
            return
        if not self._batch_queue:
            self._finish_deploy_batch()
            return
        host = self._batch_queue.pop(0)
        try:
            view = self._pick_deploy_target(host, select=False)
            view.deploy(dict(self._batch_plan, host=host))
            self._batch_sent += 1
            self._batch_last = view
        except Exception as exc:      # noqa: BLE001 - 单台失败不拖垮整批
            self._batch_failed += 1
            self.log.log("投放 %s 失败：%s" % (host, exc), "err")
        if self._batch_queue:
            self._batch_job = self.after(BATCH_UI_DELAY_MS, self._deploy_batch_step)
        else:
            self._finish_deploy_batch()

    def _finish_deploy_batch(self):
        """整批结束：复位按钮，只切到最后一个目标一次。"""
        self._batch_job = None
        self._batch_active = False
        self._batch_queue = []
        self._batch_plan = {}
        try:
            self._refresh_buttons()
        except Exception:              # noqa: BLE001
            pass
        view = self._batch_last
        self._batch_last = None
        if view is not None and view in self._targets:
            try:
                self._select_target(view.iid, force=True)
            except Exception:          # noqa: BLE001 - 窗口关闭/目标已移除
                pass
        sent, failed = self._batch_sent, self._batch_failed
        self.log.log("投放指令已全部发出：%d 台%s，等待回连…"
                     % (sent, "（%d 台失败）" % failed if failed else ""), "info")
