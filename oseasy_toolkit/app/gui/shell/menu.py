# -*- coding: utf-8 -*-
'''菜单栏：文件（保存当前页日志 / 打开日志目录 / 退出）与帮助（快捷键 / 诊断信息 / 关于）。

这两组菜单以前各只有一项（退出、关于），名不副实；现在填成了真正会用到的入口：
排障要的那段环境信息、各页散落的日志保存、以及一张快捷键表。
'''
from __future__ import annotations

import os
import subprocess
import sys
import time
import tkinter as tk
from tkinter import filedialog, messagebox

from oseasy_toolkit.app.gui.constants import SHORTCUTS, TAB_SPECS
from oseasy_toolkit.app.gui.shell import diagnose
from oseasy_toolkit.config import app_info, ui as config_ui
from oseasy_toolkit.version import __version__

__all__ = ['build_menu', 'bind_shortcuts', 'save_current_log', 'open_log_dir',
           'refresh_current', 'show_shortcuts', 'show_about',
           'restart_as', 'restart_as_system', 'restart_as_trusted', 'ELEV_MENU_LABEL']

#: 页面上可能挂着日志面板的属性名（各页历史写法不一）
_LOG_ATTRS = ('log', 'panel', 'pane', 'agent_panel')


#: 目标身份 → 界面文案（确认框标题与提示里用）
_TARGET_TEXT = {'system': 'SYSTEM', 'ti': 'TrustedInstaller'}

#: 文件菜单里那个二级菜单的名字（1.28.10 起两级身份都收在它下面）
ELEV_MENU_LABEL = '尝试提权'

#: 二级菜单的条目，顺序即界面顺序：(身份, 标签)
ELEV_ITEMS = (('system', '以 SYSTEM 重启'), ('ti', '以 TrustedInstaller 重启'))


def restart_as(app, target='system'):
    """「以 <身份> 重启」：本工具自己换身份，并在可见桌面上重新拉起。

    两阶段（阶段 1 建一次性 SYSTEM 任务 → 阶段 2 换令牌后 CreateProcessAsUser），
    细节见 platform/win/elevate.py；要 TrustedInstaller 时后半段在 win/trusted.py。
    这里只做界面该做的三件事：确认、检查前提、触发。
    """
    from oseasy_toolkit.platform.win import elevate
    name = _TARGET_TEXT.get(target, 'SYSTEM')
    title = '以 %s 重启' % name
    if sys.platform != 'win32':
        messagebox.showinfo(title, '该功能仅在 Windows 上可用。')
        return False
    if elevate.already_there(target):
        messagebox.showinfo(title, '当前已经是 %s，无需重启。' % name)
        return False
    if not elevate.is_admin():
        messagebox.showwarning(
            title, '需要管理员权限：请先用「以管理员身份运行」启动本工具，再点这一项。')
        return False
    if not messagebox.askyesno(title, elevate.describe(target) + '\n\n继续？'):
        return False
    argv = [sys.executable, elevate._script_path(), '--elevate-system']
    if elevate.normalize_target(target) != elevate.TARGET_SYSTEM:
        argv += ['--as', elevate.normalize_target(target)]
    try:
        proc = subprocess.Popen(argv)
    except Exception as exc:            # noqa: BLE001 - 启动失败要让人看见
        messagebox.showerror(title, '启动失败：%s' % exc)
        return False
    messagebox.showinfo(
        title,
        '已触发（pid %d）。几秒后会弹出一个 %s 身份的新窗口，这个窗口可以关掉。'
        % (proc.pid, name))
    return True


def restart_as_system(app):
    """菜单项：以 SYSTEM 重启（1.28.8）。"""
    return restart_as(app, 'system')


def restart_as_trusted(app):
    """菜单项：以 TrustedInstaller 重启（1.28.9，比 SYSTEM 再高一级）。"""
    return restart_as(app, 'ti')


def build_menu(app):
    '''在 app 上装菜单栏并绑定全局快捷键，返回 menubar。'''
    # tearoff=False：否则菜单栏最左边会多出一条虚线撕下项（Tk 默认 True）
    menubar = tk.Menu(app, tearoff=False)

    m_file = tk.Menu(menubar, tearoff=False)
    m_file.add_command(label='保存当前页日志', accelerator='Ctrl+S',
                       command=lambda: save_current_log(app))
    m_file.add_command(label='打开日志目录', command=lambda: open_log_dir(app))
    # 提权收进二级菜单：一级菜单只留一个入口，避免同名的两条一直排在那儿
    m_elev = tk.Menu(m_file, tearoff=False)
    for target, label in ELEV_ITEMS:
        m_elev.add_command(label=label,
                           command=lambda t=target: restart_as(app, t))
    m_file.add_cascade(label=ELEV_MENU_LABEL, menu=m_elev)
    m_file.add_separator()
    m_file.add_command(label='退出', accelerator='Ctrl+Q', command=app.on_close)
    menubar.add_cascade(label='文件', menu=m_file)

    m_help = tk.Menu(menubar, tearoff=False)
    m_help.add_command(label='快捷键一览', command=lambda: show_shortcuts(app))
    m_help.add_command(label='诊断信息（可复制）',
                       command=lambda: diagnose.show(app))
    m_help.add_separator()
    m_help.add_command(label='关于', command=lambda: show_about(app))
    menubar.add_cascade(label='帮助', menu=m_help)

    app.config(menu=menubar)
    app.menubar = menubar
    bind_shortcuts(app)
    return menubar


def bind_shortcuts(app):
    '''三条全局快捷键。处理完返回 break，避免再被控件级绑定吃掉。'''
    def on_save(_event=None):
        save_current_log(app)
        return 'break'

    def on_quit(_event=None):
        app.on_close()
        return 'break'

    def on_refresh(_event=None):
        refresh_current(app)
        return 'break'

    for seq, handler in (('<Control-s>', on_save), ('<Control-q>', on_quit),
                         ('<F5>', on_refresh)):
        try:
            app.bind(seq, handler)
        except tk.TclError:
            pass


def _current_page(app):
    '''当前页签 → (页面对象, 显示名)；取不到返回 (None, '')。'''
    nb = getattr(app, 'nb', None)
    if nb is None:
        return None, ''
    try:
        selected = nb.select()
    except tk.TclError:
        return None, ''
    for attr, _cls, title in TAB_SPECS:
        page = getattr(app, attr, None)
        if page is not None and str(page) == str(selected):
            return page, title
    return None, ''


def _log_of(page):
    '''找当前页的日志面板：有的页是 LogPanel，有的是 LogFanout，ARP 页叫 panel。'''
    if page is None:
        return None
    for attr in _LOG_ATTRS:
        obj = getattr(page, attr, None)
        if obj is not None and hasattr(obj, 'dump'):
            return obj
    for attr in ('pane', 'agent_panel'):
        holder = getattr(page, attr, None)
        inner = getattr(holder, 'log', None) if holder is not None else None
        if inner is not None and hasattr(inner, 'dump'):
            return inner
    return None


def save_current_log(app):
    '''把当前页的日志存成文件，默认落到 logs/ 目录。'''
    page, title = _current_page(app)
    panel = _log_of(page)
    if panel is None:
        messagebox.showinfo('保存日志', '当前页没有日志面板。', parent=app)
        return None
    try:
        text = panel.dump()
    except Exception as exc:                    # noqa: BLE001 - 面板坏了也要说清
        messagebox.showerror('保存日志', '读取日志失败：%s: %s' % (type(exc).__name__, exc),
                             parent=app)
        return None
    if not (text or '').strip():
        messagebox.showinfo('保存日志', '当前页日志是空的，没有什么可保存。', parent=app)
        return None
    here = diagnose.ensure_log_dir()
    initial = '%s_%s.log' % ((title or 'log').replace(' ', '_'),
                             time.strftime('%Y%m%d-%H%M%S'))
    path = filedialog.asksaveasfilename(parent=app, title='保存当前页日志',
                                        initialfile=initial,
                                        initialdir=here or os.getcwd(),
                                        defaultextension='.log')
    if not path:
        return None
    try:
        with open(path, 'w', encoding='utf-8') as handle:
            handle.write(text)
    except OSError as exc:
        messagebox.showerror('保存日志', '写入失败：%s' % exc, parent=app)
        return None
    _status(app, '日志已保存：%s' % path)
    return path


def open_log_dir(app):
    '''打开（必要时先建）日志目录。'''
    path = diagnose.ensure_log_dir()
    if path is None:
        messagebox.showerror('日志目录', '建不出日志目录：%s' % diagnose.log_dir(),
                             parent=app)
        return None
    try:
        if sys.platform == 'win32':
            os.startfile(path)                 # noqa: S606 - 打开目录是用户主动点的
        elif sys.platform == 'darwin':
            subprocess.Popen(['open', path])
        else:
            subprocess.Popen(['xdg-open', path])
    except Exception as exc:                    # noqa: BLE001 - 打不开就说清
        messagebox.showinfo('日志目录', '目录已就绪但没能调起文件管理器：\n%s\n%s'
                            % (path, exc), parent=app)
    return path


def refresh_current(app):
    '''F5：当前页有 refresh() 就调，没有就明确说一声。'''
    page, title = _current_page(app)
    handler = getattr(page, 'refresh', None) if page is not None else None
    if not callable(handler):
        _status(app, '当前页「%s」没有可刷新的状态。' % (title or '未知'))
        return False
    try:
        handler()
    except Exception as exc:                    # noqa: BLE001 - 刷新失败不该崩窗口
        _status(app, '刷新失败：%s: %s' % (type(exc).__name__, exc))
        return False
    _status(app, '已刷新「%s」' % (title or ''))
    return True


def _status(app, text):
    var = getattr(app, 'status', None)
    try:
        if var is not None:
            var.set(text)
    except tk.TclError:
        pass


def show_shortcuts(app):
    '''快捷键一览：把全局的和各页局部的都列出来。'''
    lines = []
    for key, action in SHORTCUTS:
        lines.append(diagnose.pad(key, 10) + action)
    messagebox.showinfo('快捷键一览', '\n'.join(lines), parent=app)


def show_about(app):
    '''关于：版本 + 定位 + 授权，并指向诊断信息。

    文案（版本日期、免责声明、主页）来自 config/app_info.py，这里只管排版。
    '''
    messagebox.showinfo(
        '关于',
        '%s\n\n'
        '9003 / 9030 / 8045 协议研究、补丁、抓包与分析工具集合。\n'
        '排障请用「帮助 → 诊断信息」，那里能一键复制环境与组件状态。\n\n'
        '%s\n%s\n\n'
        '%s' % (app_info.credit(), app_info.DISCLAIMER, app_info.PROJECT_URL,
               app_info.USAGE_NOTICE),
        parent=app)
