# Data Quality Methods

Reference loaded by the `profiler-quality-agent` (Phase 2) and `data-cleaning`. Load on demand to keep context lean.

## Missing values

### Classify the pattern

| Test | Implies |
|---|---|
| Missingness uncorrelated with any other column | MCAR (missing completely at random) |
| Missingness correlates with another *observed* column | MAR (missing at random, given observed) |
| Missingness correlates with the *unobserved* value itself | MNAR (missing not at random) |

A practical decision tree:
1. Run a logistic regression of `is_missing(col_X)` against all other columns.
2. If no coefficient is significant → likely MCAR.
3. If coefficients on observed columns are significant → MAR.
4. If pattern of missingness lines up with extreme values you can infer (e.g., income missing only above $200k) → suspect MNAR.

### Imputation by pattern

| Pattern | Acceptable strategies | Avoid |
|---|---|---|
| MCAR | mean / median / mode / drop | — |
| MAR | regression imputation, KNN, MICE | global mean (loses signal) |
| MNAR | imputation with indicator column, model-based with sensitivity analysis | dropping (severe selection bias) |

## Outliers

### Method choice

| Distribution | Recommended | Notes |
|---|---|---|
| Normal-ish, single mode | Z-score (\|z\|>3) | Conservative |
| Skewed | IQR (1.5× rule) | Distribution-free |
| High-dimensional | Isolation Forest | Captures multivariate outliers |
| Time series | Rolling z-score / STL residuals | Handles seasonality |

Run at least two methods and report agreement. An "outlier" flagged by one method only is a soft flag; flagged by two or more is high confidence.

## Duplicates

- **Exact**: full-row hash match.
- **Fuzzy**: normalize whitespace + lowercase, then compare on key columns. For string keys, Levenshtein ≤ 2 or token-set ratio > 90.
- **Temporal near-duplicates**: same key columns within a configurable time window.

Default policy: drop exact, flag fuzzy for user review.

## Inconsistency checks

- **Encoding**: detect non-UTF-8 bytes; check for mojibake patterns (e.g., `Ã©` for `é`).
- **Whitespace**: leading/trailing spaces, tabs, double spaces.
- **Case**: detect intended-categorical columns where same value appears in mixed case.
- **Format**: numeric strings with mixed thousands/decimal separators, date strings in mixed formats.

## Integrity

- **Foreign key**: every value in column X exists in the referenced primary-key column.
- **Range**: numeric columns within configured min/max.
- **Cross-column**: business rules (e.g., `end_date >= start_date`, `total = sum(parts)`).

## Remediation matrix

Used by the `data-cleaning` to propose fixes.

| Issue | Default fix | Alternative | Avoid |
|---|---|---|---|
| Missing < 5% numeric | impute median | impute mean | drop rows |
| Missing < 5% categorical | impute mode | "Unknown" sentinel | drop rows |
| Missing 5–30% | impute + indicator | KNN/MICE | drop column |
| Missing > 30% | drop column | impute (only if target-critical) | impute silently |
| Exact duplicate | drop (keep first) | drop (keep last with newer date) | retain |
| Fuzzy duplicate | flag, manual | merge on user approval | auto-merge |
| Outlier (multi-method) | clip to 99.5th pct | winsorize | drop |
| Outlier (single-method) | flag, retain | — | clip silently |
| Whitespace | strip | — | — |
| Case inconsistency | lowercase, preserve in `_original` | map to canonical | drop |
| Date format mismatch | parse with format guess | manual mapping | drop unparseable silently |
| Encoding | re-encode UTF-8 | — | — |

Always preserve a backup column when applying lossy transforms (suffix `_original`).
