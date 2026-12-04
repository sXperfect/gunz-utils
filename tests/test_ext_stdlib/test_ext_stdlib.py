"""Tests for gunz_utils.ext.* stdlib fallback implementations.

These exercise the same public surface as the pydantic/gitpython
backends but without those runtime dependencies.
"""
# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

import os
import pathlib
import shutil
import sys
import tempfile
import unittest

# isort: split
# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================

from gunz_utils.ext.project_stdlib import (
    resolve_project_root as stdlib_resolve_project_root,
)
from gunz_utils.ext.validation_stdlib import type_checked as stdlib_type_checked


class TestStdlibTypeChecked(unittest.TestCase):
    def test_basic_validation(self):
        @stdlib_type_checked
        def f(
            x: int,
        ):
            return x * 2

        self.assertEqual(f(3), 6)
        with self.assertRaises(TypeError):
            f("not-an-int")

    def test_error_message_format(self):
        @stdlib_type_checked
        def my_func(
            a: int,
        ):
            return a

        with self.assertRaises(TypeError) as cm:
            my_func("hello")
        msg = str(cm.exception)
        self.assertIn("Validation error in 'my_func'", msg)
        self.assertIn("Argument 'a'", msg)
        self.assertIn("got type 'str'", msg)

    def test_sensitive_data_not_leaked(self):
        sensitive_password = "P@ssw0rd!12345"

        @stdlib_type_checked
        def login(
            username: str,
            age: int,
        ):
            pass

        with self.assertRaises(TypeError) as cm:
            login("user", age=sensitive_password)

        msg = str(cm.exception)
        self.assertNotIn(sensitive_password, msg)
        self.assertIn("got type 'str'", msg)

    def test_binding_error_does_not_echo_unexpected_keyword(self):
        @stdlib_type_checked
        def f(
            value: int,
        ):
            return value

        secret_name = "token_super_secret"
        with self.assertRaises(TypeError) as caught:
            f(**{secret_name: 1})
        self.assertNotIn(secret_name, str(caught.exception))
        self.assertIn("argument binding failed", str(caught.exception))

    def test_varargs(self):
        @stdlib_type_checked
        def f(
            *args: int,
        ):
            return sum(args)

        self.assertEqual(f(1, 2, 3), 6)
        with self.assertRaises(TypeError):
            f(1, "two", 3)

    def test_kwargs(self):
        @stdlib_type_checked
        def f(
            **kw: str,
        ):
            return ",".join(f"{k}={v}" for k, v in sorted(kw.items()))

        self.assertEqual(f(a="1", b="2"), "a=1,b=2")
        with self.assertRaises(TypeError):
            f(a=1)


class TestStdlibResolveProjectRoot(unittest.TestCase):
    def setUp(self):
        from gunz_utils.ext import project_stdlib
        project_stdlib._PROJECT_ROOT = None
        project_stdlib._PROJECT_ANCHOR = None
        self._tmpdir = tempfile.mkdtemp(prefix="gutils-stdlib-test-")
        self._saved_cwd = os.getcwd()

    def tearDown(self):
        os.chdir(self._saved_cwd)
        shutil.rmtree(self._tmpdir, ignore_errors=True)
        from gunz_utils.ext import project_stdlib
        project_stdlib._PROJECT_ROOT = None
        project_stdlib._PROJECT_ANCHOR = None

    def _make_repo(self,
        with_pyproject: bool = False,
    ) -> pathlib.Path:
        repo = pathlib.Path(self._tmpdir) / "myproj"
        repo.mkdir()
        (repo / ".git").mkdir()
        if with_pyproject:
            (repo / "pyproject.toml").write_text("[project]\nname='x'\n")
        return repo.resolve()

    def test_finds_via_walk_up(self):
        repo = self._make_repo()
        os.chdir(str(repo))
        result = stdlib_resolve_project_root(inject_to_sys_path=False)
        self.assertEqual(result, repo)

    def test_finds_from_subdir(self):
        repo = self._make_repo()
        sub = repo / "src" / "pkg"
        sub.mkdir(parents=True)
        os.chdir(str(sub))
        result = stdlib_resolve_project_root(inject_to_sys_path=False)
        self.assertEqual(result, repo)

    def test_injects_into_sys_path(self):
        repo = self._make_repo()
        os.chdir(str(repo))
        original_path = list(sys.path)
        try:
            stdlib_resolve_project_root(inject_to_sys_path=True)
            self.assertEqual(sys.path[0], str(repo))
        finally:
            sys.path[:] = original_path

    def test_injects_src_into_sys_path(self):
        repo = self._make_repo()
        os.chdir(str(repo))
        original_path = list(sys.path)
        try:
            stdlib_resolve_project_root(inject_to_sys_path=True, src=True)
            self.assertEqual(sys.path[0], str(repo / "src"))
            self.assertIn(str(repo), sys.path)
            self.assertIn(str(repo / "src"), sys.path)
        finally:
            sys.path[:] = original_path

    def test_injects_subpaths_into_sys_path(self):
        repo = self._make_repo()
        os.chdir(str(repo))
        original_path = list(sys.path)
        try:
            stdlib_resolve_project_root(
                inject_to_sys_path=True,
                subpaths=("scripts", "notebooks"),
            )
            self.assertEqual(sys.path[0], str(repo / "notebooks"))
            self.assertIn(str(repo / "scripts"), sys.path)
            self.assertIn(str(repo / "notebooks"), sys.path)
        finally:
            sys.path[:] = original_path

    def test_cache_does_not_cross_project_anchors(self):
        first = pathlib.Path(self._tmpdir) / "first"
        second = pathlib.Path(self._tmpdir) / "second"
        first.mkdir()
        second.mkdir()
        (first / "pyproject.toml").write_text("[project]\nname='first'\n")
        (second / "pyproject.toml").write_text("[project]\nname='second'\n")

        self.assertEqual(
            stdlib_resolve_project_root(
                str(first),
                inject_to_sys_path=False,
            ),
            first.resolve(),
        )
        self.assertEqual(
            stdlib_resolve_project_root(
                str(second),
                inject_to_sys_path=False,
            ),
            second.resolve(),
        )

    def test_raises_outside_repo(self):
        os.chdir(self._tmpdir)
        # Model a marker-free filesystem even when TMPDIR is inside a checkout.
        from unittest.mock import patch

        with (
            patch(
                "gunz_utils.ext.project_stdlib._walk_up_for_marker", return_value=None,
            ),
            patch(
                "gunz_utils.ext.project_stdlib._git_rev_parse_toplevel",
                return_value=None,
            ),
            self.assertRaises(RuntimeError),
        ):
            stdlib_resolve_project_root(inject_to_sys_path=False)


if __name__ == "__main__":
    unittest.main()
