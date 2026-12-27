"""独立质量检查：python -m unittest discover -s tests -p test_quality_gates.py"""
import ast
import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from oseasy_toolkit.app import selftest
from scripts import shots
from tools import arch_check as arch


class QualityGates(unittest.TestCase):
    def test_relative_import(self):
        pkg = "oseasy_toolkit.core"
        node = ast.parse("from . import child, PUBLIC").body[0]
        targets = [pkg + ".child", pkg]
        for mod, is_pkg in ((pkg, True), (pkg + ".other", False)):
            self.assertEqual(arch.project_targets(node, mod, is_pkg, set(targets)), targets)

    def test_cycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "core"
            base.mkdir()
            a, b = base / "a.py", base / "b.py"
            a.write_text("from . import b", encoding="utf8")
            b.write_text("from . import a", encoding="utf8")
            with patch.object(arch, "PKG", tmp), patch.object(arch, "py_files", return_value=[str(a), str(b)]), contextlib.redirect_stdout(io.StringIO()) as log:
                self.assertEqual(arch.main(["--strict"]), 1)
                self.assertIn("cycle", log.getvalue())

    def test_tk_missing(self):
        for name in ("tkinter", "_tkinter"):
            with patch.object(selftest.importlib, "import_module", side_effect=ModuleNotFoundError(name, name=name)):
                self.assertFalse(selftest._check_tabs())

    def test_import_failure(self):
        with patch.object(selftest.importlib, "import_module", side_effect=ImportError("internal")):
            with self.assertRaisesRegex(ImportError, "internal"):
                selftest._check_tabs()

    def test_page_failure(self):
        try:
            from oseasy_toolkit.app.gui.shell import notebook
        except ModuleNotFoundError as exc:
            if exc.name in ("tkinter", "_tkinter"):
                self.skipTest("Tk missing")
            raise
        with patch.object(notebook, "tab_class", side_effect=ImportError("page")):
            with self.assertRaisesRegex(ImportError, "page"):
                selftest._check_tabs()
        with patch.object(notebook, "tab_class", return_value=object):
            with self.assertRaisesRegex(RuntimeError, "shutdown"):
                selftest._check_tabs()

    def test_partial_manifest(self):
        with tempfile.TemporaryDirectory() as tmp, contextlib.ExitStack() as stack:
            path = Path(tmp) / "manifest.json"
            entries = [(i, i, i + ".png") for i in ("a", "b")]
            stack.enter_context(patch.multiple(shots, SHOTS=entries, IMAGES=tmp, MANIFEST=str(path)))
            stack.enter_context(patch.object(shots, "group_fingerprint", return_value="test"))
            stack.enter_context(patch.object(shots, "fingerprint", return_value="test"))
            for _, _, image in entries:
                (Path(tmp) / image).write_bytes(b"original")
            shots.save_manifest()
            self.assertEqual(shots.check(False), [])
            (Path(tmp) / "a.png").write_bytes(b"changed")
            shots.save_manifest(["b"])
            self.assertEqual(shots.stale_groups(), ["a"])
            before = path.read_bytes()
            with patch.object(shots.os, "replace", side_effect=OSError("mock")):
                with self.assertRaises(OSError):
                    shots.save_manifest()
            self.assertEqual(path.read_bytes(), before)
            self.assertEqual(len(list(Path(tmp).iterdir())), 3)
            (Path(tmp) / "b.png").unlink()
            self.assertEqual(shots.stale_groups(), ["a", "b"])
