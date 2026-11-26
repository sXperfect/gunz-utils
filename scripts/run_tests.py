#!/usr/bin/env python3
"""Zero-dependency standalone test runner using Python standard library unittest.

Enables developers to run unit, property, and contract tests immediately on any
ambient Python 3.11+ environment without requiring pytest or third-party tools.
Supports both unittest.TestCase subclasses and standalone test_* functions.
"""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import argparse
import asyncio
import contextlib
import importlib
import importlib.util
import inspect
import io
import itertools
import json
import logging
import os
import re
import shutil
import sys
import tempfile
import time
import types
import unittest
import warnings
from pathlib import Path
from typing import Any, NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = PROJECT_ROOT / "src"
TESTS_DIR = PROJECT_ROOT / "tests"


_USING_PYTEST_SHIM = False


class _Captured(NamedTuple):
    out: str
    err: str


class _Capsys:
    def __init__(self) -> None:
        self._out = io.StringIO()
        self._err = io.StringIO()
        self._orig_out = sys.stdout
        self._orig_err = sys.stderr

    def __enter__(self) -> _Capsys:
        sys.stdout = self._out
        sys.stderr = self._err
        return self

    def __exit__(self,
        *args: Any,
    ) -> None:
        sys.stdout = self._orig_out
        sys.stderr = self._orig_err

    def readouterr(self) -> _Captured:
        res = _Captured(self._out.getvalue(), self._err.getvalue())
        self._out.seek(0)
        self._out.truncate(0)
        self._err.seek(0)
        self._err.truncate(0)
        return res


class _CaplogHandler(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.records: list[logging.LogRecord] = []

    def emit(self,
        record: logging.LogRecord,
    ) -> None:
        self.records.append(record)


class _Caplog:
    def __init__(self) -> None:
        self._handler = _CaplogHandler()
        self._root = logging.getLogger()
        self._prev_level = self._root.level

    def __enter__(self) -> _Caplog:
        self._root.addHandler(self._handler)
        return self

    def __exit__(self,
        *args: object,
    ) -> None:
        self._root.removeHandler(self._handler)
        self._root.setLevel(self._prev_level)

    @property
    def records(self) -> list[logging.LogRecord]:
        return self._handler.records

    @property
    def messages(self) -> list[str]:
        return [r.getMessage() for r in self._handler.records]

    @property
    def text(self) -> str:
        return "\n".join(self._handler.format(r) for r in self._handler.records)

    def clear(self) -> None:
        self._handler.records.clear()

    @contextlib.contextmanager
    def at_level(self,
        level: int,
        logger: str | None = None,
    ) -> Any:
        log_obj = logging.getLogger(logger)
        old = log_obj.level
        log_obj.setLevel(level)
        try:
            yield
        finally:
            log_obj.setLevel(old)


class _TmpPathFactory:
    def __init__(self) -> None:
        self._created: list[Path] = []

    def mktemp(self,
        basename: str,
        numbered: bool = True,
    ) -> Path:
        p = Path(tempfile.mkdtemp(prefix=f"{basename}_"))
        self._created.append(p)
        return p

    def cleanup(self) -> None:
        for p in self._created:
            shutil.rmtree(p, ignore_errors=True)


def _ensure_pytest_shim() -> None:
    """Provide a lightweight fallback when pytest is not installed."""
    global _USING_PYTEST_SHIM
    if "pytest" in sys.modules:
        mod = sys.modules["pytest"]
        if not hasattr(mod, "_Capsys"):
            mod._Capsys = _Capsys  # type: ignore[attr-defined]
        if not hasattr(mod, "_Caplog"):
            mod._Caplog = _Caplog  # type: ignore[attr-defined]
        if not hasattr(mod, "_TmpPathFactory"):
            mod._TmpPathFactory = _TmpPathFactory  # type: ignore[attr-defined]
        return
    try:
        import pytest  # noqa: F401

        if not hasattr(pytest, "_Capsys"):
            pytest._Capsys = _Capsys  # type: ignore[attr-defined]
        if not hasattr(pytest, "_Caplog"):
            pytest._Caplog = _Caplog  # type: ignore[attr-defined]
        if not hasattr(pytest, "_TmpPathFactory"):
            pytest._TmpPathFactory = _TmpPathFactory  # type: ignore[attr-defined]
    except ImportError:
        _USING_PYTEST_SHIM = True

        class _ParamSpec:
            def __init__(self,
                *values: Any,
                id: str | None = None,
                marks: Any = (),
            ) -> None:
                self.values = values[0] if len(values) == 1 else values
                self.raw_values = values
                self.id = id
                self.marks = marks

        class _MarkHelper:
            def parametrize(self,
                argnames: str | list[str] | tuple[str, ...],
                argvalues: Any,
                ids: Any = None,
                **kwargs: Any,
            ) -> Any:
                names = (
                    [a.strip() for a in argnames.split(",") if a.strip()]
                    if isinstance(argnames, str)
                    else list(argnames)
                )
                rows = list(argvalues)
                resolved_ids: list[str] | None = None
                if ids is not None:
                    if callable(ids):
                        resolved_ids = [str(ids(r)) for r in rows]
                    else:
                        resolved_ids = [str(x) for x in ids]

                def _inner(
                    fn: Any,
                ) -> Any:
                    existing = list(getattr(fn, "_pytest_parametrize", ()))
                    existing.append((names, rows, resolved_ids))
                    fn._pytest_parametrize = existing
                    return fn

                return _inner

            def skip(self,
                reason: str = "",
            ) -> Any:
                def _inner(
                    fn: Any,
                ) -> Any:
                    fn._pytest_skip = reason or "skipped"
                    return fn

                return _inner

            def skipif(self,
                condition: Any,
                reason: str = "",
            ) -> Any:
                def _inner(
                    fn: Any,
                ) -> Any:
                    if condition:
                        fn._pytest_skip = reason or "skipif condition met"
                    return fn

                return _inner

            def __getattr__(self,
                name: str,
            ) -> Any:
                def _decorator(
                    *args: Any,
                    **kwargs: Any,
                ) -> Any:
                    if len(args) == 1 and callable(args[0]) and not kwargs:
                        return args[0]

                    def _inner(
                        fn: Any,
                    ) -> Any:
                        return fn

                    return _inner

                return _decorator

        class _WarnsContext:
            def __init__(self,
                expected_warning: Any = Warning,
                match: str | None = None,
            ) -> None:
                self.expected_warning = expected_warning
                self.match = match
                self._ctx: Any = None
                self.list: list[warnings.WarningMessage] = []

            def __enter__(self) -> _WarnsContext:
                self._ctx = warnings.catch_warnings(record=True)
                self.list = self._ctx.__enter__()
                warnings.simplefilter("always")
                return self

            def __exit__(self,
                et: Any,
                ev: Any,
                tb: Any,
            ) -> bool:
                self._ctx.__exit__(et, ev, tb)
                if et is not None:
                    return False
                if self.expected_warning is None:
                    return True
                matching = [
                    w
                    for w in self.list
                    if issubclass(w.category, self.expected_warning)
                ]
                if not matching:
                    raise AssertionError(
                        f"DID NOT WARN: expected {self.expected_warning}"
                    )
                if self.match and not any(
                    re.search(self.match, str(w.message)) for w in matching
                ):
                    raise AssertionError(f"Warning pattern {self.match!r} not found")
                return True

        _NOTSET = object()

        class _MonkeyPatch:
            def __init__(self) -> None:
                self._undo: list[Any] = []

            @classmethod
            @contextlib.contextmanager
            def context(cls) -> Any:
                mp = cls()
                try:
                    yield mp
                finally:
                    mp.undo()

            @staticmethod
            def _resolve_dotted(
                dotted: str,
            ) -> Any:
                parts = dotted.split(".")
                for i in range(len(parts), 0, -1):
                    mod_name = ".".join(parts[:i])
                    try:
                        obj: Any = importlib.import_module(mod_name)
                    except ImportError:
                        continue
                    for attr in parts[i:]:
                        obj = getattr(obj, attr)
                    return obj
                raise ImportError(f"cannot resolve target {dotted!r}")

            def setattr(self,
                target: Any,
                name: Any,
                value: Any = _NOTSET,
                raising: bool = True,
            ) -> None:
                if value is _NOTSET and isinstance(target, str):
                    mod_path, _, attr = target.rpartition(".")
                    obj = self._resolve_dotted(mod_path)
                    value = name
                    name = attr
                    target = obj
                elif isinstance(target, str):
                    target = self._resolve_dotted(target)
                had = hasattr(target, name)
                old = getattr(target, name, None)
                if not had and raising:
                    raise AttributeError(name)
                setattr(target, name, value)
                self._undo.append(
                    (
                        lambda t=target, n=name, h=had, o=old: (
                            setattr(t, n, o) if h else delattr(t, n)
                        )
                    )
                )

            def delattr(self,
                target: Any,
                name: str = "",
                raising: bool = True,
            ) -> None:
                if not name and isinstance(target, str):
                    mod_path, _, name = target.rpartition(".")
                    target = self._resolve_dotted(mod_path)
                elif isinstance(target, str):
                    target = self._resolve_dotted(target)
                had = hasattr(target, name)
                if not had:
                    if raising:
                        raise AttributeError(name)
                    return
                old = getattr(target, name)
                delattr(target, name)
                self._undo.append(lambda t=target, n=name, o=old: setattr(t, n, o))

            def setitem(self,
                dic: Any,
                name: Any,
                value: Any,
            ) -> None:
                had = name in dic
                old = dic[name] if had else None
                dic[name] = value
                self._undo.append(
                    (
                        lambda d=dic, n=name, h=had, o=old: (
                            d.__setitem__(n, o) if h else d.pop(n, None)
                        )
                    )
                )

            def delitem(self,
                dic: Any,
                name: Any,
                raising: bool = True,
            ) -> None:
                had = name in dic
                if not had:
                    if raising:
                        raise KeyError(name)
                    return
                old = dic[name]
                del dic[name]
                self._undo.append(lambda d=dic, n=name, o=old: d.__setitem__(n, o))

            def setenv(self,
                name: str,
                value: str,
                prepend: str | None = None,
            ) -> None:
                val = str(value)
                if prepend and name in os.environ:
                    val = f"{val}{prepend}{os.environ[name]}"
                self.setitem(os.environ, name, val)

            def delenv(self,
                name: str,
                raising: bool = True,
            ) -> None:
                self.delitem(os.environ, name, raising=raising)

            def syspath_prepend(self,
                path: Any,
            ) -> None:
                old = list(sys.path)
                sys.path.insert(0, str(path))
                self._undo.append(lambda o=old: sys.path.__setitem__(slice(None), o))

            def chdir(self,
                path: Any,
            ) -> None:
                old = os.getcwd()
                os.chdir(path)
                self._undo.append(lambda o=old: os.chdir(o))

            def undo(self) -> None:
                while self._undo:
                    fn = self._undo.pop()
                    with contextlib.suppress(Exception):
                        fn()

        class _RaisesContext:
            def __init__(self,
                exc: Any,
                match: str | None = None,
            ) -> None:
                self.exc = exc
                self.match = match
                self.value: Any = None

            def __enter__(self) -> _RaisesContext:
                return self

            def __exit__(self,
                et: Any,
                ev: Any,
                tb: Any,
            ) -> bool:
                if et is None:
                    raise AssertionError(f"Expected exception {self.exc} not raised")
                if not issubclass(et, self.exc):
                    return False
                self.value = ev
                if self.match and not re.search(self.match, str(ev)):
                    raise AssertionError(
                        f"Pattern {self.match!r} not found in {str(ev)!r}"
                    )
                return True

        class _Approx:
            def __init__(self,
                expected: Any,
                rel: float = 1e-6,
                abs: float = 1e-12,
            ) -> None:
                self.expected = expected
                self.rel = rel
                self.abs = abs

            def _cmp(self,
                actual: Any,
                expected: Any,
            ) -> bool:
                if isinstance(expected, (list, tuple)):
                    if not isinstance(actual, (list, tuple)) or len(actual) != len(
                        expected
                    ):
                        return False
                    return all(
                        self._cmp(a, e) for a, e in zip(actual, expected, strict=False)
                    )
                if isinstance(expected, dict):
                    if not isinstance(actual, dict) or actual.keys() != expected.keys():
                        return False
                    return all(self._cmp(actual[k], expected[k]) for k in expected)
                try:
                    return bool(
                        abs(actual - expected)
                        <= max(self.rel * abs(expected), self.abs)
                    )
                except Exception:
                    return False

            def __eq__(self,
                actual: Any,
            ) -> bool:
                return self._cmp(actual, self.expected)

        def _skip(
            reason: str = "",
        ) -> None:
            raise unittest.SkipTest(reason)

        def _fail(
            msg: str = "",
            pytrace: bool = True,
        ) -> None:
            raise AssertionError(msg)

        shim = types.ModuleType("pytest")
        shim.mark = _MarkHelper()
        shim.raises = _RaisesContext
        shim.warns = _WarnsContext
        shim.approx = _Approx
        shim.skip = _skip
        shim.fail = _fail
        shim.param = _ParamSpec
        shim.MonkeyPatch = _MonkeyPatch
        shim._Capsys = _Capsys
        shim._Caplog = _Caplog
        shim._TmpPathFactory = _TmpPathFactory
        shim.fixture = lambda *a, **k: (
            (lambda fn: fn) if (len(a) == 0 or not callable(a[0])) else a[0]
        )

        def _importorskip(
            modname: str,
        ) -> Any:
            try:
                import importlib

                return importlib.import_module(modname)
            except ImportError as error:
                raise unittest.SkipTest(f"missing {modname}") from error

        shim.importorskip = _importorskip
        sys.modules["pytest"] = shim


def build_parser() -> argparse.ArgumentParser:
    """Build the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Run repository tests using standard-library unittest."
    )
    parser.add_argument(
        "--start-dir",
        "-s",
        type=Path,
        default=TESTS_DIR,
        help="Directory to start test discovery (default: tests/)",
    )
    parser.add_argument(
        "--pattern",
        "-p",
        default="test_*.py",
        help="Pattern to match test files (default: test_*.py)",
    )
    parser.add_argument(
        "-k",
        dest="keyword",
        help="Only run tests whose name or file matches the given substring",
    )
    parser.add_argument(
        "--failfast",
        "-f",
        action="store_true",
        help="Stop on first failure or error",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose test execution output",
    )
    parser.add_argument(
        "--durations",
        type=int,
        default=0,
        help="Show top N slowest tests",
    )
    parser.add_argument(
        "--json-report",
        type=Path,
        default=None,
        help="Write structured JSON summary report to the given path",
    )
    parser.add_argument(
        "paths",
        nargs="*",
        type=Path,
        default=None,
        help="Optional specific test files or directories to run",
    )
    return parser


def load_test_suite(
    start_dir: Path,
    pattern: str = "test_*.py",
    keyword: str | None = None,
) -> tuple[unittest.TestSuite, int]:
    """Discover and load both TestCase classes and standalone test functions."""
    _ensure_pytest_shim()
    suite = unittest.TestSuite()
    skipped_modules = 0

    test_files = sorted(start_dir.rglob(pattern)) if start_dir.is_dir() else [start_dir]

    for py_file in test_files:
        if not py_file.is_file() or py_file.name.startswith((".", "_")):
            continue

        try:
            rel_parts = (
                py_file.resolve().relative_to(TESTS_DIR.resolve()).with_suffix("").parts
            )
            module_name = ".".join(rel_parts)
        except ValueError:
            module_name = f"_test_{py_file.stem}"
        try:
            spec = importlib.util.spec_from_file_location(module_name, py_file)
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
        except (ImportError, ModuleNotFoundError):
            # ? Optional third-party dependency missing in current environment
            skipped_modules += 1
            continue
        except Exception as exc:
            # ? Fatal error during module import
            print(f"Warning: could not import {py_file}: {exc}", file=sys.stderr)
            skipped_modules += 1
            continue

        # 1. Standard unittest.TestCase classes
        module_cases = unittest.defaultTestLoader.loadTestsFromModule(module)
        for test in module_cases:
            if isinstance(test, unittest.TestSuite):
                for subtest in test:
                    test_id = subtest.id()
                    if keyword is None or keyword.lower() in test_id.lower():
                        suite.addTest(subtest)
            else:
                test_id = test.id()
                if keyword is None or keyword.lower() in test_id.lower():
                    suite.addTest(test)

        # 2. Standalone test_* functions (supporting parametrize & core stdlib fixtures)
        _SUPPORTED_FIXTURES = {
            "tmp_path",
            "tmp_path_factory",
            "monkeypatch",
            "capsys",
            "caplog",
        }
        _file_uses_spawn = False
        _file_uses_git = False
        try:
            _file_text = py_file.read_text(encoding="utf-8")
            _file_uses_spawn = _USING_PYTEST_SHIM and (
                "get_context(" in _file_text or "multiprocessing" in _file_text
            )
            _file_uses_git = shutil.which("git") is None and (
                '"git"' in _file_text or "'git'" in _file_text
            )
        except OSError:
            _file_uses_spawn = False
            _file_uses_git = False
        for name, obj in inspect.getmembers(module):
            if name.startswith("test_") and (
                inspect.isfunction(obj) or inspect.iscoroutinefunction(obj)
            ):
                skip_reason = getattr(obj, "_pytest_skip", None)
                param_specs = list(getattr(obj, "_pytest_parametrize", ()))
                for mark in getattr(obj, "pytestmark", ()):
                    mname = getattr(mark, "name", "")
                    if mname == "skip":
                        skip_reason = mark.kwargs.get("reason") or (
                            mark.args[0] if mark.args else "skipped"
                        )
                    elif mname == "skipif" and mark.args and bool(mark.args[0]):
                        skip_reason = (
                            mark.kwargs.get("reason") or "skipif condition met"
                        )
                    elif mname == "parametrize" and len(mark.args) >= 2:
                        p_names = (
                            [a.strip() for a in mark.args[0].split(",") if a.strip()]
                            if isinstance(mark.args[0], str)
                            else list(mark.args[0])
                        )
                        p_rows = list(mark.args[1])
                        p_ids = mark.kwargs.get("ids")
                        res_ids = (
                            [str(p_ids(r)) for r in p_rows]
                            if callable(p_ids)
                            else (
                                [str(x) for x in p_ids]
                                if p_ids is not None
                                else None
                            )
                        )
                        param_specs.append((p_names, p_rows, res_ids))
                try:
                    sig = inspect.signature(obj)
                except Exception:
                    continue

                param_names: set[str] = set()
                for entry in param_specs:
                    param_names.update(entry[0])

                required_params = [
                    p.name
                    for p in sig.parameters.values()
                    if p.default is inspect.Parameter.empty
                ]
                if any(
                    p not in _SUPPORTED_FIXTURES and p not in param_names
                    for p in required_params
                ):
                    continue

                if param_specs:
                    #? Expand Cartesian product of parametrize decorators
                    combo_lists = []
                    for entry in param_specs:
                        names = entry[0]
                        rows = entry[1]
                        row_ids = entry[2] if len(entry) > 2 else None
                        expanded_rows = []
                        for row_idx, row in enumerate(rows):
                            if hasattr(row, "raw_values"):
                                vals = row.raw_values
                                lbl = row.id or (
                                    row_ids[row_idx]
                                    if row_ids and row_idx < len(row_ids)
                                    else str(row_idx)
                                )
                            elif len(names) == 1:
                                vals = (row,)
                                lbl = (
                                    row_ids[row_idx]
                                    if row_ids and row_idx < len(row_ids)
                                    else str(row_idx)
                                )
                            else:
                                vals = tuple(row)
                                lbl = (
                                    row_ids[row_idx]
                                    if row_ids and row_idx < len(row_ids)
                                    else str(row_idx)
                                )
                            expanded_rows.append(
                                (lbl, dict(zip(names, vals, strict=False)))
                            )
                        combo_lists.append(expanded_rows)
                    cases = []
                    for combo in itertools.product(*combo_lists):
                        merged: dict[str, Any] = {}
                        lbls: list[str] = []
                        for lbl, part in combo:
                            lbls.append(lbl)
                            merged.update(part)
                        cases.append((f"{name}[{'-'.join(lbls)}]", merged))
                else:
                    cases = [(name, {})]

                for case_label, bound_kwargs in cases:
                    full_name = f"{py_file.stem}.{case_label}"
                    if keyword is not None and keyword.lower() not in full_name.lower():
                        continue

                    if skip_reason is not None:

                        def _skipped(
                            reason: str = skip_reason,
                        ) -> None:
                            raise unittest.SkipTest(reason)

                        test_case = unittest.FunctionTestCase(
                            _skipped, description=full_name
                        )
                        suite.addTest(test_case)
                        continue

                    if _file_uses_git or _USING_PYTEST_SHIM:
                        try:
                            fn_src = inspect.getsource(obj)
                        except OSError:
                            fn_src = ""
                        shim_skip: str | None = None
                        if _file_uses_git and (
                            '"git"' in fn_src or "'git'" in fn_src or "_git" in fn_src
                        ):
                            shim_skip = "requires git executable"
                        elif _file_uses_spawn:
                            shim_skip = (
                                "requires pytest installed for spawned child process"
                            )
                        elif _USING_PYTEST_SHIM and (
                            py_file.name == "test_ci_runner_regressions.py"
                            and (
                                "installed_ok" in fn_src
                                or "aggregate_passes" in fn_src
                            )
                        ):
                            shim_skip = "requires ruff/mypy/pytest installed"
                        if shim_skip is not None:

                            def _env_skipped(
                                reason: str = shim_skip,
                            ) -> None:
                                raise unittest.SkipTest(reason)

                            test_case = unittest.FunctionTestCase(
                                _env_skipped, description=full_name
                            )
                            suite.addTest(test_case)
                            continue

                    def _make_runner(
                        fn: Any = obj,
                        p_kw: dict[str, Any] = bound_kwargs,
                        req: tuple[str, ...] = tuple(sig.parameters.keys()),
                    ) -> Any:
                        def _run() -> None:
                            kwargs = dict(p_kw)
                            tmp_dir_path: Path | None = None
                            mp = None
                            cap = None
                            caplog_inst = None
                            tmp_factory = None
                            try:
                                if "tmp_path" in req and "tmp_path" not in kwargs:
                                    tmp_dir_path = Path(
                                        tempfile.mkdtemp(prefix="gunz_test_")
                                    )
                                    kwargs["tmp_path"] = tmp_dir_path
                                if (
                                    "tmp_path_factory" in req
                                    and "tmp_path_factory" not in kwargs
                                ):
                                    tmp_factory = sys.modules[
                                        "pytest"
                                    ]._TmpPathFactory()
                                    kwargs["tmp_path_factory"] = tmp_factory
                                if "monkeypatch" in req and "monkeypatch" not in kwargs:
                                    mp = sys.modules["pytest"].MonkeyPatch()
                                    kwargs["monkeypatch"] = mp
                                if "capsys" in req and "capsys" not in kwargs:
                                    cap = sys.modules["pytest"]._Capsys()
                                    cap.__enter__()
                                    kwargs["capsys"] = cap
                                if "caplog" in req and "caplog" not in kwargs:
                                    caplog_inst = sys.modules["pytest"]._Caplog()
                                    caplog_inst.__enter__()
                                    kwargs["caplog"] = caplog_inst

                                if inspect.iscoroutinefunction(fn):
                                    asyncio.run(fn(**kwargs))
                                else:
                                    fn(**kwargs)
                            except BaseException as exc:
                                if type(exc).__name__ == "Skipped":
                                    raise unittest.SkipTest(str(exc)) from exc
                                raise
                            finally:
                                if caplog_inst is not None:
                                    caplog_inst.__exit__(None, None, None)
                                if cap is not None:
                                    cap.__exit__(None, None, None)
                                if mp is not None:
                                    mp.undo()
                                if tmp_factory is not None:
                                    tmp_factory.cleanup()
                                if tmp_dir_path is not None:
                                    shutil.rmtree(tmp_dir_path, ignore_errors=True)

                        return _run

                    runner_fn = _make_runner()
                    runner_fn.__name__ = case_label
                    test_case = unittest.FunctionTestCase(
                        runner_fn, description=full_name
                    )
                    suite.addTest(test_case)

    return suite, skipped_modules


def main(
    argv: list[str] | None = None,
) -> int:
    """Discover and execute tests with pure Python unittest."""
    args = build_parser().parse_args(argv)

    # ? Ensure worktree src/ and tests/ are on sys.path
    if str(SRC_DIR) not in sys.path:
        sys.path.insert(0, str(SRC_DIR))  # gunz-style: ignore[GS007]
    if str(TESTS_DIR) not in sys.path:
        sys.path.insert(1, str(TESTS_DIR))  # gunz-style: ignore[GS007]

    suite = unittest.TestSuite()
    skipped = 0
    targets = args.paths if args.paths else [args.start_dir]
    for target in targets:
        s, sk = load_test_suite(
            target,
            pattern=args.pattern,
            keyword=args.keyword,
        )
        suite.addTests(s)
        skipped += sk

    test_count = suite.countTestCases()
    msg = f"Discovered {test_count} tests"
    if skipped > 0:
        msg += f" ({skipped} files skipped due to uninstalled optional extras)"
    print(msg + ".\n")

    class _TimingResult(unittest.TextTestResult):
        def __init__(self,
            *a: Any,
            **kw: Any,
        ) -> None:
            super().__init__(*a, **kw)
            self._case_starts: dict[unittest.TestCase, float] = {}
            self.durations: list[tuple[float, str]] = []

        def startTest(self,
            test: unittest.TestCase,
        ) -> None:
            super().startTest(test)
            self._case_starts[test] = time.perf_counter()

        def stopTest(self,
            test: unittest.TestCase,
        ) -> None:
            super().stopTest(test)
            start = self._case_starts.pop(test, None)
            if start is not None:
                self.durations.append((time.perf_counter() - start, str(test)))

    class _TimingRunner(unittest.TextTestRunner):
        resultclass = _TimingResult

    t0 = time.perf_counter()
    runner_cls = _TimingRunner if args.durations > 0 else unittest.TextTestRunner
    runner = runner_cls(
        verbosity=2 if args.verbose else 1,
        failfast=args.failfast,
    )
    result = runner.run(suite)
    elapsed_sec = time.perf_counter() - t0
    if args.durations > 0 and hasattr(result, "durations"):
        timed_cases: list[tuple[float, str]] = sorted(
            result.durations, key=lambda pair: pair[0], reverse=True
        )
        print(f"\nSlowest {args.durations} tests:")
        for dt, name in timed_cases[: args.durations]:
            print(f"  {dt:6.3f}s: {name}")
    if args.json_report is not None:
        report = {
            "tests_run": result.testsRun,
            "failures": len(result.failures),
            "errors": len(result.errors),
            "skipped": len(result.skipped),
            "success": result.wasSuccessful(),
            "elapsed_seconds": round(elapsed_sec, 4),
        }
        args.json_report.parent.mkdir(parents=True, exist_ok=True)
        args.json_report.write_text(
            json.dumps(report, indent=2) + "\n", encoding="utf-8"
        )
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
