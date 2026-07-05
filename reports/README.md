# reports/

Generated reports from the `report` and add-on commands.

| Pattern | Source |
|---|---|
| `<ISO-timestamp>.md` | `/report` (default) |
| `<ISO-timestamp>.html` | `/report --format html` |
| `<ISO-timestamp>.pdf` | `/report --format pdf` or `/pdf-report` |
| `<ISO-timestamp>.ipynb` | `/report --format notebook` |
| `share-<ts>.html` | `/share` (single-file, charts inlined) |
| `compare-<ts>.md` | `/compare` |
| `anomaly-<ts>.md` | `/anomaly` |
| `narrative-<ts>.md` | `/narrative` |
| `schema-validation-<ts>.md` | `/validate-schema` |

Reports are append-only — old runs are kept so you can compare.
