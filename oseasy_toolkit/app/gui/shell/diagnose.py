# -*- coding: utf-8 -*-
'''诊断信息：把排障要先问的那几件事一次拼好，用户复制一段就够。

format_report() 是纯函数（只吃 dict 和可选的体检行），所以能在非 Windows 上单测；
collect_info() 负责收集本机事实，show() 只负责把它显示出来。
'''
from __future__ import annotations

import os
import platform
import sys
import tkinter as tk
from tkinter import filedialog, ttk

from oseasy_toolkit.config import app_info, limits, paths
from oseasy_toolkit.version import __version__

__all__ = ['FIELDS', 'log_dir', 'ensure_log_dir', 'collect_info',
           'format_report', 'pad', 'show']

#: 报告里的字段顺序与中文标签（新增字段只改这里）
FIELDS = (
    ('version', '版本'),
    ('version_date', '版本日期'),
    ('python', 'Python'),
    ('platform', '系统'),
    ('admin', '管理员'),
    ('theme', '主题'),
    ('frozen', '打包运行'),
    ('exe', '解释器'),
    ('cwd', '工作目录'),
    ('log_dir', '日志目录'),
)


def log_dir():
    '''日志目录：可执行文件旁边的 logs/（开发态即仓库根）。

    目录名在 config/paths.py（LOG_DIRNAME），这里只决定「相对于谁」。
    '''
    try:
        base = os.path.dirname(os.path.abspath(sys.argv[0] or '.'))
    except Exception:
        base = os.getcwd()
    return paths.log_dir(base)


def ensure_log_dir():
    '''建好日志目录并返回路径；建不出来返回 None。'''
    path = log_dir()
    try:
        if not os.path.isdir(path):
            os.makedirs(path)
        return path
    except OSError:
        return None


def _is_admin():
    if sys.platform != 'win32':
        return '否（非 Windows）'
    try:
        import ctypes
        return '是' if ctypes.windll.shell32.IsUserAnAdmin() else '否（权限受限）'
    except Exception:
        return '未知'


def collect_info(app=None):
    '''收集本机事实。任何一项失败都不抛出，只在字段里写原因。'''
    info = {}
    info['version'] = __version__
    info['version_date'] = app_info.VERSION_DATE
    info['python'] = '%s（%d 位）' % (sys.version.split()[0],
                                     64 if sys.maxsize > 2 ** 32 else 32)
    info['platform'] = platform.platform()
    info['admin'] = _is_admin()
    info['theme'] = getattr(app, 'theme_name', '未知') if app is not None else '未知'
    info['frozen'] = '是' if getattr(sys, 'frozen', False) else '否（源码运行）'
    info['exe'] = sys.executable
    info['cwd'] = os.getcwd()
    info['log_dir'] = log_dir()
    return info


def pad(text, width=limits.DIAGNOSE_LABEL_WIDTH):
    '''按显示宽度补空格：中文算两列，西文算一列，否则报告里对不齐。'''
    used = 0
    for char in text:
        used += 2 if ord(char) > 0x2E80 else 1
    return text + ' ' * max(1, width - used)


def format_report(info, rows=None):
    '''拼成多行文本。rows 是 actions.survey() 的 key/title/ok/note 四元组列表。'''
    lines = []
    lines.append('== OsEasy-ToolKit 诊断信息 ==')
    for key, label in FIELDS:
        lines.append(pad(label + ':', 10) + str(info.get(key, '?')))
    if rows:
        lines.append('')
        lines.append('-- 管控组件可用性（%d 项）--' % len(rows))
        for row in rows:
            key, title, ok, note = row
            flag = '可用' if ok else '不可用'
            lines.append(pad(flag, 7) + pad(title, 26) + (note or '').strip())
    lines.append('')
    lines.append('（把这段完整贴给对方，能省掉大部分来回追问。）')
    return '\n'.join(lines)


def show(app):
    '''弹窗展示诊断信息，带「复制全部」「保存为」「关闭」。'''
    info = collect_info(app)
    rows = None
    try:
        from oseasy_toolkit.features.unlock import actions
        rows = actions.survey()
    except Exception as exc:
        rows = [('?', '体检失败', False, '%s: %s' % (type(exc).__name__, exc))]
    text = format_report(info, rows)

    win = tk.Toplevel(app)
    win.title('诊断信息')
    win.geometry('760x520')
    win.transient(app)

    frame = ttk.Frame(win, padding=8)
    frame.pack(fill='both', expand=True)
    box = ttk.Frame(frame)
    box.pack(fill='both', expand=True)
    body = tk.Text(box, wrap='none', height=20)
    yscroll = ttk.Scrollbar(box, orient='vertical', command=body.yview)
    body.configure(yscrollcommand=yscroll.set)
    body.insert('1.0', text)
    body.configure(state='disabled')
    body.pack(side='left', fill='both', expand=True)
    yscroll.pack(side='right', fill='y')

    bar = ttk.Frame(frame)
    bar.pack(fill='x', pady=(6, 0))

    def copy_all():
        try:
            win.clipboard_clear()
            win.clipboard_append(text)
            win.update()
            win.title('诊断信息（已复制）')
        except tk.TclError:
            pass

    def save_as():
        path = filedialog.asksaveasfilename(parent=win, title='保存诊断信息',
                                            initialfile='diagnose.txt',
                                            defaultextension='.txt')
        if not path:
            return
        try:
            with open(path, 'w', encoding='utf-8') as handle:
                handle.write(text)
        except OSError as exc:
            win.title('诊断信息（保存失败：%s）' % exc)
            return
        win.title('诊断信息（已保存）')

    ttk.Button(bar, text='复制全部', command=copy_all).pack(side='left')
    ttk.Button(bar, text='保存为…', command=save_as).pack(side='left', padx=6)
    ttk.Button(bar, text='关闭', command=win.destroy).pack(side='right')
    ttk.Label(frame, text='组件可用性一栏会去探测本机设备与服务，慢一点是正常的。',
              foreground='#666666').pack(anchor='w', pady=(4, 0))
    return win
