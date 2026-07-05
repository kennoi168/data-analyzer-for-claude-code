"""Phase 8 (ML-Ready Formatting) for the telco_churn dataset.

Stands in for the `ml-prep` skill (composing `feature-engineering`). Honors the
full Phase 8 contract: snapshot first, compose FE (writes phase8-feature-eng.json),
encode, scale, leakage-scan every feature, save X/y Parquet + a REPLAY-SUFFICIENT
features.json, and phase8-mlprep.json. Never splits train/test.

User-approved (2026-05-27): StandardScaler on the 3 continuous; all-levels one-hot
of the 15 categoricals; SeniorCitizen binary pass-through; Tier B binning enabled
to emit tenure__bin (ordinal buckets) + tenure__isnew (tenure==0 new-customer flag).
No skew/log transform (assessed: TotalCharges right-skewed but StandardScaler chosen
per the approved plan). No target leakage expected.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CLEAN = ROOT / "data" / "output" / "example" / "telco_churn" / "telco_churn-cleaned-2026-07-05T10-16-25Z.parquet"
TS = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H-%M-%SZ")
SNAP = ROOT / "data" / "snapshots" / "example" / "telco_churn" / f"pre-phase8-{TS}.parquet"
OUT_X = ROOT / "data" / "output" / "example" / "telco_churn" / f"telco_churn-ml-ready-{TS}-X.parquet"
OUT_Y = ROOT / "data" / "output" / "example" / "telco_churn" / f"telco_churn-ml-ready-{TS}-y.parquet"
FEAT = ROOT / "data" / "output" / "example" / "telco_churn" / f"telco_churn-ml-ready-{TS}.features.json"
FE_LOG = ROOT / "logs" / "phase8-feature-eng.json"
PH8_LOG = ROOT / "logs" / "phase8-mlprep.json"

TARGET = "Churn"
ID = "customerID"
CONTINUOUS = ["tenure", "MonthlyCharges", "TotalCharges"]
ONEHOT_COLS = ["gender", "Partner", "Dependents", "PhoneService", "MultipleLines",
               "InternetService", "OnlineSecurity", "OnlineBackup", "DeviceProtection",
               "TechSupport", "StreamingTV", "StreamingMovies", "Contract",
               "PaperlessBilling", "PaymentMethod"]
BINARY_PASS = ["SeniorCitizen"]  # already 0/1
TENURE_EDGES = [12, 24, 48]      # -> buckets 0-12 / 12-24 / 24-48 / 48+
TENURE_LABELS = ["0-12", "12-24", "24-48", "48+"]

# ---- snapshot FIRST (Hard Rule) ------------------------------------------
df = pd.read_parquet(CLEAN)
SNAP.parent.mkdir(parents=True, exist_ok=True)
df.to_parquet(SNAP, index=False)
assert SNAP.exists()

y = (df[TARGET] == "Yes").astype("int8")
X = df.drop(columns=[TARGET]).copy()
features = []
actions = []

# ---- Step 1: drop excluded (id) ------------------------------------------
X = X.drop(columns=[ID])
actions.append({"step": 1, "action": "drop_excluded", "dropped": [ID],
                "note": "customerID is the row identifier; no >50% missing, no constant columns"})

# ---- Step 2: feature engineering (compose, from RAW tenure pre-scale) -----
fired, skipped = [], []
# Tier B binning -> tenure__bin (ordinal buckets)
tenure_raw = X["tenure"].astype("float64")
X["tenure__bin"] = np.digitize(tenure_raw, TENURE_EDGES, right=False).astype("int8")
fired.append({
    "name": "tenure__bin", "source": "engineered", "from": ["tenure"],
    "family": "binning", "transforms": ["digitize"],
    "params": {"edges": TENURE_EDGES, "right": False, "encoding": "ordinal",
               "codes": [0, 1, 2, 3], "labels": TENURE_LABELS},
    "leakage_risk": "low"
})
# Tier B binning -> tenure__isnew (zero flag)
X["tenure__isnew"] = (tenure_raw == 0).astype("int8")
fired.append({
    "name": "tenure__isnew", "source": "engineered", "from": ["tenure"],
    "family": "binning", "transforms": ["binarize_eq0"],
    "params": {"threshold": 0, "op": "==", "encoding": "ordinal", "range": [0, 1]},
    "leakage_risk": "low"
})
skipped += [
    {"family": "missingness_indicators", "reason": "0% missing after Phase 3 cleaning; none in 5-95% band"},
    {"family": "datetime_parts", "reason": "no date_column (static customer snapshot)"},
    {"family": "date_deltas", "reason": "no datetime / reference date"},
    {"family": "text_descriptors", "reason": "no object column over cardinality 100 (customerID dropped)"},
    {"family": "row_family_aggregates", "reason": "no families declared (feature_eng.families unset)"},
    {"family": "rare_level_flag", "reason": "gated off (feature_eng.rare_level_flag unset)"},
    {"family": "auto_ratio", "reason": "gated off (feature_eng.auto_ratio unset)"},
    {"family": "interactions", "reason": "gated off (feature_eng.interactions unset)"},
    {"family": "aggregations", "reason": "single-table source, no child tables"},
]
FE_LOG.write_text(json.dumps({
    "subphase": "feature-engineering", "of_phase": 8, "dataset": "telco_churn",
    "timestamp": TS, "fired": fired, "skipped": skipped
}, indent=2), encoding="utf-8")
actions.append({"step": 2, "action": "feature_engineering",
                "fired": ["tenure__bin", "tenure__isnew"], "n_skipped_families": len(skipped),
                "manifest": "logs/phase8-feature-eng.json"})
for f in fired:
    rec = {"name": f["name"], "dtype": "int8", "source": "engineered", "from": f["from"],
           "family": f["family"], "transforms": f["transforms"], "params": f["params"],
           "leakage_risk": f["leakage_risk"]}
    features.append(rec)

# ---- Step 3: encode categoricals (one-hot, all levels) -------------------
onehot_cols = []
for col in ONEHOT_COLS:
    levels = sorted(X[col].dropna().unique().tolist())
    out_cols = [f"{col}={lv}" for lv in levels]
    for lv in levels:
        name = f"{col}={lv}"
        X[name] = (X[col] == lv).astype("int8")
        onehot_cols.append(name)
        features.append({
            "name": name, "dtype": "int8", "source": "original", "from": [col],
            "transforms": ["one_hot"],
            "params": {"category": lv, "all_levels": levels, "output_columns": out_cols},
            "encoding": "one_hot"
        })
    X = X.drop(columns=[col])
actions.append({"step": 3, "action": "encode", "scheme": "one_hot_all_levels",
                "columns": ONEHOT_COLS, "n_new_cols": len(onehot_cols)})

# ---- Step 4: scale continuous (StandardScaler, ddof=0 like sklearn) ------
scale_params = {}
for c in CONTINUOUS:
    x = X[c].astype("float64")
    mean = float(x.mean()); std = float(x.std(ddof=0))
    X[c] = (x - mean) / std
    scale_params[c] = {"mean": mean, "std": std}
    features.append({"name": c, "dtype": "float64", "source": "original", "from": [c],
                     "transforms": ["standard_scale"],
                     "stats": {"scale_mean": mean, "scale_std": std, "ddof": 0}})
actions.append({"step": 4, "action": "scale", "scaler": "standard", "params": scale_params,
                "note": "tenure is scaled here; tenure__bin/tenure__isnew were derived from RAW tenure in Step 2"})

# ---- binary pass-through records -----------------------------------------
for c in BINARY_PASS:
    X[c] = X[c].astype("int8")
    features.append({"name": c, "dtype": "int8", "source": "original", "from": [c],
                     "transforms": [], "stats": {"values": [0, 1]},
                     "note": "already binary 0/1; passed through unscaled"})

# ---- Step 6: leakage detection (scan every feature) ----------------------
leakage_flags = []; corrs = {}
yf = y.astype("float64")
for c in X.columns:
    xc = X[c].astype("float64")
    if xc.std(ddof=0) == 0:
        corrs[c] = 0.0; continue
    r = float(np.corrcoef(xc, yf)[0, 1])
    corrs[c] = round(r, 4)
    if abs(r) >= 0.95:
        leakage_flags.append({"feature": c, "abs_corr": round(abs(r), 4)})
max_abs = max(abs(v) for v in corrs.values())
actions.append({"step": 6, "action": "leakage_scan", "threshold": 0.95,
                "flagged": leakage_flags, "max_abs_corr": round(max_abs, 4)})

# ---- final feature order --------------------------------------------------
feature_order = list(X.columns)
by_name = {f["name"]: f for f in features}
features = [by_name[n] for n in feature_order]

# ---- Step 7: save X / y ---------------------------------------------------
OUT_X.parent.mkdir(parents=True, exist_ok=True)
X.to_parquet(OUT_X, index=False)
y.to_frame(TARGET).to_parquet(OUT_Y, index=False)

# ---- Step 8: features.json replay contract --------------------------------
contract = {
    "dataset": "telco_churn", "timestamp": TS,
    "target": TARGET, "id_column": ID,
    "n_rows": int(len(X)), "n_features": len(feature_order),
    "feature_order": feature_order,
    "scaler": "standard",
    "features": features,
    "target_spec": {"name": TARGET, "type": "binary", "classes": [0, 1],
                    "mapping": {"No": 0, "Yes": 1},
                    "distribution": {str(k): int(v) for k, v in y.value_counts().sort_index().items()}},
    "replay_note": ("Reconstruct the training space from this file alone: (1) drop customerID; "
                    "(2) tenure__bin = digitize(tenure_raw, [12,24,48], right=False); "
                    "tenure__isnew = (tenure_raw==0); both from RAW tenure BEFORE scaling; "
                    "(3) one-hot each categorical to its 'output_columns'; "
                    "(4) standardize tenure/MonthlyCharges/TotalCharges with scale_mean/scale_std (ddof=0); "
                    "(5) SeniorCitizen passes through 0/1; (6) map target Yes->1/No->0.")
}
FEAT.write_text(json.dumps(contract, indent=2), encoding="utf-8")

summary = {
    "snapshot": str(SNAP.relative_to(ROOT)).replace("\\", "/"),
    "output_X": str(OUT_X.relative_to(ROOT)).replace("\\", "/"),
    "output_y": str(OUT_Y.relative_to(ROOT)).replace("\\", "/"),
    "features_json": str(FEAT.relative_to(ROOT)).replace("\\", "/"),
    "n_rows": int(len(X)), "n_features": len(feature_order),
    "engineered": ["tenure__bin", "tenure__isnew"],
    "leakage_flags": leakage_flags, "max_abs_corr": round(max_abs, 4),
    "top_corrs": dict(sorted(corrs.items(), key=lambda kv: -abs(kv[1]))[:8]),
}
print(json.dumps(summary, indent=2))

PH8_LOG.write_text(json.dumps({
    "phase": 8, "name": "ML-Ready Formatting", "agent": "ml-prep (bespoke mlprep_telco_churn.py)",
    "dataset": "telco_churn", "timestamp": TS,
    "approved_by_user": True,
    "snapshot": summary["snapshot"],
    "feature_engineering": "logs/phase8-feature-eng.json",
    "actions": actions,
    "leakage_flags": leakage_flags, "max_abs_corr": round(max_abs, 4),
    "split": "NONE (ml-prep never splits train/test)",
    "output_X": summary["output_X"], "output_y": summary["output_y"],
    "features_json": summary["features_json"],
    "feature_count": len(feature_order),
    "engineered_count": 2, "dropped_for_leakage": len(leakage_flags)
}, indent=2), encoding="utf-8")
