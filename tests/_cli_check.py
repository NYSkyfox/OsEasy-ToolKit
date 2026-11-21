import sys
from oseasy_toolkit.app.cli import build_parser
p = build_parser()
a = p.parse_args(["agent", "--host", "1.2.3.4", "--exec", "whoami",
                  "--ls", "C:/Windows", "--yes"])
print("parsed:", a.host, a.exec_cmd, a.ls, a.yes, a.func.__name__)
