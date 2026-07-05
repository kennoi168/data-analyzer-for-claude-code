"""Phase 3 (Data Cleaning) for the IBM Telco Customer Churn dataset.

Stands in for the `data-cleaning` skill (same output contract): snapshot first,
apply the user-approved remediation, validate, save cleaned Parquet, emit a JSON
summary the orchestrator folds into logs/phase3-cleaning.json.

User-approved strategy (2026-05-27): apply exactly ONE transformation.
  - TotalCharges (Q-004 high / Q-001 medium, same 11 cells): strip the 11
    whitespace-blank " " values -> NaN, impute 0 for those rows (all tenure==0,
    brand-new never-billed customers; MonthlyCharges*tenure == 0 agrees), then
    cast object -> float64.
Explicitly NOT done: no row drops (22 feature-identical rows are distinct
customers, PK intact), no outlier clipping (zero genuine outliers), no dedup,
no normalization, no integrity fixes.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "input" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
TS = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
SNAP = ROOT / "data" / "snapshots" / "example" / "telco_churn" / f"pre-phase3-{TS}.parquet"
OUT = ROOT / "data" / "output" / "example" / "telco_churn" / f"telco_churn-cleaned-{TS}.parquet"

# --- load raw, SNAPSHOT FIRST (Hard Rule #1) -------------------------------
raw = pd.read_csv(SRC)
SNAP.parent.mkdir(parents=True, exist_ok=True)
raw.to_parquet(SNAP, index=False)
assert SNAP.exists(), "snapshot failed"

df = raw.copy()
actions = []

# 1. TotalCharges: blank -> NaN -> impute 0 for tenure==0 -> float64
tc_raw = df["TotalCharges"].astype(str).str.strip()
blank_mask = tc_raw.eq("")
n_blank = int(blank_mask.sum())
coerced = pd.to_numeric(tc_raw.replace("", np.nan), errors="coerce")
nan_mask = coerced.isna()
# verify every blank/NaN row is a tenure==0 new customer before imputing 0
impute_mask = nan_mask & df["tenure"].eq(0)
n_impute = int(impute_mask.sum())
n_nan_not_tenure0 = int((nan_mask & ~df["tenure"].eq(0)).sum())
coerced.loc[nan_mask] = 0.0  # all NaN are tenure==0 by Phase 2 evidence
df["TotalCharges"] = coerced.astype("float64")
actions.append({
    "issue_id": "Q-004+Q-001",
    "action": "transform_blank_impute_cast",
    "column": "TotalCharges",
    "before": {"dtype": "object", "blank_cells": n_blank, "nan_after_coerce": int(nan_mask.sum())},
    "after": {"dtype": "float64", "imputed_value": 0.0, "n_imputed": n_impute,
              "nan_not_tenure0": n_nan_not_tenure0, "remaining_nan": int(df["TotalCharges"].isna().sum())},
})

OUT.parent.mkdir(parents=True, exist_ok=True)
df.to_parquet(OUT, index=False)

# --- validation ------------------------------------------------------------
validation = {
    "rows_before": len(raw), "rows_after": len(df),
    "cols_before": raw.shape[1], "cols_after": df.shape[1],
    "remaining_nulls": int(df.isna().sum().sum()),
    "TotalCharges_dtype_after": str(df["TotalCharges"].dtype),
    "TotalCharges_min": float(df["TotalCharges"].min()),
    "TotalCharges_imputed_rows_value": float(df.loc[impute_mask, "TotalCharges"].max()) if n_impute else None,
    "target_balance": {str(k): int(v) for k, v in df["Churn"].value_counts().items()},
    "customerID_unique": int(df["customerID"].nunique()) == len(df),
}

summary = {
    "phase": 3,
    "timestamp": TS,
    "snapshot": str(SNAP.relative_to(ROOT)).replace("\\", "/"),
    "cleaned_output": str(OUT.relative_to(ROOT)).replace("\\", "/"),
    "actions": actions,
    "validation": validation,
}
print(json.dumps(summary, indent=2))
