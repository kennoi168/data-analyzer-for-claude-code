---
description: Structural and statistical comparison between two datasets.
argument-hint: <dataset_a> <dataset_b>
---

Compare the two paths in $ARGUMENTS. Output:
- Schema diff (added, removed, renamed columns — fuzzy match on name + dtype)
- Per-column statistical drift (mean shift, distribution change, KL divergence)
- Row count delta
- Duplicate count delta
- Top 5 columns by drift score

Save report to `reports/<dataset_a>-vs-<dataset_b>-compare-<ISO-timestamp>.md` (each `<dataset>` is the corresponding input file's stem).
