# ML Prep Checklist

Reference loaded by the `ml-prep`. Step through this in order.

## Before you start

- [ ] `target_column` is set (`/set-target`).
- [ ] `id_column` is set if rows have a unique key (`/set-id`).
- [ ] `date_column` is set if temporal (`/set-date`).
- [ ] Phase 3 (Data Cleaning) has run, or the dataset is known clean.
- [ ] A snapshot exists in `data/snapshots/` from before this run.

## Encoding categoricals

| Cardinality | Strategy | Notes |
|---|---|---|
| ≤ 10 | One-hot | Drop one column to avoid dummy trap if using linear models |
| 11 – 50 | Target encoding | Only with target set; risk of leakage — use cross-validation folds |
| 11 – 50 (no target) | Hashing | Fixed-width, deterministic |
| > 50 | Frequency encoding + log | Preserves rank-order signal |

Always preserve the encoding mapping in the feature dictionary.

## Scaling numerics

| Strategy | Use when |
|---|---|
| Standard (Z-score) | Default — most models tolerate this |
| MinMax (0–1) | Neural networks, when bounded output preferred |
| Robust (median/IQR) | Heavy outliers present (flagged by Phase 2 — Data Quality Assessment) |
| None | Tree-based models (RF, GBM) — but harmless |

Skip the target column.

## Skew handling

For each numeric feature with `|skew| > 1`:

| Sign | Transform |
|---|---|
| All positive | log1p |
| Mixed sign or includes zero | Yeo-Johnson |
| Bounded [0, 1] | logit (with epsilon) |

Log the transform in the feature dictionary so it can be reversed.

## Feature engineering

> **Owned by the `feature-engineering-agent`** (read-only recommender; it writes the plan `logs/phase8-feature-eng.json`, ml-prep builds the columns at Step 2), not by ml-prep directly. The gate flags below live in the `feature_eng` block in `default-config.yaml`, and the live catalog (incl. missingness indicators, row-family aggregates, date-deltas, rare-level flags) lives in `.claude/agents/feature-engineering-agent.md`. The summary here is the legacy subset.

Conservative defaults (on — cheap, bounded):

- **Date columns**: year, month, day, dayofweek, is_weekend, hour, is_business_hour.
- **Datetime → cyclic**: sin/cos encoding for month, dayofweek (preserves periodicity).
- **Text columns** (object, cardinality > 100): length, word count.

Config-gated expansions (off by default — each can multiply the column count):

| Flag | Produces | Guard |
|---|---|---|
| `auto_ratio` | ratios for EDA-flagged numeric pairs | denominator-zero guard |
| `interactions` | pairwise products / degree-2 polynomial of top-`interactions_top_k` numerics by target MI | capped at k (default 5) |
| `binning` | quantile / domain-edge ordinal bins for skewed numerics | store bin edges in the dictionary |
| `aggregations` | group-by count/mean/max/recency from a child table (multi-table) | aggregate **before** the join; window must exclude post-event rows |

Do not aggressively feature-engineer. Every generated feature bloats the dictionary, must be replay-logged, and risks leakage — aggregations and interactions most of all.

## Feature selection

> **Owned by the `feature-selection-agent`** (read-only recommender; it writes the keep/drop recommendation `logs/phase8-feature-select.json`). ml-prep applies the `drop[]` at Step 3 — before encoding, so deselected columns are never one-hot-expanded then dropped — and surfaces the list for confirmation unless `--auto`. Gates live in the `feature_select` block in `default-config.yaml`.

The agent scores the candidate space (original + the engineered columns from the FE plan) on five criteria:

| Criterion | Drop candidate when |
|---|---|
| Low-variance / near-constant | variance < `feature_select.variance_threshold` |
| Redundancy (correlation / VIF) | in a cluster at `corr_threshold`, or VIF > `vif_threshold` — keep one representative |
| Model importance | near-zero importance from a quick tree estimator |
| Mutual information with target | MI < `mutual_info.min_mi` (skipped when no target) |
| Column meaning / domain | `domain_drop` match, or a column whose meaning makes it a leak / non-generalizable; `domain_keep` always wins |

A drop must name its criteria + a rationale. Never drop on a single weak signal alone; record every cut in the feature dictionary's `dropped[]`.

## Leakage detection

For every engineered feature:

1. Compute correlation with target.
2. If `|r| > 0.95`, suspect leakage.
3. Check whether the feature derives from columns that include post-event information (e.g., `total_revenue` when target is `did_purchase`).
4. Manual flags from `configs/active-config.yaml#leakage_columns` are excluded unconditionally.

Always surface flagged features to the user before saving.

## Save format

| Format | Use |
|---|---|
| Parquet | Default — typed, compressed, fast |
| Feather | Cross-language, faster reads |
| CSV | **Reject.** Loses dtypes. |

## Feature dictionary

Required fields per feature: `name`, `dtype`, `source` (original / engineered), `transforms` (ordered list), `stats` (post-transform summary). Optional: `from` (parent column for engineered), `encoding`, `leakage_flag`. Alongside `features[]`, keep a top-level `dropped[]` audit — one record per column removed by selection or leakage, with `by` (`feature_selection` / `leakage`) and `reason` — so the final feature space is reproducible from the contract alone.

`stats` must be **replay-sufficient**, not just summary: store the actual parameters each `transform` needs to reproduce on unseen rows (median + IQR for robust scale, mean + std for standard scale, the category→code map for encodings, λ for Yeo-Johnson). The dictionary is the contract that lets a downstream modeling step reproduce the pipeline from this file alone — a thin descriptive summary that can't be replayed is a broken contract.
