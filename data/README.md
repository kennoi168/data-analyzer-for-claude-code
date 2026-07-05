# data/

Working directory for the data analysis pipeline.

| Folder | Contents | Mutated by |
|---|---|---|
| `input/` | Raw datasets you drop in. **Never modified.** | (you) |
| `snapshots/` | Pre-transformation copies, written before phases 3 and 8 | cleaning + ml-prep agents |
| `output/` | Cleaned datasets, ML-ready datasets, exported bundles | cleaning + ml-prep + export commands |

Snapshot file naming: `pre-phase<N>-<ISO-timestamp>.parquet` (auto) or `manual-<ISO-timestamp>.parquet` (via `/snapshot`).

Output file naming: `cleaned-<ts>.parquet`, `ml-ready-<ts>.parquet`, `export-<ts>.<ext>`, `bundle-<ts>.zip`.
