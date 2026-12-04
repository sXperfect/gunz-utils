---
status: done
---
# Complete notebook library checks

## Goal
Find shared causes of the 27 previously recorded baseline failures. Preserve
existing notebook CLI and package metadata edits. Do not install dependencies.

## Plan
1. Check failures and preserve original files under `tmp/work/nbgate/before`.
2. Fix release-root isolation, location-dependent tests, and public API docs.
3. Run focused tests, Ruff, release checks, and strict documentation checks.
4. Record what passed and any remaining limits.

## Progress
The test temporary folders live inside the checkout. Release commands wrongly
read enclosing Git tags when their explicit root has no Git metadata. Two root
lookup tests also assumed their temporary folders were outside every project.
Notebook helper modules need API reference entries. The existing HealthStatus
fragment has an invalid level-one heading. Documentation also has duplicate
alias targets and unescaped mathematical bars.

## Reproduction
Host: Ikarus. Checkout: `/home/adhisant/projects/gunz/libs/utils`.
Branch: `codex/glossary-math`. Environments: existing `ren` for focused pytest,
`gunz-utils` for Ruff, release checks and Sphinx. Helpers and logs:
`tmp/scripts/notebook_gate/`, `tmp/logs/notebook_gate/`.

## Result
2431 passed, 55 skipped, 19 deselected, 1 warning, 313 subtests passed in 231.65s (0:03:51)

Scoped Ruff, release checks and strict Sphinx passed. Full library qualification
remains open for the reasons in [the report](../../analysis/notebook-library-checks.md).
No installs, commits, pushes or releases were performed.
