#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兼容壳：旧入口。请改用 python3 main.py 或 python3 main.py gui。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import main  # noqa: E402

if __name__ == "__main__":
    print("[deprecated] run_gui.py 已并入 main.py，请改用 python3 main.py", file=sys.stderr)
    sys.exit(main(["gui"]))
