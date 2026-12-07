# -*- coding: utf-8 -*-
"""启动日志：把「正在加载什么、走到哪一步、每步多久」实时写进控制台。

为什么要有这块：Windows 上双击 .py 由 python.exe 拉起，启动前会先弹一个控制台。
窗口出现之前的那几百毫秒到几秒里，它一直是空的 —— 用户只能盯着黑框猜「是不是卡了」。
把启动阶段实时打进去，慢在哪一步一眼就能看见，也省得下次再为「启动慢」来回猜。

三条刻意的取舍：
  * **只在有控制台时说话**：输出被重定向到管道/文件（CI、shots、脚本）时一律安静，
    免得污染别人的输出；要强制开/关用 OSEASY_STARTUP_LOG=1 / OSEASY_NO_STARTUP_LOG=1。
  * **不碰编码**：中文控制台是 cp936，强行改 UTF-8 反而会花屏；只兜住写不出去的字符。
  * **不计时的东西不写**：每行都带本步毫秒与累计毫秒，别让人自己减。
"""
from __future__ import annotations

import os
import sys
import time
import unicodedata

#: 强制开启 / 强制关闭（任选其一，关闭优先）
ENV_ON = "OSEASY_STARTUP_LOG"
ENV_OFF = "OSEASY_NO_STARTUP_LOG"

#: 行宽：名称栏左对齐到这个宽度，数字右对齐，缩进子步骤也能对齐
NAME_WIDTH = 34

_instance = None


def display_width(text):
    """字符串在控制台里占几列：中日韩全角字符算两列。"""
    total = 0
    for char in str(text):
        total += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return total


def pad(text, width):
    """按**显示宽度**右补空格。

    为什么不用 str.ljust：它数的是字符数，而中文在控制台里占两列 —— 用 ljust 排出来
    的表格看着是歪的，越长的中文名歪得越多。
    """
    text = str(text)
    return text + " " * max(0, int(width) - display_width(text))


def enabled_by_default(stream=None):
    """没有显式指定时是否输出：有控制台就开，管道/文件就关。"""
    if os.environ.get(ENV_OFF):
        return False
    if os.environ.get(ENV_ON):
        return True
    stream = sys.stdout if stream is None else stream
    try:
        return bool(stream.isatty())
    except Exception:            # noqa: BLE001 - 没有 fileno 的流一律当「没有控制台」
        return False


class StartupLog(object):
    """启动计时器与输出器。enabled=False 时所有方法都是空操作（但计时仍然正确）。"""

    def __init__(self, enabled=None, stream=None, clock=None):
        self.stream = stream if stream is not None else sys.stdout
        self.clock = clock or time.perf_counter
        self.enabled = (enabled_by_default(self.stream) if enabled is None
                        else bool(enabled))
        self.t0 = self.clock()
        self.marked_at = self.t0
        self._rows = []          # [(名称, 累计 ms, 本步 ms)]
        self._stack = []         # begin() 未结束的层

    # ---- 输出 ----
    def _emit(self, text):
        if not self.enabled:
            return
        try:
            self.stream.write(text + "\n")
            self.stream.flush()
        except UnicodeEncodeError:
            # 控制台编码装不下某个字符：退成可编码的形式，绝不让日志把启动搞崩
            try:
                self.stream.write(text.encode("ascii", "replace").decode("ascii") + "\n")
                self.stream.flush()
            except Exception:    # noqa: BLE001
                pass
        except Exception:        # noqa: BLE001 - 控制台已关也别影响启动
            pass

    def banner(self, title, lines=()):
        """开头的几行身份信息（版本/Python/系统）。"""
        self._emit(str(title))
        for line in lines:
            self._emit("  " + str(line))
        self._emit("-" * (NAME_WIDTH + 24))

    # ---- 计时 ----
    def elapsed_ms(self):
        return (self.clock() - self.t0) * 1000.0

    def rows(self):
        return list(self._rows)

    def rows_text(self):
        """策略/测试用：[(阶段, 累计 ms, 本步 ms)] 的可读版本。"""
        return ["%-*s %8.1f ms  (+%.1f)" % (NAME_WIDTH, name, total, step)
                for name, total, step in self._rows]

    def _record(self, name, indent):
        now = self.clock()
        total = (now - self.t0) * 1000.0
        step = (now - self.marked_at) * 1000.0
        self.marked_at = now
        self._rows.append((name, total, step))
        return total, step, indent

    def _line(self, name, step, total, indent=0):
        """一行「名称 + 本步 + 累计」，名称按显示宽度对齐。"""
        label = "  " * int(indent) + str(name)
        return "%s%8.1f ms  累计%8.1f ms" % (pad(label, NAME_WIDTH), step, total)

    def mark(self, name, indent=0, note=""):
        """一步做完就记一笔：本步耗时 = 与上一个标记的差。返回本步毫秒。"""
        total, step, _indent = self._record(name, indent)
        label = "%s（%s）" % (name, note) if note else name
        self._emit(self._line(label, step, total, indent))
        return step

    def took(self, name, seconds, indent=0):
        """已知耗时的一笔（例如「建页 挂载」）：不打乱 标记 之间的节奏。"""
        ms = float(seconds) * 1000.0
        total = self.elapsed_ms()
        self._rows.append((name, total, ms))
        self._emit(self._line(name, ms, total, indent))
        return ms

    def begin(self, name):
        """开始一个大步骤：**先**把名字打出来，慢的时候能看见卡在哪。"""
        self._stack.append((name, self.marked_at))
        self._emit("-> %s" % name)
        return self

    def end(self, note=""):
        """结束 begin() 的步骤，打印本步与累计耗时。"""
        if not self._stack:
            return 0.0
        name, started = self._stack.pop()
        now = self.clock()
        step = (now - started) * 1000.0
        total = (now - self.t0) * 1000.0
        self.marked_at = now
        self._rows.append((name, total, step))
        tail = ("（%s）" % note) if note else ""
        self._emit("<- " + self._line(name + tail, step, total, 0).lstrip())
        return step

    def note(self, text, indent=1):
        """一行说明，不计时（例如「其余页签点开时才建」）。"""
        self._emit("%s- %s" % ("  " * int(indent), text))

    def summary(self, limit=3):
        """收尾：总耗时 + 最慢的几步，一眼看出下一步该优化谁。"""
        total = self.elapsed_ms()
        self._emit("-" * (NAME_WIDTH + 24))
        self._emit("启动完成：%.1f ms，共 %d 步" % (total, len(self._rows)))
        slow = sorted(self._rows, key=lambda one: -one[2])[:limit]
        if slow:
            self._emit("最慢：%s" % "，".join(
                "%s %.1f ms" % (name, step) for name, _total, step in slow))
        return total


def get():
    """全局单例：入口与建窗处共用同一个计时器，不用层层传参。"""
    global _instance
    if _instance is None:
        _instance = StartupLog()
    return _instance


def reset(instance=None):
    """测试用：换掉/清掉单例。"""
    global _instance
    _instance = instance
    return _instance


# ---------------------------------------------------------------- 导入计时
#
# 启动里最大的一块往往是 import。要不要拆开看？要 —— 但**不能**改导入结构，
# 所以这里只在 sys.meta_path 上包一层，记下每个模块 exec 用了多久，最后报最慢的几个。
# 任何一步出问题都只是「没有这份明细」，绝不影响导入本身。


class _ImportBook(object):
    """导入账本：按调用栈记「总耗时」与**自身耗时**。

    为什么按栈记：exec 一个包会把子模块一起导进来，子模块的 exec 嵌在父模块的
    exec 里。用栈在退出时把子模块的时间从父模块里扣掉，才能看出「这份时间到底花在
    谁身上」—— 否则排行榜永远是 app / window 这些父级，等于没说。
    """

    def __init__(self):
        self.rows = {}           # name -> {"total": ms, "self": ms}
        self.stack = []          # [[name, started, children_ms]]

    def enter(self, name):
        self.stack.append([name, time.perf_counter(), 0.0])

    def exit(self):
        if not self.stack:
            return
        name, started, children = self.stack.pop()
        total = (time.perf_counter() - started) * 1000.0
        self.rows[name] = {"total": total, "self": max(0.0, total - children)}
        if self.stack:
            self.stack[-1][2] += total


class _TimingLoader(object):
    """包住真实 loader，只给 exec_module 掐表。其余属性原样转发。"""

    def __init__(self, inner, book):
        self._inner = inner
        self._book = book

    def create_module(self, spec):
        factory = getattr(self._inner, "create_module", None)
        return factory(spec) if factory is not None else None

    def exec_module(self, module):
        self._book.enter(module.__name__)
        try:
            self._inner.exec_module(module)
        finally:
            self._book.exit()

    def __getattr__(self, name):
        return getattr(self._inner, name)


class _TimingFinder(object):
    """包住一个 meta_path 查找器：命中目标前缀时，把 spec.loader 换成计时版。"""

    def __init__(self, inner, book, prefix):
        self._inner = inner
        self._book = book
        self._prefix = prefix

    def find_spec(self, fullname, path=None, target=None):
        spec = self._inner.find_spec(fullname, path, target)
        if spec is not None and fullname.startswith(self._prefix):
            loader = getattr(spec, "loader", None)
            if loader is not None and hasattr(loader, "exec_module"):
                try:
                    spec.loader = _TimingLoader(loader, self._book)
                except Exception:            # noqa: BLE001
                    pass
        return spec

    def __getattr__(self, name):
        return getattr(self._inner, name)


def track_imports(prefix="oseasy_toolkit."):
    """开始记录模块导入耗时，返回令牌（book 是账本，saved 是原 meta_path）。"""
    token = {"book": _ImportBook(), "saved": list(sys.meta_path), "prefix": prefix}
    try:
        for index, finder in enumerate(list(sys.meta_path)):
            if hasattr(finder, "find_spec"):
                sys.meta_path[index] = _TimingFinder(finder, token["book"], prefix)
    except Exception:                # noqa: BLE001 - 记不了就不记，导入照常
        untrack_imports(token)
    return token


def untrack_imports(token):
    """还原 meta_path（令牌无效则忽略）。"""
    try:
        saved = token.get("saved")
        if saved:
            sys.meta_path[:] = saved
    except Exception:                # noqa: BLE001
        pass


def slow_imports(token, limit=5, min_ms=0.5, prefix=""):
    """令牌里**自身**最慢的几个模块（过滤掉近乎瞬间的）。

    自身耗时由 _ImportBook 在导入栈上算好：父模块的时间已经扣掉了子模块。
    """
    book = token.get("book") if token else None
    rows = []
    for name, one in (getattr(book, "rows", {}) or {}).items():
        ms = one.get("self", 0.0)
        if ms < min_ms:
            continue
        if prefix and name.startswith(prefix):
            name = name[len(prefix):]
        rows.append((name, ms))
    rows.sort(key=lambda one: -one[1])
    return rows[:limit]


__all__ = ["ENV_ON", "ENV_OFF", "NAME_WIDTH", "StartupLog", "enabled_by_default",
           "get", "reset", "track_imports", "untrack_imports", "slow_imports"]
