# -*- coding: utf-8 -*-
"""python3 -m oseasy_toolkit <子命令>：与 main.py 共用同一套 argparse。"""
import sys

from .app.cli import main

if __name__ == "__main__":
    sys.exit(main())
