---
description: Bundle everything a separate ML training repo needs (Phase 8 — ML-Ready Formatting output + contract) into one zip.
argument-hint: [--include-cleaned]
---

Assemble the **ML training handoff bundle** — the complete, self-contained input a separate
training repo needs — into a single zip. This is read-only: it copies existing artifacts, it
does not mutate or re-run any phase.

Arguments: $ARGUMENTS

## Resolve the dataset

Read `configs/active-config.yaml` (fall back to `configs/default-config.yaml`) for the loaded
input file, and for the `target_column` / `id_column` / `date_column` designations and
`leakage_columns`. `<dataset>` is the input file's stem, lowercased, spaces → `_`.

## Preconditions (do not fabricate — fail clearly)

Phase 8 (ML-Ready Formatting) must have produced output. Require **all** of:

- A Phase 8 data file: the most recent `data/output/<dataset>/<dataset>-ml-ready-<ts>.parquet`
  (or `.feather`). If `output.per_dataset_folder` is `false`, use the flat
  `data/output/<dataset>-ml-ready-<ts>.*`.
- Its sibling `<dataset>-ml-ready-<ts>.features.json` with the **same timestamp**.
- `logs/phase8-mlprep.json` (provenance — snapshot id, actions, leakage flags).

If any are missing, stop and tell the user to run `/mlprep` first. Do not substitute an older
or mismatched pair.

## Bundle contents

Stage these into a temp folder, then zip:

| In the zip | Source | Notes |
|---|---|---|
| `mlready.parquet` (or `.feather`) | latest `*-ml-ready-<ts>.*` | the feature matrix; index is `id_column`, target unscaled & unsplit |
| `features.json` | matching `*-ml-ready-<ts>.features.json` | the reproducibility contract |
| `phase8-mlprep.json` | `logs/phase8-mlprep.json` | lineage: snapshot id, actions, leakage flags |
| `active-config.yaml` | resolved active (or default) config | exposes target/id/date + `leakage_columns` |
| `cleaned.parquet` | latest pre-phase8 snapshot for `<dataset>` | **only if `--include-cleaned`** — lets the trainer re-encode from clean |
| `MANIFEST.json` | generated (below) | machine-readable description of the bundle |
| `README.md` | generated (below) | the contract: what's here + what the training repo must own |

### `MANIFEST.json`

```json
{
  "bundle_version": 1,
  "dataset": "<dataset>",
  "created_utc": "<ISO8601 Z>",
  "source_pipeline_commit": "<git rev-parse --short HEAD>",
  "designations": { "target": "...", "id_column": "...", "date_column": "..." },
  "data_file": "mlready.parquet",
  "data_sha256": "<sha256 of the data file>",
  "rows": <int>, "feature_count": <int>,
  "snapshot_id": "<from phase8-mlprep.json>",
  "leakage_excluded": [ ... from phase8-mlprep.json ... ],
  "training_repo_must_provide": [
    "task.yaml (problem type, primary metric, imbalance strategy)",
    "split policy (random+seed | time-split on date_column | group-split)",
    "CV fold strategy (re-fit target-encoded features inside folds)",
    "model + HPO config",
    "inference transform replay from features.json transforms+stats"
  ]
}
```

Compute `rows` / `feature_count` from `features.json` (and the data file if needed) with a
short Python one-liner via Bash; do not guess.

### `README.md`

A short contract stub: which file is X vs y, that `id_column` is the index, that the target is
**unscaled and unsplit by design**, that transforms in `features.json` must be replayed at
inference, and the `training_repo_must_provide` list above.

## Output

Write to `exports/<dataset>/<dataset>-mlhandoff-<ISO-timestamp>.zip` (create
`exports/<dataset>/` lazily; flat `exports/` if `output.per_dataset_folder` is false).
Then remove the temp staging folder.

## Log & report

Log via `python scripts/log_event.py export-mlhandoff bundle <zip-path>` — never `echo`.

Print: the zip path, its contents with sizes, the resolved target/id/date, the data sha256,
and a one-line reminder that the training repo still owns `task.yaml` and the split policy.
