# -*- coding: utf-8 -*-
'''「解锁」页：顶部执行区（含自定义循环）+ 四组动作 + 右侧日志。

页面只做三件事：渲染 domain 的动作表、把勾选交给 features.unlock 执行、把结果写进日志。
IOCTL 全在 platform.win 里，本页不碰 ctypes。

布局用 Panedwindow 而不是两列 grid：日志控件建议宽度很大，grid 的 weight 会被它带偏，
左列右侧就会空出一条。Panedwindow 按权重分配且可拖动，顺带把这条空白去掉。
'''
from __future__ import annotations

import time
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.interval import IntervalField
from oseasy_toolkit.app.gui.common.widgets import LogPanel
from oseasy_toolkit.domain import unlock_plan
from oseasy_toolkit.features.unlock import LoopRunner, actions, validate_interval


def _ts():
    return time.strftime('%Y%m%d-%H%M%S')


class UnlockTab(ttk.Frame):
    '''解锁页：顶部执行/循环 + 四组动作勾选 + 日志。'''

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.loop = None
        self._running = False
        self._busy = False
        self.vars = {}
        self.marks = {}
        self.checks = {}
        self.available = {}

        panes = ttk.Panedwindow(self, orient='horizontal')
        panes.pack(fill='both', expand=True)
        left = ttk.Frame(panes)
        right = ttk.Frame(panes)
        panes.add(left, weight=3)
        panes.add(right, weight=2)
        self.panes = panes

        top = ttk.LabelFrame(left, text='执行', padding=6)
        top.grid(row=0, column=0, sticky='we')
        top.columnconfigure(1, weight=1)

        self.v_head = tk.StringVar(value='状态：正在检测…')
        ttk.Label(top, textvariable=self.v_head).grid(row=0, column=0, sticky='w')
        ttk.Button(top, text='刷新状态', command=self.refresh).grid(row=0, column=1,
                                                                sticky='e')

        buttons = ttk.Frame(top)
        buttons.grid(row=1, column=0, columnspan=2, sticky='w', pady=(6, 0))
        self.btn_sel = ttk.Button(buttons, text='执行勾选项', command=self.run_selected)
        self.btn_sel.pack(side='left')
        self.btn_all = ttk.Button(buttons, text='一键全部解锁', command=self.run_all)
        self.btn_all.pack(side='left', padx=6)
        ttk.Button(buttons, text='全选', command=lambda: self._check_all(True)).pack(side='left',
                                                                                  padx=(12, 0))
        ttk.Button(buttons, text='全不选', command=lambda: self._check_all(False)).pack(side='left',
                                                                                    padx=4)

        loop_row = ttk.Frame(top)
        loop_row.grid(row=2, column=0, columnspan=2, sticky='w', pady=(6, 0))
        ttk.Label(loop_row, text='循环重复执行勾选项，每').pack(side='left')
        from oseasy_toolkit.features.preferences import timing
        self._timing = timing
        self.v_interval = tk.StringVar(value=str(timing.get_int('unlock.interval_ms')))
        ttk.Entry(loop_row, textvariable=self.v_interval, width=7).pack(side='left', padx=4)
        ttk.Label(loop_row, text='毫秒').pack(side='left')
        self.btn_loop_start = ttk.Button(loop_row, text='开始循环', command=self.start)
        self.btn_loop_start.pack(side='left', padx=(10, 0))
        self.btn_loop_stop = ttk.Button(loop_row, text='停止', command=self.stop, state='disabled')
        self.btn_loop_stop.pack(side='left', padx=4)
        IntervalField(loop_row, 'patch.unlock_step_ms', label='步骤等待',
                      on_error=lambda m: self._log(m, 'warn')).pack(side='left', padx=(16, 0))
        self.v_loop = tk.StringVar(value='循环：未启动')
        ttk.Label(top, textvariable=self.v_loop).grid(row=3, column=0, columnspan=2,
                                                      sticky='w', pady=(4, 0))
        tip = ('学生端会反复补发锁定策略（广播开始、黑屏肃静、策略心跳），单次放行顶不住时用循环。')
        ttk.Label(top, text=tip, foreground='#666666', wraplength=560,
                  justify='left').grid(row=4, column=0, columnspan=2, sticky='w',
                                       pady=(4, 0))

        groups = ttk.Frame(left)
        groups.grid(row=1, column=0, sticky='nsew', pady=(6, 0))
        groups.columnconfigure(0, weight=1)
        for index, group in enumerate(unlock_plan.by_group()):
            title, items = group
            box = ttk.LabelFrame(groups, text=title, padding=6)
            box.grid(row=index, column=0, sticky='we', pady=(0, 6))
            box.columnconfigure(0, weight=1)
            for row, action in enumerate(items):
                self._add_action_row(box, action, row)

        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        log_box = ttk.LabelFrame(right, text='日志', padding=4)
        log_box.pack(fill='both', expand=True)
        self.log = LogPanel(log_box, height=24)
        self.log.pack(fill='both', expand=True)
        bar = ttk.Frame(log_box)
        bar.pack(fill='x', pady=(2, 0))
        ttk.Button(bar, text='清空', command=self.log.clear).pack(side='right')
        ttk.Button(bar, text='保存', command=self.save_log).pack(side='right', padx=4)

        for key in unlock_plan.default_keys():
            if key in self.vars:
                self.vars[key].set(True)

        self._log('就绪：勾选要做的动作后点「执行勾选项」；不确定先点「刷新状态」。', 'info')
        self._log('不可用的项会变灰（组件没装/驱动没加载/非管理员）。', 'info')
        self.after(150, self.refresh)

    # ---------------------------------------------------------- 行
    def _add_action_row(self, parent, action, row):
        var = tk.BooleanVar(value=False)
        self.vars[action.key] = var
        mark = tk.StringVar(value='…')
        self.marks[action.key] = mark
        line = ttk.Frame(parent)
        line.grid(row=row * 2, column=0, sticky='we')
        check = ttk.Checkbutton(line, text=action.title, variable=var)
        check.pack(side='left')
        self.checks[action.key] = check
        ttk.Label(line, textvariable=mark, width=5).pack(side='right')
        ttk.Label(parent, text=action.hint, foreground='#666666', wraplength=520,
                  justify='left').grid(row=row * 2 + 1, column=0, sticky='w', padx=(20, 0))

    def _check_all(self, value):
        for key, var in self.vars.items():
            if value and not self.available.get(key, True):
                continue
            var.set(bool(value))

    # ---------------------------------------------------------- 日志
    def _log(self, text, tag='info'):
        try:
            self.log.log(text, tag)
        except tk.TclError:
            pass

    def save_log(self):
        default = 'unlock_%s.log' % _ts()
        path = filedialog.asksaveasfilename(parent=self, title='保存日志',
                                            initialfile=default, defaultextension='.log')
        if not path:
            return
        try:
            with open(path, 'w', encoding='utf-8') as fh:
                fh.write(self.log.dump())
        except OSError as exc:
            self._log('保存失败：%s' % exc, 'err')
            return
        self._log('日志已保存到 %s' % path, 'done')

    # ---------------------------------------------------------- 状态
    def refresh(self):
        if self.app.run_remote(["unlock", "--status", "--json"], on_log=self._log,
                               label="解锁状态体检"):
            return
        if self._busy:
            return
        self._busy = True
        self.v_head.set('状态：正在检测设备与服务…')
        self.app.bg.submit(actions.survey, on_done=self._survey_done,
                           on_error=self._survey_failed)

    def _survey_done(self, rows):
        self._busy = False
        rows = rows or []
        good = 0
        for row in rows:
            key, title, ok, note = row
            self.available[key] = bool(ok)
            mark = self.marks.get(key)
            if mark is not None:
                mark.set('可用' if ok else '不可用')
            check = self.checks.get(key)
            if check is not None:
                check.state(['!disabled'] if ok else ['disabled'])
            if ok:
                good += 1
                continue
            if self.vars.get(key) is not None and self.vars[key].get():
                self.vars[key].set(False)
            self._log('不可用：%s（%s）' % (title, note or '原因未知'), 'warn')
        self.v_head.set('状态：%d/%d 个动作当前可用' % (good, len(rows)))

    def _survey_failed(self, exc):
        self._busy = False
        self.v_head.set('状态：检测失败')
        self._log('状态检测异常：%s' % exc, 'err')

    # ---------------------------------------------------------- 执行
    def _selected(self):
        return [key for key, var in self.vars.items()
                if var.get() and self.available.get(key, True)]

    def run_selected(self):
        keys = self._selected()
        if not keys:
            self._log('没有勾选可用的动作。', 'warn')
            return
        if self.app.run_remote(["unlock", "--run", ",".join(keys), "--json"],
                               on_log=self._log, label="解锁 %d 项" % len(keys)):
            return
        self._run(keys)

    def run_all(self):
        known = [key for key in unlock_plan.ACTION_KEYS if self.available.get(key, True)]
        if not known:
            self._log('当前没有任何可用动作，先点「刷新状态」看原因。', 'warn')
            return
        self._log('一键解锁：本次可用 %d 项。' % len(known), 'info')
        if self.app.run_remote(["unlock", "--run", ",".join(known), "--json"],
                               on_log=self._log, label="一键解锁 %d 项" % len(known)):
            return
        self._run(known)

    def _run(self, keys):
        if self._busy:
            self._log('上一批还在执行，请等它结束。', 'warn')
            return
        self._busy = True
        self._log('=' * 56, 'head')
        self._log('开始执行 %d 个动作：%s' % (len(keys), ', '.join(keys)), 'head')

        def work():
            collected = []
            for key in keys:
                result = actions.run_one(key)
                collected.append(result)
                self.app.bg.post(lambda r=result: self._log_result(r))
            return collected

        self.app.bg.submit(work, on_done=self._run_done, on_error=self._run_failed)

    def _log_result(self, result):
        tag = 'done' if result.ok else 'err'
        head = 'OK' if result.ok else 'FAIL'
        self._log('%s %s：%s' % (head, result.title, result.detail or '无输出'), tag)

    def _run_done(self, results):
        self._busy = False
        results = results or []
        ok = sum(1 for item in results if item.ok)
        self._log('执行结束：成功 %d / %d。' % (ok, len(results)), 'head')
        self.refresh()

    def _run_failed(self, exc):
        self._busy = False
        self._log('执行异常：%s' % exc, 'err')

    # ---------------------------------------------------------- 循环
    def _unlock_options(self):
        from oseasy_toolkit.features.unlock import UnlockOptions
        value = validate_interval(self.v_interval.get().strip())
        self._timing.set_value('unlock.interval_ms', str(value))
        return UnlockOptions(interval_ms=value, clear_spec=False)

    def start(self):
        if self._running:
            return
        keys = self._selected()
        if not keys:
            self._log('循环要先勾选可用动作。', 'warn')
            return
        try:
            opts = self._unlock_options()
        except ValueError as exc:
            self._log(str(exc), 'err')
            return
        self.loop = LoopRunner(keys, opts.interval_ms, on_event=self._on_event)
        self._running = True
        self._set_running(True)
        self.v_loop.set('循环：运行中（每 %d 毫秒一轮）' % opts.interval_ms)
        self.app.bg.submit(self.loop.run, on_done=self._loop_done,
                           on_error=self._loop_failed)

    def _on_event(self, kind, data):
        self.app.bg.post(lambda k=kind, d=data: self._handle(k, d))

    def _handle(self, kind, data):
        if kind == 'log':
            text, tag = data
            self._log(text, tag)
            return
        if kind == 'tick':
            self.v_loop.set('循环：第 %d 轮，成功 %d，失败 %d'
                            % (data.get('rounds', 0), data.get('ok', 0),
                               data.get('failed', 0)))

    def _loop_done(self, stats):
        self._running = False
        self._set_running(False)
        stats = stats or {}
        reason = {'giving-up': '连续失败已放弃', 'empty': '没有勾选'}.get(
            stats.get('reason'), '已停止')
        self.v_loop.set('循环：%s · 共 %d 轮' % (reason, stats.get('rounds', 0)))
        self._log('循环结束（%s），耗时 %.1f 秒。'
                  % (reason, stats.get('seconds', 0.0)), 'head')

    def _loop_failed(self, exc):
        self._running = False
        self._set_running(False)
        self.v_loop.set('循环：内部错误')
        self._log('循环异常：%s' % exc, 'err')

    def stop(self):
        if self.loop is not None and self._running:
            self._log('正在停止…（当前一轮收工后退出）', 'warn')
            self.loop.stop()

    def _set_running(self, running):
        self.btn_loop_start.configure(state='disabled' if running else 'normal')
        self.btn_loop_stop.configure(state='normal' if running else 'disabled')

    # ---------------------------------------------------------- 生命周期
    def shutdown(self):
        if self.loop is not None:
            try:
                self.loop.stop()
            except Exception:
                pass
        self._running = False
        try:
            self._set_running(False)
        except tk.TclError:
            pass
