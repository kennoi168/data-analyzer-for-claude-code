---
description: Optional add-on — generate an editable EDA Jupyter notebook for the loaded dataset.
argument-hint: [--max-plots N]
---

Generate an **editable EDA Jupyter notebook** scaffold for the loaded dataset. This is an
optional, read-only add-on — it does **not** run Phase 4 — EDA (`/eda` does that and writes
`logs/phase4-eda.json`) and it does **not** mutate the dataset, so no snapshot is needed.

Arguments: $ARGUMENTS

## Resolve the dataset

Read `configs/active-config.yaml` (fall back to `configs/default-config.yaml`) for the loaded
input file and the `target_column` / `id_column` / `date_column` designations. `<dataset>` is
the input file's stem, lowercased, spaces → `_`. Prefer the most recent cleaned output
(`data/output/<dataset>/<dataset>_clean.parquet`) if Phase 3 (Data Cleaning) has run; otherwise use the
original input.

## Generate

Run the script — pass designations through only when they are set:

```
python .claude/skills/data-pipeline/scripts/eda_notebook.py \
  <resolved-input> <output-ipynb> \
  [--target <target_column>] [--date <date_column>] [--id <id_column>] $ARGUMENTS
```

Output path: `notebooks/<dataset>/<dataset>-eda-<ISO-timestamp>.ipynb` (create
`notebooks/<dataset>/` lazily). If `output.per_dataset_folder` is `false`, use the flat
`notebooks/<dataset>-eda-<ts>.ipynb`. `notebooks/` is a new output root and follows the same
per-dataset wrapping rule as `charts/` and `reports/`.

## Log & report

Log via `python scripts/log_event.py eda-notebook generate <ipynb-path>` — never `echo`.

Print: the notebook path, the cell count, the resolved source file, which optional sections
(target / time) were emitted, and a one-line reminder that the notebook is unexecuted —
open it in Jupyter and run top-to-bottom.
