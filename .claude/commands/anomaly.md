---
description: Standalone anomaly detection across the full dataset.
argument-hint: [--method isolation_forest|lof|dbscan|autoencoder] [--tag-column <name>]
---

Run unsupervised anomaly detection. Default: ensemble of Isolation Forest + LOF.

For each row:
- Confidence score (0–1)
- SHAP-based feature attributions for the top anomalies

If `--tag-column <name>` is passed, add a column to the dataset (snapshot first).

Save report to `reports/<dataset>-anomaly-<ISO-timestamp>.md` (where `<dataset>` is the input file's stem) with the top 50 anomalies, their scores, and feature attributions.
