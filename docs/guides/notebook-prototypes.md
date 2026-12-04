# Notebook prototype imports

Keep trial code in `prototypes/<module>/` at the project root. Keep notebooks
under `notebooks/prototypes/`. Shared, supported code belongs in `src/`.

```python
from gunz_utils.notebook import setup_notebook

PROJECT_ROOT = setup_notebook(
    prototype_modules=("visualization",),
    autoreload=False,
)
from notebook_figures import load_topic
```

This finds the project root from the notebook's working directory. It adds the
root, `src/` and `prototypes/visualization/` to Python's import paths. No parent
folder counting is needed. Use `anchor=` if the working directory is outside
the project.

For nested folders, use `prototype_modules=("visualization.contacts",)`.
Folder names must be valid identifiers, separated by dots. Folders must exist
inside the project's `prototypes/` directory. Missing folders and links that
leave it raise an error before import paths change.

Existing `subpaths=("prototypes/visualization",)` calls still work. Do not select
two folders containing conflicting helper filenames; Python uses import order
and caches already imported modules.
