---
description: Export the current (cleaned) dataset to data/output/.
argument-hint: [--format parquet|csv|feather|xlsx]
---

Default: Parquet. Supported: parquet, csv, feather, xlsx.

Write to `data/output/<dataset>/<dataset>-export-<ISO-timestamp>.<ext>` (where `<dataset>` is the input file's stem; per-dataset default, flat `data/output/<dataset>-export-<ISO-timestamp>.<ext>` only when `output.per_dataset_folder: false`). Note in `logs/session.log`.
