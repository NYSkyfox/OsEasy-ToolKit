# -*- coding: utf-8 -*-
"""smoke 用例集：按主题分模块，smoke.py 只做调度与报告。

用例里既 import oseasy_toolkit（仓库根）、又 import mount_cases（tests/ 目录），
两种调用方式（python3 tests/smoke.py / python3 -c "import tests.smoke"）下
sys.path 都不一样，所以在这里统一铺一次，子模块导入前就已生效。
"""
from __future__ import annotations

import os as _os
import sys as _sys

_ROOT = _os.path.dirname(_os.path.dirname(_os.path.dirname(
    _os.path.abspath(__file__))))
for _path in (_os.path.join(_ROOT, "tests"), _ROOT):
    if _path not in _sys.path:
        _sys.path.insert(0, _path)

from cases._shared import *  # noqa: F401,F403
from cases.protocol import *  # noqa: F401,F403
from cases.student9003 import *  # noqa: F401,F403
from cases.channels import *  # noqa: F401,F403
from cases.teacher_channel import *  # noqa: F401,F403
from cases.classroom import *  # noqa: F401,F403
from cases.filetransfer import *  # noqa: F401,F403
from cases.bcast_watchdog import *  # noqa: F401,F403
from cases.crash import *  # noqa: F401,F403
from cases.catalog import *  # noqa: F401,F403
from cases.patch import *  # noqa: F401,F403
from cases.osconfig import *  # noqa: F401,F403
from cases.arp import *  # noqa: F401,F403
from cases.unlock import *
from cases.win_build import *  # noqa: F401,F403
from cases.logbundle import *  # noqa: F401,F403
from cases.shots import *  # noqa: F401,F403
from cases.agent import *  # noqa: F401,F403
from cases.agent_watch import *  # noqa: F401,F403
from cases.agent_files import *  # noqa: F401,F403
from cases.agent_deploy import *  # noqa: F401,F403
from cases.agent_contract import *  # noqa: F401,F403
from cases.agent_lifecycle import *  # noqa: F401,F403
from cases.agent_resilience import *  # noqa: F401,F403
from cases.remote_exec import *  # noqa: F401,F403
from cases.scanning import *  # noqa: F401,F403
from cases.gui import *  # noqa: F401,F403
from cases.home import *  # noqa: F401,F403
from cases.voi import *  # noqa: F401,F403
from cases.meta import *  # noqa: F401,F403
