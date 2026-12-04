---
status: done
date: 2026-12-01
---
# Preserve mathematics when linking glossary terms

## Goal and plan
1. Preserve existing notebook-helper edits, record source hashes, and reproduce the REN F-60 finding using literal Markdown/notebook examples.
2. Protect mathematical spans before matching glossary terms. Preserve escaped currency, code, existing links, first-mention selection, dry runs and notebook outputs.
3. Run focused and full checks using existing environments; add a fixed changelog fragment and algorithm-contract record. Verify the original REN probe without rewriting scientific notebooks.

## Setup and preservation
Ikarus repository:/home/adhisant/projects/gunz/libs/utils. Branch:codex/glossary-math, created from existing main while retaining its dirty tracked/untracked notebook edits. Backups and hashes:tmp/work/gmath/before and before.json. Helpers/logs:tmp/{scripts,logs}/glossary_math. Use the existing gunz-utils mamba environment for core tests; the existing ren environment can run optional plotting tests without installing anything.

## Evidence so far
The baseline regressions produced16 failures and4 passes. The first implementation run passes all20 new cases. Broader notebook test collection in gunz-utils lacks matplotlib; this is an environment limitation, not a code assertion failure. Additional mixed-prose/Unicode and cell-boundary cases are included before full verification. The first remote preparation command used a non-login shell without mamba; it stopped before source edits and was rerun in a login shell.

## Contract
The deterministic linker accepts Markdown files or notebook Markdown cells. It must not link inside dollar-delimited or backslash-delimited mathematics, even across lines. Escaped opening characters and dollars in code/links must not create math regions. An unmatched mathematical opener conservatively protects the rest of the block. Each notebook Markdown cell is a separate block. Mathematical mentions do not consume the first eligible prose occurrence. Existing code cells, metadata and outputs are preserved. apply=False never writes; repeated application after linking is byte-stable.

Protection uses ordered text ranges, preserves Python character offsets for Unicode, and checks candidate membership by binary search. The scanner advances past consumed code/math regions. It uses no new optional dependency and does not change public arguments. This is a conservative Markdown helper, not a complete TeX or MathJax parser.

## Final checks and limits

- 25 new regression cases pass in the minimal gunz-utils environment. All 36 notebook-helper tests pass in existing ren; final result:36 passed in0.70s. Scoped Ruff passes.
- Broader synchronous result:27 failed,2401 passed,55 skipped,19 asynchronous tests deselected,313 subtests passed. The same27 failing cases were rerun with a separate source snapshot containing the original notebook helper; all27 fail there too. No live source was reverted. Baseline snapshot:tmp/work/gmath/baseline. Logs:nonasync.log and baseline-failures.log.
- Type checking reports four errors, identical to the untouched helper via mypy --shadow-file: an Any return plus missing optional library/stub packages. No new type error appears in this fix.
- Strict Sphinx build finishes with36 warnings treated as errors. Release check rejects the existing health-status-model.added.md heading and warns about the missing v1.18.0 tag. These gates remain open; the aggregate gate and packaging installations were not run. No dependency was installed and no release metadata was changed.
- Original REN protection probes pass for mathematics, display notation, fenced and inline code. All89 REN notebooks and92 report assets retain their hashes;16 REN helper/setup integration tests pass. REN evidence:tmp/outputs/glossary-mathematics/verification.json in its own repository.
- Branch:codex/glossary-math. Source hashes and focused diff:tmp/logs/glossary_math/{summary.json,source.diff}. This is a source-only fix; no commit, push or release. The editor host's separate Utils checkout was not synchronized.

## Retrospective

The bug came from matching ordinary glossary tokens before distinguishing mathematical content. The fix records protected ranges and checks candidate character positions before counting prose mentions. Literal-string oracles, dry-run checks, output preservation and Unicode/escape cases pass. The change reaches A3 focused algorithm verification. Full-library readiness remains separate and open. The broad test PID1727295 and managed session89747 have completed; no task jobs remain running.
