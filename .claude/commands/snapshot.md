---
description: Manually save a snapshot of the current dataset state to data/snapshots/.
---

Save the current in-memory dataset to `data/snapshots/<dataset>/manual-<ISO-timestamp>.parquet` (where `<dataset>` is the input file's stem) and append a record to `logs/session.log`. (Per-dataset default; flat `data/snapshots/<dataset>-manual-<ISO-timestamp>.parquet` only when `output.per_dataset_folder: false`. The `snapshot_guard` hook recognizes only the per-dataset directory.)
