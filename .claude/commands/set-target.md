---
description: Designate a column as the ML target variable.
argument-hint: <column>
---

Set `target_column` to $ARGUMENTS in `configs/active-config.yaml`. Validate that the column exists in the loaded dataset; reject otherwise.

Affects: Phase 4 (EDA — Exploratory Data Analysis) target analysis, Phase 5 (Insight Extraction) feature ranking, Phase 8 (ML-Ready Formatting) leakage detection.
