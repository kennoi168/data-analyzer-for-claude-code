---
description: Phase 8 (ML-Ready Formatting, optional) — produce an ML-ready dataset. Encodes, scales, transforms, runs leakage detection. Does NOT split train/test.
argument-hint: [--feather]
---

Invoke the `ml-prep` skill with arguments: $ARGUMENTS

Snapshots the current state, applies the eight-step prep, and writes both:
- `data/output/<dataset>/<dataset>-ml-ready-<ts>.parquet` (or `.feather` with `--feather`)
- `data/output/<dataset>/<dataset>-ml-ready-<ts>.features.json` (feature dictionary)

(Per-dataset default; flat `data/output/<dataset>-ml-ready-<ts>.*` only when `output.per_dataset_folder: false`.)

`<dataset>` is the input file's stem (e.g., `sales_2024.csv` → `sales_2024`).

Surface any leakage flags before completing.
