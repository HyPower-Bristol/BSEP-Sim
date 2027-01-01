# Contributing to BSEP-Sim

Anyone can open a pull request: HyPower members by pushing a branch here, everyone else from a fork. `main` is protected. A PR merges once CI passes and a maintainer approves.

## Ground rules

- Model constants come from a cited published source. Test data is used to check predictions and is not used to tune them.
- An error band comes from held-out residuals or a source-stated measurement error. Without one, the result is flagged UNVALIDATED.
- Every new model output ships with a hand calculation or an independent cross-check that lines up, or is marked UNVALIDATED.
- Do not commit papers, third-party datasets or other teams' test data. Cite them in `docs/references.bib`.

## Setup

See `docs/install.md`. Run the fast tests before pushing:

```bash
python -m pytest -q -m "not slow"
```

Add `-n auto` to run one test process per core, as CI does.

Team members with the private test data set `BSEP_DATA_PRIVATE` to its folder, which is laid out like `data/` (`r2s_drive/`, `validation/r2s26_*.csv`). Tests marked `needs_private_data` run when it is there and are skipped otherwise.

## Results-changing PRs

If your change moves a result (Isp, c*, wall temperature, coolant rise, margins), say in the PR what moved, by how much and why, and add the `results-changing` label.

The `regression` job in CI runs every public config and compares its headline results with `tests/baselines/`. When a change is meant, update the baselines in the same PR:

```bash
python tools/regression_baselines.py
```

## Validation rank (1-5)

Every feature has a rank in `docs/status/features.csv`, shown in the README and `docs/status/index.md`.

| Rank | Name | Meaning |
|---|---|---|
| 5 | Validated | Compared against measured test data, with the held residual stated |
| 4 | Verified | Agrees with an independent code, an exact solution or a hand calculation that was run |
| 3 | Works, unchecked | Runs, with no independent check yet (UNVALIDATED) |
| 2 | Partial | Partly built, or its check disagrees or was withdrawn |
| 1 | Not built | Listed so someone can pick it up |

New features land at 3 or below. Raising a feature to 4 or 5 needs the evidence in the same PR: a `bsep verify` registry check, a test against an independent or exact value, or a hand calculation. `tests/test_feature_status.py` fails if a rank-4 or rank-5 row names evidence that does not exist. After editing the CSV run `python tools/status_table.py`.

## New modules

A new module in any package of `bsep_sim/` needs a row in `docs/status/modules.csv` in the same PR:

| Column | Content |
|---|---|
| `module` | Path below `bsep_sim/`, for example `heat/bartz.py`. Rows are sorted by it. |
| `test` | A file in `tests/` that imports the module. |
| `page` | A page in `docs/models/` that names the module, or another docs page written with its folder. |
| `check` | A hand calculation or independent check, written as in `features.csv` (`registry:`, `test:` or `handcalc:`). Write `no-numbers` for a module that works out no engineering number, such as a page or a file reader. |
| `since` | Empty. `alpha` marks a module older than this rule. |

`tests/test_module_evidence.py` checks the rows. The older modules still have gaps. When you fill one, lower `MAX_GAPS` in that file.

## Issues

Anyone can open an issue. Issues from people without maintainer rights get `needs-triage`. A maintainer adds `approved` once it is accepted. Only `approved` issues are scheduled work. The `approved` label is removed automatically if anyone else adds it.

## Releases

Maintainers tag `vX.Y.Z` on `main` (pre-releases `vX.Y.Z-alpha.N`). Below 1.0, a minor version may change results. The release notes list which.

Before a tag, run the click-through of the app and commit its result, `tests/ui/last_run.json`, with 0 faults. It opens every page, input, state, tab and menu in Chromium:

```
bsep serve --port 8765
node tests/ui/run.js
```

`tests/ui/settings.js` changes every control of the pages that you name and lists what moved, what was refused and what broke:

```
node tests/ui/settings.js out.json demo_3kN_40bar 4.3,4.5
```
