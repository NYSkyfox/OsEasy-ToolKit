# -*- coding: utf-8 -*-
'''`unlock` 子命令：列出/体检/执行解锁动作。'''
from __future__ import annotations

import json

from oseasy_toolkit.domain import unlock_plan
from oseasy_toolkit.features.unlock import actions


def _print_rows(rows):
    for key, title, ok, note in rows:
        print('%-14s %-3s %-24s %s' % (key, '✓' if ok else '✗', title, note or ''))


def _group_of(key):
    try:
        return unlock_plan.get(key).group
    except KeyError:
        return None


def _expand(value):
    '''把 --run 的值展开成动作 key 列表：all / 组名 / 具体 key。'''
    raw = (value or 'all').strip()
    if not raw or raw.lower() == 'all':
        return list(unlock_plan.ACTION_KEYS)
    groups = dict((name, [a.key for a in unlock_plan.ACTIONS if a.group == name])
                  for name, _title in unlock_plan.GROUPS)
    picked = []
    for item in raw.replace(';', ',').split(','):
        item = item.strip()
        if not item:
            continue
        if item.lower() == 'all':
            picked.extend(unlock_plan.ACTION_KEYS)
        elif item in groups:
            picked.extend(groups[item])
        elif item in unlock_plan.ACTION_KEYS:
            picked.append(item)
        else:
            raise SystemExit('未知解锁动作或分组：%s（用 --list 看全部）' % item)
    chosen = set(picked)
    return [k for k in unlock_plan.ACTION_KEYS if k in chosen]


def cmd_unlock(args):
    '''unlock 子命令入口。'''
    if getattr(args, 'list', False):
        for title, items in unlock_plan.by_group():
            print('[%s]' % title)
            for action in items:
                print('  %-14s %-24s %s' % (action.key, action.title, action.hint))
        return 0

    if getattr(args, 'status', False) or not getattr(args, 'run', None):
        rows = actions.survey()
        if getattr(args, 'json', False):
            print(json.dumps([{'key': k, 'title': t, 'available': ok, 'detail': d}
                              for k, t, ok, d in rows], ensure_ascii=False, indent=2))
        else:
            _print_rows(rows)
        if not getattr(args, 'run', None):
            return 0

    keys = _expand(getattr(args, 'run', 'all'))
    if getattr(args, 'dry_run', False):
        for key in keys:
            print('would run: %s' % key)
        return 0

    def log(text, tag='info'):
        print('  %s' % text)

    results = actions.run_many(keys, log=log,
                               stop_on_error=getattr(args, 'stop_on_error', False))
    ok = sum(1 for item in results if item.ok)
    if getattr(args, 'json', False):
        print(json.dumps([{'key': r.key, 'ok': r.ok, 'detail': r.detail}
                          for r in results], ensure_ascii=False, indent=2))
    else:
        print('完成：成功 %d / %d' % (ok, len(results)))
    return 0 if ok == len(results) else 1
