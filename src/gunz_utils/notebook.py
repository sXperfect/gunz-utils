"""
Jupyter notebook bootstrap helpers.

Provides a single-call setup for notebooks that need to import local project
source: it resolves the project root, injects the root (and optionally
``src/`` plus additional subpaths) into ``sys.path``, and can enable IPython
autoreload so local edits are picked up automatically.
"""

# =============================================================================
# METADATA
# =============================================================================
__author__ = "Yeremia Gunawan Adhisantoso"
__email__ = "yeremiag@gmail.com"
__license__ = "Clear BSD"

# =============================================================================
# STANDARD LIBRARY IMPORTS
# =============================================================================
import os
import pathlib
import sys
import typing as t
import warnings

# =============================================================================
# LOCAL APPLICATION IMPORTS
# =============================================================================
from .notebook_assets import (
    ArtifactCache,
    NotebookAssets,
    apply_plot_style,
    file_fingerprint,
    resolve_data_root,
)

try:
    from .ext.project_gitpython import resolve_project_root
except ImportError:
    from .ext.project_stdlib import resolve_project_root

try:
    from IPython import get_ipython
except Exception:
    get_ipython = None

__all__ = [
    "ArtifactCache",
    "NotebookAssets",
    "apply_plot_style",
    "file_fingerprint",
    "is_colab",
    "is_notebook",
    "resolve_data_root",
    "setup_notebook",
]


def _active_env_name() -> str:
    """Return active conda/mamba environment name, falling back to sys.prefix."""
    env = os.environ.get("CONDA_DEFAULT_ENV")
    if env:
        return env
    return pathlib.Path(sys.prefix).name


def setup_notebook(
    anchor: str = ".",
    src: bool = True,
    subpaths: t.Sequence[str | pathlib.Path] = (),
    autoreload: bool = True,
    expected_env: str | None = None,
    verbose: bool = False,
    *,
    prototype_modules: t.Sequence[str] = (),
) -> pathlib.Path:
    """Bootstrap a notebook to import project source.

    Resolves the project root, injects the root (and optionally ``src/`` and
    additional subpaths) into ``sys.path``, optionally enables IPython
    ``%autoreload``, and optionally checks that the kernel matches
    ``expected_env``.

    Parameters
    ----------
    anchor : str, optional
        Path to start searching for the project root from, by default the
        current working directory.
    src : bool, optional
        If True, injects ``<root>/src`` into ``sys.path``, by default True.
    subpaths : t.Sequence[str | pathlib.Path], optional
        Additional subdirectories of the root to inject into ``sys.path``.
    autoreload : bool, optional
        If True and running under IPython, enables ``%load_ext autoreload``
        and ``%autoreload 2``, by default True.
    expected_env : str | None, optional
        If set, emit a ``UserWarning`` when the active conda/mamba environment
        name does not match ``expected_env``.
    verbose : bool, optional
        If True, print resolved root, active environment name, and Python path.

    prototype_modules : sequence of str, optional
        Prototype folders under ``<root>/prototypes``, for example
        ``("visualization",)``. Dots select nested folders. Each folder must
        exist and stay inside the project. Its modules can then be imported
        by filename, for example ``from notebook_figures import load_topic``.
        Existing ``subpaths`` behavior is unchanged.

    Examples
    --------
    >>> root = setup_notebook(prototype_modules=("visualization",))

    Returns
    -------
    pathlib.Path
        The resolved project root.
    """
    if isinstance(prototype_modules, (str, bytes, bytearray)):
        raise TypeError("prototype_modules must be a sequence of module names")
    folders = []
    for name in prototype_modules:
        if not isinstance(name, str) or not all(
            part.isidentifier() for part in name.split(".")
        ):
            raise ValueError("Prototype names must be identifiers separated by dots")
        folders.append(pathlib.Path("prototypes", *name.split(".")))
    if folders:
        if isinstance(subpaths, (str, bytes, bytearray)):
            raise TypeError("subpaths must be a sequence of paths")
        project = resolve_project_root(anchor=anchor, inject_to_sys_path=False)
        prototype_root = (project / "prototypes").resolve()
        for folder in folders:
            candidate = (project / folder).resolve()
            if not candidate.is_relative_to(project) or not candidate.is_relative_to(
                prototype_root
            ):
                raise ValueError("Prototype folders must stay inside the project")
            if not candidate.is_dir():
                raise FileNotFoundError(f"Prototype folder does not exist: {folder}")
        subpaths = (*subpaths, *folders)
    root = resolve_project_root(
        anchor=anchor,
        inject_to_sys_path=True,
        src=src,
        subpaths=subpaths,
    )
    if autoreload:
        _enable_autoreload()
    active_env = _active_env_name()
    if expected_env and active_env != expected_env:
        warnings.warn(
            f"Active kernel env is {active_env!r} ({sys.executable}), "
            f"expected {expected_env!r}.",
            UserWarning,
            stacklevel=2,
        )
    if verbose:
        print(f"repo_root={root} | env={active_env} | python={sys.executable}")
    return root


def _enable_autoreload() -> None:
    """Enable IPython autoreload when running inside a Jupyter/IPython kernel."""
    if get_ipython is None:
        return

    ipython = get_ipython()
    if ipython is None:
        return

    try:
        ipython.run_line_magic("load_ext", "autoreload")
        ipython.run_line_magic("autoreload", "2")
    except Exception:
        return


def is_notebook() -> bool:
    """Return True if currently executing within an IPython or Jupyter notebook shell.
    """
    if get_ipython is None:
        return False
    try:
        shell = get_ipython().__class__.__name__
        return "ZMQInteractiveShell" in shell or "ColabShell" in shell
    except Exception:
        return False


def is_colab() -> bool:
    """Return True if executing in a Google Colaboratory environment."""
    return "google.colab" in sys.modules

