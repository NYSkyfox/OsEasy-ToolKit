# -*- coding: utf-8 -*-
'''「解锁」页：按四组把能解的东西列全，勾选后执行，右侧看日志。

页面只做三件事：渲染 domain 的动作表、把勾选交给 features.unlock.actions 执行、
把结果写进日志。IOCTL 全在 platform.win 里，本页不碰 ctypes。
'''
from __future__ import annotations

import time
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.app.gui.common.interval import IntervalField
from oseasy_toolkit.app.gui.common.widgets import LogPanel
from oseasy_toolkit.domain import unlock_plan
from oseasy_toolkit.features.unlock import (DEFAULT_INTERVAL_MS,
                                             KeyboardUnlocker, UnlockOptions,
                                             actions)
from oseasy_toolkit.platform.win import keyboard_unlock


def _ts():
    return time.strftime('%Y%m%d-%H%M%S')


class UnlockTab(ttk.Frame):
    '''解锁页：动作分组勾选 + 键盘循环放行 + 日志。'''

    def __init__(self, parent, app):
        ttk.Frame.__init__(self, parent, padding=6)
        self.app = app
        self.unlocker = None
        self._running = False
        self._busy = False
        self.vars = {}
        self.marks = {}

        left = ttk.Frame(self)
        left.grid(row=0, column=0, sticky='nsew', padx=(0, 6))

        head = ttk.Frame(left)
        head.grid(row=0, column=0, sticky='we')
        self.v_head = tk.StringVar(value='状态：正在检测…')
        ttk.Label(head, textvariable=self.v_head).pack(side='left')
        ttk.Button(head, text='刷新状态', command=self.refresh).pack(side='right')

        groups = ttk.Frame(left)
        groups.grid(row=1, column=0, sticky='nsew', pady=(6, 0))
        groups.columnconfigure(0, weight=1)
        for index, (title, items) in enumerate(unlock_plan.by_group()):
            box = ttk.LabelFrame(groups, text=title, padding=6)
            box.grid(row=index, column=0, sticky='we', pady=(0, 6))
            box.columnconfigure(0, weight=1)
            for row, action in enumerate(items):
                self._add_action_row(box, action, row)

        self.cycle = ttk.LabelFrame(
            left, text='键盘循环放行（屏幕广播等会反复加锁，用循环顶回去）', padding=6)
        self.cycle.grid(row=2, column=0, sticky='we')
        opts = ttk.Frame(self.cycle)
        opts.pack(anchor='w')
        ttk.Label(opts, text='周期(毫秒)').pack(side='left')
        from oseasy_toolkit.features.preferences import timing
        self._timing = timing
        self.v_interval = tk.StringVar(value=str(timing.get_int('unlock.interval_ms')))
        ttk.Entry(opts, textvariable=self.v_interval, width=8).pack(side='left', padx=6)
        self.v_spec = tk.BooleanVar(value=False)
        ttk.Checkbutton(opts, text='同时清特殊键掩码',
                        variable=self.v_spec).pack(side='left', padx=(8, 0))
        buttons = ttk.Frame(self.cycle)
        buttons.pack(anchor='w', pady=(6, 0))
        self.btn_start = ttk.Button(buttons, text='开始循环', command=self.start)
        self.btn_start.pack(side='left')
        self.btn_stop = ttk.Button(buttons, text='停止', command=self.stop,
                                   state='disabled')
        self.btn_stop.pack(side='left', padx=4)
        ttk.Button(buttons, text='立即一次', command=self.once).pack(side='left')
        self.v_st_kbd = tk.StringVar(value='循环：未启动')
        ttk.Label(self.cycle, textvariable=self.v_st_kbd).pack(anchor='w', pady=(6, 0))

        run = ttk.Frame(left)
        run.grid(row=3, column=0, sticky='we', pady=(8, 0))
        self.btn_all = ttk.Button(run, text='一键全部解锁', command=self.run_all)
        self.btn_all.pack(side='left')
        self.btn_sel = ttk.Button(run, text='执行勾选项', command=self.run_selected)
        self.btn_sel.pack(side='left', padx=6)
        ttk.Button(run, text='全选', command=lambda: self._check_all(True)).pack(
            side='left', padx=(12, 0))
        ttk.Button(run, text='全不选', command=lambda: self._check_all(False)).pack(
            side='left', padx=4)

        step = ttk.Frame(left)
        step.grid(row=4, column=0, sticky='w', pady=(4, 0))
        IntervalField(step, 'patch.unlock_step_ms', label='步骤等待',
                      on_error=lambda m: self._log(m, 'warn')).pack(side='left')

        right = ttk.LabelFrame(self, text='日志', padding=4)
        right.grid(row=0, column=1, sticky='nsew')
        self.log = LogPanel(right, height=26)
        self.log.pack(fill='both', expand=True)
        bar = ttk.Frame(right)
        bar.pack(fill='x', pady=(2, 0))
        ttk.Button(bar, text='清空', command=self.log.clear).pack(side='right')
        ttk.Button(bar, text='保存', command=self.save_log).pack(side='right', padx=4)

        self.columnconfigure(0, weight=3)
        self.columnconfigure(1, weight=2)
        self.rowconfigure(0, weight=1)

        for key in unlock_plan.default_keys():
            if key in self.vars:
                self.vars[key].set(True)

        self._log('就绪：勾选要做的动作后点「执行勾选项」；不确定先点「刷新状态」。', 'info')
        self.after(150, self.refresh)

    # ---------------------------------------------------------- 行
    def _add_action_row(self, parent, action, row):
        var = tk.BooleanVar(value=False)
        self.vars[action.key] = var
        mark = tk.StringVar(value='…')
        self.marks[action.key] = mark
        line = ttk.Frame(parent)
        line.grid(row=row * 2, column=0, sticky='we')
        ttk.Checkbutton(line, text=action.title, variable=var).pack(side='left')
        ttk.Label(line, textvariable=mark, width=5).pack(side='right')
        ttk.Label(parent, text=action.hint, foreground='#666666', wraplength=520,
                  justify='left').grid(row=row * 2 + 1, column=0, sticky='w',
                                       padx=(20, 0))

    def _check_all(self, value):
        for var in self.vars.values():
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
                                            initialfile=default,
                                            defaultextension='.log')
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
        for key, title, ok, note in rows:
            mark = self.marks.get(key)
            if mark is not None:
                mark.set('可用' if ok else '不可用')
            if ok:
                good += 1
            else:
                self._log('不可用：%s（%s）' % (title, note or '原因未知'), 'warn')
        self.v_head.set('状态：%d/%d 个动作当前可用' % (good, len(rows)))

    def _survey_failed(self, exc):
        self._busy = False
        self.v_head.set('状态：检测失败')
        self._log('状态检测异常：%s' % exc, 'err')

    # ---------------------------------------------------------- 执行
    def _selected(self):
        return [key for key, var in self.vars.items() if var.get()]

    def run_selected(self):
        keys = self._selected()
        if not keys:
            self._log('没有勾选任何动作。', 'warn')
            return
        self._run(keys)

    def run_all(self):
        self._run(list(unlock_plan.ACTION_KEYS))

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
        self._log('%s %s：%s' % ('✓' if result.ok else '✗', result.title,
                                 result.detail or '无输出'),
                  'done' if result.ok else 'err')

    def _run_done(self, results):
        self._busy = False
        results = results or []
        ok = sum(1 for item in results if item.ok)
        self._log('执行结束：成功 %d / %d。' % (ok, len(results)), 'head')
        if ok < len(results):
            self._log('未成功的项多半是组件没装、驱动没加载，或没以管理员身份运行。',
                      'warn')
        self.refresh()

    def _run_failed(self, exc):
        self._busy = False
        self._log('执行异常：%s' % exc, 'err')

    # ---------------------------------------------------------- 键盘循环
    def _unlock_options(self):
        raw = self.v_interval.get().strip() or DEFAULT_INTERVAL_MS
        self._timing.set_value('unlock.interval_ms', raw)
        return UnlockOptions(interval_ms=raw,
                             clear_spec=self.v_spec.get()).validated()

    def once(self):
        try:
            opts = self._unlock_options()
        except ValueError as exc:
            self._log(str(exc), 'err')
            return
        if opts.clear_spec:
            ok, msg = keyboard_unlock.clear_spec_mask()
            self._log('清空特殊键掩码：%s' % ('成功' if ok else msg),
                      'done' if ok else 'warn')
        ok, msg = keyboard_unlock.release_once()
        if ok:
            self.v_st_kbd.set('循环：已下发一次解锁')
            self._log('已下发一次放行（0x%08X）。' % keyboard_unlock.IOCTL_RELEASE,
                      'done')
        else:
            self.v_st_kbd.set('循环：解锁失败')
            self._log('解锁失败：%s' % msg, 'err')

    def start(self):
        if self._running:
            return
        try:
            opts = self._unlock_options()
        except ValueError as exc:
            self._log(str(exc), 'err')
            return
        self.unlocker = KeyboardUnlocker(keyboard_unlock, opts,
                                        on_event=self._on_event)
        self._running = True
        self._set_running(True)
        self.v_st_kbd.set('循环：运行中（每 %d 毫秒一次）' % opts.interval_ms)
        self.app.bg.submit(self.unlocker.run, on_done=self._finished,
                           on_error=self._kbd_failed)

    def _on_event(self, kind, data):
        self.app.bg.post(lambda k=kind, d=data: self._handle(k, d))

    def _handle(self, kind, data):
        if kind == 'log':
            text, tag = data
            self._log(text, tag)
            return
        if kind in ('tick', 'done'):
            self.v_st_kbd.set('循环：下发 %d 次，成功 %d，失败 %d'
                              % (data.get('attempts', 0), data.get('ok', 0),
                                 data.get('failed', 0)))

    def _finished(self, stats):
        self._running = False
        self._set_running(False)
        stats = stats or {}
        self._log('循环结束，耗时 %.1f 秒。' % stats.get('seconds', 0.0), 'head')

    def _kbd_failed(self, exc):
        self._running = False
        self._set_running(False)
        self.v_st_kbd.set('循环：内部错误')
        self._log('循环异常：%s' % exc, 'err')

    def stop(self):
        if self.unlocker is not None and self._running:
            self._log('正在停止…（当前一轮收工后退出）', 'warn')
            self.unlocker.stop()

    def _set_running(self, running):
        self.btn_start.configure(state='disabled' if running else 'normal')
        self.btn_stop.configure(state='normal' if running else 'disabled')

    # ---------------------------------------------------------- 生命周期
    def shutdown(self):
        if self.unlocker is not None:
            try:
                self.unlocker.stop()
            except Exception:
                pass
        self._running = False
        try:
            self._set_running(False)
        except tk.TclError:
            pass
