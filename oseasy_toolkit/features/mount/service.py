# -*- coding: utf-8 -*-
"""挂载流程编排：把三种方案的「检测 → 挂载 → 卸载 → 清理」收成一处。

界面只调这里的方法，不直接碰 netuse/webclient/webdav —— 这样「卸载时要清什么」
（临时共享、WebDAV 端点、注册表还原）只有一个地方要维护。

失败处理原则：**能回滚的都回滚**。例如方案 2 建了共享但 net use 失败，必须把共享删掉，
否则目标机上留一条没人记得的共享。
"""
from __future__ import annotations

import base64
import http.client
import random
import socket
import string
import sys

from oseasy_toolkit.domain import netdrive
from oseasy_toolkit.features.mount.webdav import DavBackend, DavServer
from oseasy_toolkit.platform.win import netuse, webclient


def _tcp_open(host, port, timeout=1.0):
    """目标机端口能不能连上（诊断用；不通就是 False，不抛）。"""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        sock.connect((host, int(port)))
        return True
    except Exception:            # noqa: BLE001 - 不通/解析失败都算不通
        return False
    finally:
        try:
            sock.close()
        except OSError:
            pass


def _token(size=10):
    """随机用户名/口令：WebDAV 端点只给本机用，随机串避免与别的服务撞。"""
    alphabet = string.ascii_lowercase + string.digits
    return "".join(random.choice(alphabet) for _ in range(size))


class MountSession(object):
    """一次挂载的记录（方案 1/2/3 共用）：盘符、目标、共享名、WebDAV 端点。"""

    def __init__(self, method_key, target, drive, target_drive=netdrive.DEFAULT_TARGET_DRIVE):
        self.method_key = method_key
        self.target = target
        self.drive = netdrive.normal_drive(drive)
        self.target_drive = netdrive.normal_target_drive(target_drive)
        self.uri = ""
        self.root = ""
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
    def probe(self, method_key, target="", target_drive=netdrive.DEFAULT_TARGET_DRIVE):
        """返回 {"ok": bool, "problems": [...], "notes": [...], "actions": [...]}。"""
        out = {"ok": True, "problems": [], "notes": [], "actions": []}
        one = netdrive.method(method_key)
        if one is None:
            return {"ok": False, "problems": ["未知方案：%s" % method_key],
                    "notes": [], "actions": []}
        remote = netdrive.normal_target_drive(target_drive)
        if not remote:
            out["problems"].append("目标盘不合法（应为 C: 到 Z:）")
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
            out["notes"].append("DAV 根目录默认 %s（「共享目录」可改）"
                                % (netdrive.drive_root(remote)
                                   or netdrive.DEFAULT_SHARE_PATH))
            if not ok:
                # 不是硬错误：界面可以提供「一键准备好」按钮做这两件事
                out["actions"] = [one for one in todo.split(",") if one]
                out["problems"].append("本机 WebClient 未就绪（可点「准备 WebClient」）")
        if method_key in ("admin_share", "smb_share"):
            out["notes"].append("需要目标机 445 可达、且有管理员口令")
            if method_key == "admin_share" and remote:
                out["notes"].append("管理员共享按目标盘连接 %s"
                                    % netdrive.admin_share_name(remote))
            out["notes"].append("若报 1327（空口令不许网络登录）：Agent 在线时可一键解除"
                                "该策略，见挂载失败后的提示")
        out["ok"] = not out["problems"]
        return out

    # ---- 诊断 ----
    def diagnose(self, target="", method_key=""):
        """把三种方案会用到的环境事实逐条列出来（界面「诊断」按钮直接用）。

        返回 [(项, 值, 是否正常)]：只报当场测得到的东西，不猜。
        """
        rows = [("本机平台", sys.platform, sys.platform == "win32")]
        admin = webclient.is_admin()
        rows.append(("管理员权限", "有" if admin else "没有（改策略/启服务都要它）",
                     admin))
        if target:
            if netdrive.valid_host(target):
                for port in (445, 139):
                    ok = _tcp_open(target, port)
                    rows.append(("目标 %s:%d" % (target, port),
                                 "通" if ok else "不通", ok))
            else:
                rows.append(("目标机", "不是合法 IP/主机名：%r" % target, False))
            sessions = netuse.sessions_of(target)
            rows.append(("与该目标的已有会话", "；".join(sessions) or "无",
                         not sessions))
        rows.append(("已占用盘符", ", ".join(netuse.used_letters()) or "无", True))
        if sys.platform == "win32":
            seen = {row[0] for row in rows}
            for label, value, ok in webclient.describe():
                if label in seen:      # 「管理员权限」上面已经有一行，别打两遍
                    continue
                rows.append((label, value, ok))
        if self.agent is None:
            rows.append(("Agent", "未投放（方案 2/3 需要）",
                         method_key == "admin_share"))
        else:
            rows.append(("Agent", getattr(self.agent, "greeting", "") or "在线", True))
        return rows

    @staticmethod
    def _proxy_hint():
        """67 且两条路径都试过时，把「系统代理」这条最容易被忽略的原因说清楚。"""
        try:
            has_proxy, server, bypass = webclient.winhttp_proxy()
        except Exception:            # noqa: BLE001 - 探测失败就不提
            return ""
        if not has_proxy:
            return ""
        low = (bypass or "").lower()
        if "127.0.0.1" in low or "localhost" in low:
            return ""
        return ("；另外：本机配了 WinHTTP 代理（%s），绕过列表里没有 127.0.0.1 —— "
                "WebDAV 重定向器会走代理，连 127.0.0.1 也连不上。临时绕过："
                "netsh winhttp set proxy %s '127.0.0.1;localhost'" % (server, server))

    @staticmethod
    def _webclient_gate():
        """WebClient 就绪判断：`ready()` 返回**三元组**，这里统一收敛成 (ok, 说明)。

        上一版在挂载流程里写成 `ok, note = webclient.ready()`，真机上直接抛
        `too many values to unpack (expected 2)` —— 就是日志里那句「挂载失败」。
        收敛成一个函数之后，测试也能直接盯住这个元数。
        """
        ok, note, _todo = webclient.ready()
        return ok, note

    @staticmethod
    def _dav_selftest(port, user, password, root):
        """在用 net use 之前，先按 Explorer 的方式问一次本机端点。

        这样「端点/根路径不可读」与「WebClient 策略太严」不会混成同一个 67。
        返回 (ok, 说明)。
        """
        conn = None
        try:
            conn = http.client.HTTPConnection("127.0.0.1", int(port), timeout=8)
            conn.request("OPTIONS", "/")
            resp = conn.getresponse()
            resp.read()
            if resp.status != 200:
                return False, "端点自检失败：OPTIONS 返回 %d" % resp.status
            if "1" not in (resp.getheader("DAV") or ""):
                return False, "端点自检失败：响应没声明 DAV: 1"
            auth = base64.b64encode(("%s:%s" % (user, password)).encode()).decode()
            conn.request("PROPFIND", "/",
                         headers={"Depth": "0", "Authorization": "Basic " + auth})
            resp = conn.getresponse()
            body = resp.read()
            if resp.status == 404:
                hint = netdrive.drive_root((root or "")[:2]) or netdrive.DEFAULT_SHARE_PATH
                return False, ("端点自检失败：根目录 %s 在目标机上读不到（PROPFIND 404）。"
                               "把「共享目录」改成目标机确实存在的路径，例如 %s"
                               % (root, hint))
            if resp.status != 207:
                return False, ("端点自检失败：PROPFIND 返回 %d（期望 207）：%s"
                               % (resp.status,
                                  body[:120].decode("utf-8", "replace")))
            return True, "端点自检通过（根 %s，Agent 可读）" % root
        except Exception as exc:         # noqa: BLE001 - 端口/协议异常都归这里
            return False, "端点自检失败：%s: %s" % (type(exc).__name__, exc)
        finally:
            if conn is not None:
                try:
                    conn.close()
                except Exception:        # noqa: BLE001
                    pass

    def prepare_webclient(self, restore_to=None):
        """把本机 WebClient 调到可用（记下原值供卸载时还原）。"""
        state = {"level": webclient.basic_auth_level()}
        changed = False
        # 读不到（None）也要写：默认值只允许 https，不写就必然收到 67
        if state["level"] is None or state["level"] < webclient.WANTED_LEVEL:
            ok, note = webclient.set_basic_auth_level(webclient.WANTED_LEVEL)
            self.on_log(note, "done" if ok else "err")
            changed = True
        ok, note = webclient.start_service()
        self.on_log(note, "done" if ok else "err")
        return changed, state["level"]

    # ---- 挂载 ----
    def mount(self, method_key, target, drive, user="", password="",
              share_path="", read_only=False, persistent=False,
              target_drive=netdrive.DEFAULT_TARGET_DRIVE):
        """执行挂载；返回 (ok, 说明)。成功时 self.session 记录清理所需信息。"""
        remote = netdrive.normal_target_drive(target_drive)
        if not remote:
            return False, "目标盘不合法（应为 C: 到 Z:）"
        self.unmount(silent=True)          # 一次只保留一个挂载
        sess = MountSession(method_key, target, drive, remote)
        if not sess.drive:
            return False, "盘符不合法"
        used = netuse.used_letters()
        if sess.drive in used:
            return False, "盘符 %s 已被占用，换一个" % sess.drive

        if method_key == "admin_share":
            share = netdrive.admin_share_name(remote)
            ok, note = netuse.mount("admin_share", target, sess.drive,
                                    user=user, password=password,
                                    persistent=persistent, share=share,
                                    target_drive=remote)
            if not ok:
                return False, note
            sess.uri = netdrive.unc_path(target, share)
            sess.mounted = True
            self.session = sess
            return True, "已挂载 %s → %s" % (sess.drive, sess.uri)

        if method_key == "smb_share":
            share = netdrive.share_name_for(target)
            path = netdrive.remote_root(remote, share_path)
            if not path:
                return False, "目标盘不合法（应为 C: 到 Z:）"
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
            # 根目录必须显式。以前这里写死 root=""：net use 第一次问 PROPFIND / 时
            # Agent 收到的是裸反斜杠，os.path.exists("\") 在 Windows 上落到「当前
            # 驱动器根」，换个 Agent 的 cwd 就 404，然后被 net use 报成 67（找不到
            # 网络名），用户看到的却是「BasicAuthLevel 太严」——归因全错。
            sess.root = netdrive.remote_root(remote, share_path)
            if not sess.root:
                return False, "目标盘不合法（应为 C: 到 Z:）"
            backend = DavBackend(self.agent, root=sess.root, read_only=read_only,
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
            # ① 先按 Explorer 的方式问一次自己的端点：端点/根路径的问题在这里暴露，
            #    不要留到 net use —— 那一步只会回一句含糊的 67。
            ok, note = self._dav_selftest(sess.dav.port, sess.dav_user,
                                          sess.dav_password, sess.root)
            self.on_log(note, "done" if ok else "err")
            if not ok:
                self._close_dav(sess)
                return False, note
            # ② WebClient 没就绪时 net use 必失败，先卡住并把要做什么说清
            ok, note = self._webclient_gate()
            self.on_log(note, "done" if ok else "err")
            if not ok:
                self._close_dav(sess)
                return False, ("本机 WebClient 还没准备好：%s。先解决它再挂载，"
                               "否则 net use 只会回「找不到网络名」。" % note)
            ok, note = netuse.mount("webdav", "127.0.0.1", sess.drive,
                                    webdav_port=sess.dav.port,
                                    webdav_user=sess.dav_user,
                                    webdav_password=sess.dav_password,
                                    webdav_path=sess.dav.url_prefix + "/")
            if not ok and "67" in note:
                # 重定向器对路径形态很挑：子目录失败就回退根再试一次（两者映射同一棵树）
                self.on_log("挂载 %s 失败（67），回退根路径再试一次…" % sess.dav.url,
                            "warn")
                ok, note = netuse.mount("webdav", "127.0.0.1", sess.drive,
                                        webdav_port=sess.dav.port,
                                        webdav_user=sess.dav_user,
                                        webdav_password=sess.dav_password,
                                        webdav_path="/")
                if not ok:
                    note += self._proxy_hint()
            if not ok:
                self._close_dav(sess)
                return False, note
            sess.uri = sess.dav.url
            sess.mounted = True
            self.session = sess
            return True, "已挂载 %s → %s（根 %s，经 Agent 转发，只读=%s）" % (
                sess.drive, sess.uri, sess.root, "是" if read_only else "否")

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
