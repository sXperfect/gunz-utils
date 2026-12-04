"""Prototype imports work from nested notebooks without manual parent paths."""

import importlib
import subprocess
import sys

import pytest

from gunz_utils import notebook
from gunz_utils.ext import project_gitpython, project_stdlib


@pytest.fixture(params=[project_gitpython, project_stdlib])
def project(tmp_path, monkeypatch, request):
    resolver = request.param
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    (tmp_path / "src").mkdir()
    nested = tmp_path / "notebooks" / "prototypes" / "contacts"
    nested.mkdir(parents=True)
    folder = tmp_path / "prototypes" / "visualization"
    folder.mkdir(parents=True)
    (folder / "prototype_import_example.py").write_text("VALUE = 42\n")
    monkeypatch.setattr(resolver, "_PROJECT_ROOT", None)
    monkeypatch.setattr(resolver, "_PROJECT_ANCHOR", None)
    monkeypatch.setattr(notebook, "resolve_project_root", resolver.resolve_project_root)
    monkeypatch.setattr(sys, "path", list(sys.path))
    return tmp_path, nested


def test_nested_notebook_imports_prototype_and_existing_subpaths(project):
    root, nested = project
    (root / "helpers").mkdir()
    found = notebook.setup_notebook(
        anchor=str(nested),
        prototype_modules=("visualization",),
        subpaths=("helpers",),
        autoreload=False,
    )
    assert found == root
    assert str(root / "src") in sys.path
    assert str(root / "helpers") in sys.path
    assert str(root / "prototypes" / "visualization") in sys.path
    importlib.invalidate_caches()
    try:
        assert importlib.import_module("prototype_import_example").VALUE == 42
    finally:
        sys.modules.pop("prototype_import_example", None)
    notebook.setup_notebook(
        anchor=str(nested), prototype_modules=("visualization",), autoreload=False
    )
    assert sys.path.count(str(root / "prototypes" / "visualization")) == 1


def test_nested_prototype_folder(project):
    root, nested = project
    folder = root / "prototypes" / "visualization" / "contacts"
    folder.mkdir()
    notebook.setup_notebook(
        anchor=str(nested),
        prototype_modules=("visualization.contacts",),
        autoreload=False,
    )
    assert str(folder) in sys.path


@pytest.mark.parametrize(
    "names", ["visualization", ("../outside",), ("/outside",), ("",), ("a..b",), (5,)]
)
def test_invalid_names_do_not_change_import_paths(project, names):
    _, nested = project
    before = sys.path.copy()
    with pytest.raises((TypeError, ValueError)):
        notebook.setup_notebook(
            anchor=str(nested), prototype_modules=names, autoreload=False
        )
    assert sys.path == before


def test_missing_folder_does_not_change_import_paths(project):
    _, nested = project
    before = sys.path.copy()
    with pytest.raises(FileNotFoundError):
        notebook.setup_notebook(
            anchor=str(nested), prototype_modules=("missing",), autoreload=False
        )
    assert sys.path == before


def test_symlink_outside_prototypes_is_rejected(project):
    root, nested = project
    (root / "prototypes" / "linked").symlink_to(root / "src", target_is_directory=True)
    before = sys.path.copy()
    with pytest.raises(ValueError):
        notebook.setup_notebook(
            anchor=str(nested), prototype_modules=("linked",), autoreload=False
        )
    assert sys.path == before
