"""Phase 4 — EDA (Exploratory Data Analysis).

Invoked by eda-insight-agent (Phase 4 step). Runs univariate, bivariate, and multivariate passes.
Time-series and target passes run only when configured columns are present.

Usage:
    python eda_run.py <input_path> <output_json_path> [--target <col>] [--date <col>] [--max-pairs N]

`--max-pairs` is the `eda.max_pairs_for_correlation` config value; the eda-insight-agent
resolves config (active over default) and passes it, the same way it passes
`--target`/`--date`. The script itself stays config/YAML-free.
"""

# pyright: reportArgumentType=false

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from io_utils import load_table


def univariate(df: pd.DataFrame) -> list[dict]:
    out = []
    for col in df.columns:
        s = df[col].dropna()
        if s.empty:
            continue
        rec = {"column": col, "dtype": str(s.dtype), "n": int(len(s))}
        if pd.api.types.is_numeric_dtype(s):
            rec["stats"] = {
                "mean": float(s.mean()),
                "median": float(s.median()),
                "std": float(s.std()),
                "skew": float(s.skew()),
                "kurtosis": float(s.kurtosis()),
                "q1": float(s.quantile(0.25)),
                "q3": float(s.quantile(0.75)),
            }
        else:
            vc = s.value_counts().head(5)
            rec["stats"] = {"top": [{"value": str(k), "count": int(v)} for k, v in vc.items()]}
        out.append(rec)
    return out


def bivariate(df: pd.DataFrame, max_pairs: int = 30, max_cols: int = 50) -> list[dict]:
    """Top `max_pairs` numeric column pairs by |Spearman r|.

    `max_pairs` caps the returned *pairs* (was previously conflated with a
    column cap, and the result was then hard-truncated to 30 regardless).
    `max_cols` separately bounds the O(n^2) correlation cost: when there are
    more numeric columns than that, only the highest-variance ones are used.
    """
    numeric = df.select_dtypes(include=[np.number])
    if numeric.shape[1] > max_cols:
        top_cols = numeric.var().nlargest(max_cols).index
        numeric = df[top_cols]
    corr = numeric.corr(method="spearman").abs()
    pairs = []
    cols = corr.columns.tolist()
    for i in range(len(cols)):
        for j in range(i + 1, len(cols)):
            pairs.append(
                {
                    "pair": [cols[i], cols[j]],
                    "method": "spearman",
                    "r": float(corr.iloc[i, j]),
                }
            )
    pairs.sort(key=lambda p: -abs(p["r"]))
    return pairs[:max_pairs]


def target_analysis(df: pd.DataFrame, target: str) -> dict:
    if target not in df.columns:
        return {"skipped": "target column not present"}
    y = df[target]
    out: dict = {"target": target, "dtype": str(y.dtype), "n": int(y.notna().sum())}
    if pd.api.types.is_numeric_dtype(y):
        out["stats"] = {"mean": float(y.mean()), "std": float(y.std())}
    else:
        out["class_balance"] = y.value_counts(normalize=True).to_dict()
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--target")
    parser.add_argument("--date")
    parser.add_argument(
        "--max-pairs", type=int, default=30,
        help="top correlation pairs to keep (eda.max_pairs_for_correlation)",
    )
    args = parser.parse_args()

    src = Path(args.input)
    df = load_table(src)

    out = {
        "phase": 4,
        "agent": "eda-insight-agent",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "univariate": univariate(df),
        "bivariate": bivariate(df, max_pairs=args.max_pairs),
    }
    if args.target:
        out["target"] = target_analysis(df, args.target)
    if args.date and args.date in df.columns:
        out["time"] = {"date_column": args.date, "range": [str(df[args.date].min()), str(df[args.date].max())]}

    dst = Path(args.output)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, indent=2, default=str))
    print(f"Wrote EDA findings to {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
