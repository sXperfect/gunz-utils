# Notebook library checks

## Goal
Remove the shared causes of the 27 baseline failures found while checking REN's
notebook helpers. Keep existing edits, notebooks, outputs and release history.

## Summary / Conclusion
- The broader synchronous test run passed: **2431 passed, 55 skipped, 19 deselected, 1 warning, 313 subtests passed in 231.65s (0:03:51)**.
- The focused checks passed: **122 passed, 1 warning in 17.63s**.
- Scoped Ruff, release metadata validation and strict Sphinx documentation passed.
- This is not a full release qualification. Asynchronous tests, complete mypy,
  packaging isolation and Python 3.12 compatibility remain unchecked here.

## Data / Setup
Work ran on Ikarus in `/home/adhisant/projects/gunz/libs/utils`, branch
`codex/glossary-math`, using the existing `ren` and `gunz-utils` environments.
No dependencies were installed. The existing notebook CLI and package metadata
edits were preserved. No notebooks, figures, model results, versions or tags
were changed. This modifies the Ikarus checkout only; the older editor checkout
was not synchronized.

## Experiments
The previous glossary task recorded 27 synchronous failures and reproduced all
27 with the earlier notebook helper. This task inspected those failures and ran
the affected test modules before a comparable broader synchronous run.
Commands and logs are under `tmp/scripts/notebook_gate/` and
`tmp/logs/notebook_gate/`. Original affected files are preserved under
`tmp/work/nbgate/before/`.

## Causes and fixes
1. Release commands searched enclosing Git repositories when their explicit root
   had no `.git` metadata. Test folders inside this checkout therefore inherited
   its release tags. Release commands now reject such roots. An independent
   regression creates a real parent repository with tag `v99.0.0` and verifies
   that a nested source folder neither inherits tags nor runs Git commands.
2. Two project lookup error tests assumed temporary folders were outside all
   repositories. They now model the missing lookup results directly. Existing
   real filesystem lookup and separate-project tests remain in the focused run.
3. Notebook helper and CLI namespaces were missing from the API reference.
   Both are documented. Benchmark aliases remain visible but their implementation
   modules own the documentation index entries, avoiding ambiguous references.
4. Mathematical absolute-value bars needed literal markup. HealthStatus listed
   attributes twice through autodoc. The provenance GitInfo type reference needed
   its full module name. These documentation fixes passed strict Sphinx.
5. The existing health-model changelog fragment used a prohibited level-one
   heading. It now uses level three. Release versions and tags were preserved.

## Limits and next steps
The existing environment lacks pytest-asyncio. The broader run explicitly
excluded 19 asynchronous tests; it must not be reported as a complete suite.
Earlier mypy findings included a notebook manifest return type and missing
optional type information. Those findings were not repaired or reclassified by
this task. Packaging and cross-version checks were not run.

The release check still advises that version 1.18.0 lacks a matching tag and
that current fragments require a minor release. These are review items for a
future release, not reasons to create tags during this task.

## Reproduction
From the Ikarus checkout, run `bash tmp/scripts/notebook_gate/check.sh` and
`bash tmp/scripts/notebook_gate/broader.sh`. The first recorded Ruff invocation
used `python -m ruff`, which was unavailable in that environment. The broader
script uses the existing Ruff executable. Three test line lengths and one
existing modern-syntax style finding were then corrected; see `lint-final.log`.
Test temporary files were kept under the project-local `tmp/work/nbgate`.
