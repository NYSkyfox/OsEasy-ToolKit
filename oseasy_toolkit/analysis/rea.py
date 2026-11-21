# -*- coding: utf-8 -*-
"""REA MCP 常驻客户端与文件队列调用（路径可用环境变量覆盖）。"""
from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time

DEFAULT_NODE = os.environ.get("REA_NODE", "/usr/local/bin/node")
DEFAULT_ENTRY = os.environ.get("REA_ENTRY", "/usr/local/lib/node_modules/rea-agents/scripts/rea.mjs")
PROTOCOL = "2026-07-28"


def child_env():
    env = dict(os.environ)
    env.setdefault("GHIDRA_INSTALL_DIR", "/opt/ghidra-host/ghidra")
    env.setdefault("JAVA_HOME", "/opt/ghidra-host/jdk21")
    env.setdefault("REA_GHIDRA_STARTUP_TIMEOUT_MS", "2400000")
    return env


class Mcp(object):
    """起一个 rea mcp 子进程，复用同一个 Ghidra 会话。"""

    def __init__(self, node=None, entry=None, timeout=120):
        self.node = node or DEFAULT_NODE
        self.entry = entry or DEFAULT_ENTRY
        self.p = subprocess.Popen([self.node, self.entry, "mcp"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, env=child_env(), bufsize=0)
        self.id = 0
        self.q = queue.Queue()
        self.err = []
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._errreader, daemon=True).start()
        self.rpc("initialize", {"protocolVersion": PROTOCOL, "capabilities": {},
                                "clientInfo": {"name": "oseasy-toolkit", "version": "1.0"}},
                 timeout=timeout)
        self.notify("notifications/initialized", {})

    def _reader(self):
        for line in self.p.stdout:
            line = line.strip()
            if not line:
                continue
            try:
                self.q.put(json.loads(line))
            except Exception:
                pass

    def _errreader(self):
        for line in self.p.stderr:
            self.err.append(line.decode("utf-8", "replace").rstrip())

    def notify(self, method, params):
        msg = json.dumps({"jsonrpc": "2.0", "method": method, "params": params})
        self.p.stdin.write((msg + "\n").encode())
        self.p.stdin.flush()

    def rpc(self, method, params, timeout=1800):
        self.id += 1
        mid = self.id
        msg = json.dumps({"jsonrpc": "2.0", "id": mid, "method": method, "params": params})
        self.p.stdin.write((msg + "\n").encode())
        self.p.stdin.flush()
        deadline = time.time() + timeout
        while time.time() < deadline:
            try:
                m = self.q.get(timeout=5)
            except queue.Empty:
                if self.p.poll() is not None:
                    raise RuntimeError("rea mcp died: " + "\n".join(self.err[-30:]))
                continue
            if m.get("id") == mid:
                if "error" in m:
                    raise RuntimeError(json.dumps(m["error"])[:4000])
                return m.get("result")
        raise TimeoutError("%s timed out after %ss" % (method, timeout))

    def tool(self, name, args, timeout=1800):
        return self.rpc("tools/call", {"name": name, "arguments": args}, timeout=timeout)

    def close(self):
        try:
            self.p.terminate()
            self.p.wait(timeout=20)
        except Exception:
            self.p.kill()


def payload(res):
    """把 MCP tools/call 结果解成 Python 对象。"""
    if isinstance(res, dict) and "content" in res:
        txt = "".join(c.get("text", "") for c in res["content"] if c.get("type") == "text")
        try:
            return json.loads(txt)
        except Exception:
            return {"_raw": txt, "_isError": res.get("isError")}
    return res


def call_via_daemon(workdir, tool, args, timeout=1800):
    """向已运行的 rea_daemon 提交一次调用并等待结果。"""
    import uuid
    reqdir = os.path.join(workdir, "req")
    resdir = os.path.join(workdir, "res")
    if not os.path.isdir(reqdir):
        raise RuntimeError("daemon workdir 无效: %s" % workdir)
    rid = uuid.uuid4().hex[:16]
    req = {"id": rid, "tool": tool, "args": args, "timeout": timeout}
    tmp = os.path.join(reqdir, rid + ".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(req, f, ensure_ascii=False)
    os.replace(tmp, os.path.join(reqdir, rid + ".json"))
    path = os.path.join(resdir, rid + ".json")
    deadline = time.time() + timeout + 30
    while time.time() < deadline:
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                out = json.load(f)
            if not out.get("ok"):
                raise RuntimeError(out.get("error", "unknown daemon error"))
            return out.get("result")
        time.sleep(0.3)
    raise TimeoutError("daemon call %s timed out" % tool)


def run_daemon(target, workdir, on_log=None):
    """常驻：打开 target 并循环服务 req/。阻塞，适合作为后台任务。"""
    log = on_log or (lambda text, tag="info": None)
    import glob
    import shutil
    import traceback
    reqdir = os.path.join(workdir, "req")
    resdir = os.path.join(workdir, "res")
    for d in (reqdir, resdir):
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d, exist_ok=True)
    status = os.path.join(workdir, "status.txt")

    def st(msg):
        with open(status, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%H:%M:%S"), msg))
        log(msg)

    m = Mcp()
    st("daemon up for %s" % target)
    try:
        t0 = time.time()
        r = payload(m.tool("open_binary", {"path": target}, timeout=7200))
        st("open_binary -> %.1fs %s" % (time.time() - t0, json.dumps(r)[:120]))
        t0 = time.time()
        payload(m.tool("binary_overview", {}, timeout=7200))
        st("warmup overview -> %.1fs" % (time.time() - t0))
        st("READY")
        while True:
            files = sorted(glob.glob(os.path.join(reqdir, "*.json")))
            if not files:
                time.sleep(0.3)
                continue
            for path in files:
                try:
                    req = json.load(open(path, encoding="utf-8"))
                except Exception:
                    continue
                os.unlink(path)
                rid = req["id"]
                t0 = time.time()
                out = {"id": rid, "tool": req.get("tool"), "args": req.get("args", {})}
                try:
                    out["ok"] = True
                    out["result"] = payload(m.tool(req["tool"], req.get("args", {}),
                                                   timeout=req.get("timeout", 3600)))
                except Exception as exc:
                    out["ok"] = False
                    out["error"] = str(exc)[:4000]
                out["seconds"] = round(time.time() - t0, 2)
                tmp = os.path.join(resdir, rid + ".json.tmp")
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(out, f, ensure_ascii=False)
                os.replace(tmp, os.path.join(resdir, rid + ".json"))
                st("%s %s ok=%s %ss" % (rid, req.get("tool"), out["ok"], out["seconds"]))
    except Exception:
        st("FATAL " + traceback.format_exc()[-2000:])
    finally:
        m.close()
