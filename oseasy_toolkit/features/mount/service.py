# -*- coding: utf-8 -*-
"""挂载流程编排：把三种方案的「检测 → 挂载 → 卸载 → 清理」收成一处。

界面只调这里的方法，不直接碰 netuse/webclient/webdav —— 这样「卸载时要清什么」
（临时共享、WebDAV 端点、注册表还原）只有一个地方要维护。

失败处理原则：**能回滚的都回滚**。例如方案 2 建了共享但 net use 失败，必须把共享删掉，
否则目标机上留一条没人记得的共享。
"""
from __future__ import annotations

import random
import string
import tempfile

from oseasy_toolkit.domain import netdrive
from oseasy_toolkit.features.mount.webdav import DavBackend, DavServer
from oseasy_toolkit.platform.win import netuse, webclient


def _token(size=10):
    """随机用户名/口令：WebDAV 端点只给本机用，随机串避免与别的服务撞。"""
    alphabet = string.ascii_lowercase + string.digits
    return "".join(random.choice(alphabet) for _ in range(size))


class MountSession(object):
    """一次挂载的记录（方案 1/2/3 共用）：盘符、目标、共享名、WebDAV 端点。"""

    def __init__(self, method_key, target, drive):
        self.method_key = method_key
        self.target = target
        self.drive = netdrive.normal_drive(drive)
        self.uri = ""
        self.share = ""
        self.dav = None
        self.dav_user = ""
        self.dav_password = ""
        self.restore_auth_level = None
        self.mounted = False

    def describe(self):
        return netdrive.summary(self.method_key, self.uri or self.target, self.drive)


class MountService(object):
    """三方案的外壳。构造后先用 probe() 看前置条件，再 mount()。"""

    def __init__(self, agent=None, on_log=None):
        self.agent = agent
        self.on_log = on_log or (lambda text, tag="info": None)
        self.session = None

    # ---- 体检 ----
    def probe(self, method_key, target=""):
        """返回 {"ok": bool, "problems": [...], "notes": [...], "actions": [...]}。"""
        out = {"ok": True, "problems": [], "notes": [], "actions": []}
        one = netdrive.method(method_key)
        if one is None:
            return {"ok": False, "problems": ["未知方案：%s" % method_key],
                    "notes": [], "actions": []}
        if method_key in ("admin_share", "smb_share") and not netdrive.valid_host(target):
            out["problems"].append("目标机不是合法 IP / 主机名")
        if method_key in ("smb_share", "webdav") and self.agent is None:
            out["problems"].append("需要先投放 Agent（这一方案经反连通道执行）")
        elif method_key == "smb_share" and self.agent is not None:
            if not getattr(self.agent, "alive", True):
                out["problems"].append("Agent 连接已断开，请重新投放")
        if method_key == "webdav":
            ok, note, todo = webclient.ready()
            out["notes"].append(note)
            if not ok:
                # 不是硬错误：界面可以提供「一键准备好」按钮做这两件事
                out["actions"] = [one for one in todo.split(",") if one]
                out["problems"].append("本机 WebClient 未就绪（可点「准备 WebClient」）")
        if method_key in ("admin_share", "smb_share"):
            out["notes"].append("需要目标机 445 可达、且有管理员口令")
        out["ok"] = not out["problems"]
        return out

    def prepare_webclient(self, restore_to=None):
        """把本机 WebClient 调到可用（记下原值供卸载时还原）。"""
        state = {"level": webclient.basic_auth_level()}
        changed = False
        if state["level"] is not None and state["level"] < webclient.WANTED_LEVEL:
            ok, note = webclient.set_basic_auth_level(webclient.WANTED_LEVEL)
            self.on_log(note, "done" if ok else "err")
            changed = True
        ok, note = webclient.start_service()
        self.on_log(note, "done" if ok else "err")
        return changed, state["level"]

    # ---- 挂载 ----
    def mount(self, method_key, target, drive, user="", password="",
              share_path="", read_only=False, persistent=False):
        """执行挂载；返回 (ok, 说明)。成功时 self.session 记录清理所需信息。"""
        self.unmount(silent=True)          # 一次只保留一个挂载
        sess = MountSession(method_key, target, drive)
        if not sess.drive:
            return False, "盘符不合法"
        used = netuse.used_letters()
        if sess.drive in used:
            return False, "盘符 %s 已被占用，换一个" % sess.drive

        if method_key == "admin_share":
            ok, note = netuse.mount("admin_share", target, sess.drive,
                                    user=user, password=password,
                                    persistent=persistent)
            if not ok:
                return False, note
            sess.uri = netdrive.unc_path(target, "C$")
            sess.mounted = True
            self.session = sess
            return True, "已挂载 %s → %s" % (sess.drive, sess.uri)

        if method_key == "smb_share":
            share = netdrive.share_name_for(target)
            path = share_path.strip() or ("C:" + chr(92))
            ok, note = netuse.create_share(self.agent, share, path)
            self.on_log(note, "done" if ok else "err")
            if not ok:
                return False, note
            sess.share = share
            ok, note = netuse.mount("smb_share", target, sess.drive,
                                    user=user, password=password, share=share,
                                    persistent=persistent)
            if not ok:
                # 回滚：挂不上就别留一条共享在目标机上
                netuse.delete_share(self.agent, share)
                return False, note + "（已回滚临时共享）"
            sess.uri = netdrive.unc_path(target, share)
            sess.mounted = True
            self.session = sess
            return True, "已挂载 %s → %s（临时共享 %s）" % (sess.drive, sess.uri, share)

        if method_key == "webdav":
            backend = DavBackend(self.agent, root="", read_only=read_only,
                                 on_log=self.on_log)
            sess.dav_user = "oseasy" + _token(4)
            sess.dav_password = _token(16)
            try:
                sess.dav = DavServer(backend, user=sess.dav_user,
                                     password=sess.dav_password).start()
            except OSError as exc:
                return False, "本机 WebDAV 端点启动失败：%s" % exc
            changed, level = self.prepare_webclient()
            sess.restore_auth_level = level if changed else None
            ok, note = netuse.mount("webdav", "127.0.0.1", sess.drive,
                                    webdav_port=sess.dav.port,
                                    webdav_user=sess.dav_user,
                                    webdav_password=sess.dav_password)
            if not ok:
                self._close_dav(sess)
                return False, note
            sess.uri = "http://127.0.0.1:%d/" % sess.dav.port
            sess.mounted = True
            self.session = sess
            return True, "已挂载 %s → %s（经 Agent 转发，只读=%s）" % (
                sess.drive, sess.uri, "是" if read_only else "否")

        return False, "未知方案：%s" % (method_key,)

    # ---- 卸载 ----
    def unmount(self, silent=False):
        """卸载并清理（共享、端点、注册表）。返回 (ok, 说明)。"""
        sess = self.session
        if sess is None:
            return True, "当前没有挂载"
        problems = []
        if sess.mounted:
            ok, note = netuse.unmount(sess.drive)
            if not ok:
                problems.append(note)
        if sess.share:
            ok, note = netuse.delete_share(self.agent, sess.share)
            if not ok:
                problems.append(note)
        self._close_dav(sess)
        if sess.restore_auth_level is not None and not silent:
            ok, note = webclient.set_basic_auth_level(sess.restore_auth_level)
            self.on_log("已还原 BasicAuthLevel=%s%s"
                        % (sess.restore_auth_level, "" if ok else "（失败）"),
                        "done" if ok else "warn")
        self.session = None
        if problems:
            return False, "；".join(problems)
        return True, "已卸载 %s" % sess.drive

    @staticmethod
    def _close_dav(sess):
        if sess.dav is not None:
            try:
                sess.dav.stop()
            except Exception:        # noqa: BLE001
                pass
            sess.dav = None


__all__ = ["MountService", "MountSession"]

