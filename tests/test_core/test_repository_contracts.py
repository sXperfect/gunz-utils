"""Repository-level package, typing, and documentation contract tests."""

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================

from __future__ import annotations

import ast
import functools
import re
import tomllib
from pathlib import Path

try:
    import pytest

    pytestmark = pytest.mark.policy
except ImportError:
    pytest = None  # type: ignore[assignment]


PROJECT_ROOT = Path(__file__).resolve().parents[2]
PACKAGE_DIR = PROJECT_ROOT / "src" / "gunz_utils"
API_REFERENCE = PROJECT_ROOT / "docs" / "source" / "api.rst"
CI_WORKFLOW = PROJECT_ROOT / ".github" / "workflows" / "ci.yml"
CI_SCRIPT = PROJECT_ROOT / "scripts" / "ci.py"
CONTRIBUTING = PROJECT_ROOT / "CONTRIBUTING.md"
README = PROJECT_ROOT / "README.md"
INSTALLATION = PROJECT_ROOT / "docs" / "source" / "installation.md"


@functools.cache
def _declares_public_all(
    path: Path,
) -> bool:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            declares_all = any(
                isinstance(target, ast.Name) and target.id == "__all__"
                for target in node.targets
            )
            if declares_all:
                return True
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == "__all__":
                return True
    return False


def _documented_modules() -> set[str]:
    text = API_REFERENCE.read_text(encoding="utf-8")
    pattern = r"^\.\. automodule:: (gunz_utils(?:\.[A-Za-z0-9_]+)+)$"
    return set(re.findall(pattern, text, re.MULTILINE))


def test_package_metadata_declares_supported_contracts() -> None:
    with (PROJECT_ROOT / "pyproject.toml").open("rb") as handle:
        metadata = tomllib.load(handle)
    project = metadata["project"]

    assert project["dependencies"] == []
    assert project["requires-python"] == ">=3.11"
    assert project["license"] == "BSD-3-Clause-Clear"
    assert project["license-files"] == ["LICENSE.md"]
    assert "hatchling>=1.27" in metadata["build-system"]["requires"]

    extras = project["optional-dependencies"]
    assert "pydantic>=2.4.0" in extras["validation"]
    assert "pydantic>=2.4.0" in extras["all"]
    assert "gitpython>=3.1.62" in extras["project"]
    assert "gitpython>=3.1.62" in extras["all"]
    assert "cryptography>=50.0.1" in extras["secure"]
    assert "cryptography>=50.0.1" in extras["all"]
    assert "matplotlib>=3.10.9" in extras["plot"]

    classifiers = set(project["classifiers"])
    assert "Programming Language :: Python :: 3.11" in classifiers
    assert "Programming Language :: Python :: 3.12" in classifiers
    assert "Typing :: Typed" in classifiers

    urls = project["urls"]
    for key in ("Source", "Issues", "Changelog", "Security", "Documentation"):
        assert key in urls


def test_pep561_marker_is_present() -> None:
    assert (PACKAGE_DIR / "py.typed").is_file()


def test_api_reference_covers_public_top_level_namespaces() -> None:
    expected = {
        f"gunz_utils.{path.stem}"
        for path in PACKAGE_DIR.glob("*.py")
        if not path.name.startswith("_") and _declares_public_all(path)
    }
    documented = _documented_modules()
    missing = sorted(expected - documented)
    assert missing == []


def test_api_reference_covers_optional_backends_and_benchmark_namespace() -> None:
    expected = {"gunz_utils.benchmark"}
    ext_dir = PACKAGE_DIR / "ext"
    expected.update(
        f"gunz_utils.ext.{path.stem}"
        for path in ext_dir.glob("*.py")
        if not path.name.startswith("_") and _declares_public_all(path)
    )
    documented = _documented_modules()
    missing = sorted(expected - documented)
    assert missing == []


def test_agent_policy_and_documentation_layout() -> None:
    assert (PROJECT_ROOT / "AGENTS.md").is_file()
    assert not (PROJECT_ROOT / "guides").exists()


def test_github_actions_are_pinned_to_full_commit_shas() -> None:
    workflow = CI_WORKFLOW.read_text(encoding="utf-8")
    refs = re.findall(r"^\s*-?\s*uses:\s+([^\s#]+)", workflow, re.MULTILINE)
    assert refs
    offenders = []
    for ref in refs:
        if ref.startswith("./"):
            continue
        if "@" not in ref:
            offenders.append(ref)
            continue
        _action, revision = ref.rsplit("@", 1)
        if re.fullmatch(r"[0-9a-fA-F]{40}", revision) is None:
            offenders.append(ref)
    assert offenders == []


def test_pytest_pin_is_past_cve_2025_71176() -> None:
    vulnerable = "pytest==" + "9.0.2"
    patched = "pytest==" + "9.0.3"
    for path in (
        CI_WORKFLOW,
        CI_SCRIPT,
        CONTRIBUTING,
        README,
        INSTALLATION,
    ):
        content = path.read_text(encoding="utf-8")
        assert vulnerable not in content, path
        assert patched in content, path


def test_no_static_import_cycles() -> None:
    """Verify intra-package imports form a DAG with zero static cycles."""
    graph: dict[str, set[str]] = {}
    all_mods: dict[str, Path] = {}
    for py_path in sorted(PACKAGE_DIR.rglob("*.py")):
        rel = py_path.relative_to(PACKAGE_DIR.parent).with_suffix("")
        parts = list(rel.parts)
        if parts[-1] == "__init__":
            mod_name = ".".join(parts[:-1])
        else:
            mod_name = ".".join(parts)
        all_mods[mod_name] = py_path

    def _iter_module_level_imports(
        node: ast.AST,
    ) -> list[ast.ImportFrom]:
        out: list[ast.ImportFrom] = []
        for child in ast.iter_child_nodes(node):
            if isinstance(child, ast.ImportFrom):
                out.append(child)
            elif not isinstance(
                child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
            ):
                out.extend(_iter_module_level_imports(child))
        return out

    for mod_name, py_path in all_mods.items():
        tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
        deps: set[str] = set()
        pkg_parts = (
            mod_name.split(".")[:-1]
            if py_path.name != "__init__.py"
            else mod_name.split(".")
        )
        for node in _iter_module_level_imports(tree):
            if node.level > 0:
                base = pkg_parts[: len(pkg_parts) - (node.level - 1)]
                if node.module:
                    target = ".".join([*base, node.module])
                    if target in all_mods and target != mod_name:
                        deps.add(target)
                else:
                    prefix = ".".join(base)
                    for alias in node.names:
                        cand = f"{prefix}.{alias.name}"
                        if cand in all_mods and cand != mod_name:
                            deps.add(cand)
            elif node.module and node.module.startswith("gunz_utils"):
                if node.module in all_mods and node.module != mod_name:
                    deps.add(node.module)
        graph[mod_name] = deps

    state: dict[str, int] = {}
    cycles: list[list[str]] = []

    def _dfs(
        node: str,
        stack: list[str],
    ) -> None:
        state[node] = 1
        stack.append(node)
        for nxt in sorted(graph.get(node, ())):
            st = state.get(nxt, 0)
            if st == 1:
                idx = stack.index(nxt)
                cycles.append([*stack[idx:], nxt])
            elif st == 0:
                _dfs(nxt, stack)
        stack.pop()
        state[node] = 2

    for mod in sorted(graph):
        if state.get(mod, 0) == 0:
            _dfs(mod, [])
    assert cycles == [], f"static import cycles detected: {cycles}"


def test_fast_zero_dep_root_import() -> None:
    """Verify importing gunz_utils root completes quickly without optional deps."""
    import os
    import subprocess
    import sys

    env = dict(os.environ)
    src_path = str(PROJECT_ROOT / "src")
    env["PYTHONPATH"] = f"{src_path}{os.pathsep}{env.get('PYTHONPATH', '')}".strip(
        os.pathsep
    )
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import time; t0=time.perf_counter(); import gunz_utils; "
            "print(time.perf_counter()-t0)",
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=10,
        check=True,
    )
    elapsed = float(proc.stdout.strip())
    assert elapsed < 0.5, f"root import took too long: {elapsed:.3f}s"


def test_all_exports_are_unique_and_resolvable() -> None:
    """Verify __all__ declarations contain unique, resolvable symbols."""
    import importlib

    for py_path in sorted(PACKAGE_DIR.glob("*.py")):
        if py_path.name.startswith("_") or not _declares_public_all(py_path):
            continue
        try:
            mod = importlib.import_module(f"gunz_utils.{py_path.stem}")
        except ImportError:
            #? Optional-extra modules (e.g. pydantic-backed models) are validated in
            #? isolation
            continue
        exported = getattr(mod, "__all__", [])
        assert len(exported) == len(set(exported)), (
            f"duplicate __all__ entries in {py_path.name}"
        )
        missing = [sym for sym in exported if not hasattr(mod, sym)]
        assert missing == [], (
            f"unresolvable __all__ symbols in {py_path.name}: {missing}"
        )


def test_api_reference_covers_benchmark_submodules() -> None:
    """Verify every gunz_utils.benchmark.* submodule is documented in api.rst."""
    bench_dir = PACKAGE_DIR / "benchmark"
    expected = {
        f"gunz_utils.benchmark.{path.stem}"
        for path in bench_dir.glob("*.py")
        if not path.name.startswith("_") and _declares_public_all(path)
    }
    documented = _documented_modules()
    missing = sorted(expected - documented)
    assert missing == [], f"undocumented benchmark submodules: {missing}"


def test_foundation_modules_have_no_intra_package_dependencies() -> None:
    """Verify core foundation helpers (_validation, sentinels) stay leaf modules."""
    for rel in ("_validation.py", "sentinels.py"):
        tree = ast.parse((PACKAGE_DIR / rel).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and (
                node.level > 0 or (node.module and node.module.startswith("gunz_utils"))
            ):
                raise AssertionError(
                    f"{rel} must not import sibling gunz_utils modules"
                )
