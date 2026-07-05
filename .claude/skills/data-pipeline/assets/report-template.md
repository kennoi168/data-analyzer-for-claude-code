# {{dataset_name}} — Analysis Report

*Generated {{timestamp}} · pipeline run {{run_hash}}*

---

## Executive Summary

{{executive_summary_bullets}}

---

## Data Overview

**Source:** `{{dataset_path}}`
**Shape:** {{n_rows}} rows × {{n_cols}} columns
**Memory:** {{memory_mb}} MB
**Type:** {{dataset_category}}

### {{conditional_erd_section}}

### Schema — final table

Complete column listing of the final analyzed table (all {{n_cols}} columns, no truncation).

{{schema_table}}

{{overview_charts}}

---

## Data Quality

### Scorecard

{{quality_scorecard_table}}

### Issues found and fixed

{{quality_issues_table}}

{{quality_charts}}

### Cleaning summary

{{cleaning_log_summary}}

---

## Exploratory Analysis

### Distributions

{{distribution_findings}}

{{distribution_charts}}

### Relationships

{{relationship_findings}}

{{relationship_charts}}

### {{conditional_target_section}}

### {{conditional_time_section}}

### Segment analysis

{{segment_findings}}

---

## Key Insights

{{ranked_insights_with_charts}}

---

{{conditional_feature_engineering_section}}

## Recommendations

{{recommendations_list}}

---

## Appendix

### Methodology

{{methodology_notes}}

### Cleaning Log

{{full_cleaning_log}}

### Reproducibility

- **Config:** see `configs/active-config.yaml`
- **Package versions:** see `logs/run-{{run_hash}}.environment.txt`
- **Run hash:** `{{run_hash}}`
- **Pipeline runtime:** {{runtime_seconds}}s
