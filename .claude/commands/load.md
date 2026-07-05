---
description: Load or reload a dataset from disk.
argument-hint: <path>
---

Load the dataset at: $ARGUMENTS

1. Verify the file exists and the format is supported (CSV, XLSX, JSON, JSONL, Parquet, Feather).
2. Update `configs/active-config.yaml` with `dataset_path` set to the resolved absolute path.
3. Run a quick sanity read (first 100 rows) to confirm the file parses.
4. Confirm to the user with shape and dtypes.

If a previous dataset was loaded, ask before replacing it.
