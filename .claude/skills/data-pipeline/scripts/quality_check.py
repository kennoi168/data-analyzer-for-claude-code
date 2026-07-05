"""Phase 2 — Data Quality Assessment.

Invoked by profiler-quality-agent (Phase 2 step). Reads a dataset path and writes an issue list JSON.

Usage:
    python quality_check.py <input_path> <output_json_path> [--config <path>]
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from io_utils import load_table


def issue(id_: str, type_: str, severity: str, column: str | None, summary: str, count: int, **rest) -> dict:
    return {
        "id": id_,
        "type": type_,
        "severity": severity,
        "column": column,
        "summary": summary,
        "count": int(count),
        **rest,
    }


def check_missing(df: pd.DataFrame, issues: list[dict]) -> dict:
    miss = df.isna().mean()
    completeness = float(1 - miss.mean())
    for col_, pct in miss.items():
        col = str(col_)
        if pct == 0:
            continue
        sev = "high" if pct > 0.30 else "medium" if pct > 0.05 else "low"
        issues.append(
            issue(
                f"Q-MISS-{col}",
                "missing",
                sev,
                col,
                f"{pct:.1%} missing",
                int(df[col].isna().sum()),
                suggested_fix="impute" if pct < 0.30 else "drop_column",
                fix_default_safe=pct < 0.30,
            )
        )
    return {"completeness": round(completeness * 100)}


def check_duplicates(df: pd.DataFrame, issues: list[dict]) -> dict:
    n_dup = int(df.duplicated().sum())
    uniqueness = float(1 - (n_dup / max(len(df), 1)))
    if n_dup:
        issues.append(
            issue(
                "Q-DUP-EXACT",
                "duplicate",
                "high" if n_dup > 0.05 * len(df) else "medium",
                None,
                f"{n_dup} exact duplicate rows",
                n_dup,
                suggested_fix="drop",
                fix_default_safe=True,
            )
        )
    return {"uniqueness": round(uniqueness * 100)}


def check_outliers(df: pd.DataFrame, issues: list[dict], contamination: float = 0.05) -> dict:
    numeric = df.select_dtypes(include=[np.number])
    if numeric.empty:
        return {"validity": 100}
    flagged_total = 0
    for col_ in numeric.columns:
        col = str(col_)
        s = numeric[col].dropna()
        if len(s) < 10:
            continue
        q1, q3 = s.quantile([0.25, 0.75])
        iqr = q3 - q1
        iqr_mask = (s < q1 - 1.5 * iqr) | (s > q3 + 1.5 * iqr)
        z_mask = (np.abs((s - s.mean()) / (s.std() or 1)) > 3)
        n_flagged = int((iqr_mask | z_mask).sum())
        if n_flagged:
            flagged_total += n_flagged
            issues.append(
                issue(
                    f"Q-OUT-{col}",
                    "outlier",
                    "medium" if n_flagged > 0.05 * len(s) else "low",
                    col,
                    f"{n_flagged} outliers (IQR ∪ |z|>3)",
                    n_flagged,
                    suggested_fix="clip",
                    fix_default_safe=False,
                )
            )
    validity = float(1 - flagged_total / max(numeric.size, 1))
    return {"validity": round(validity * 100)}


def check_consistency(df: pd.DataFrame, issues: list[dict]) -> dict:
    obj = df.select_dtypes(include=["object"])
    score = 100
    for col_ in obj.columns:
        col = str(col_)
        s = obj[col].dropna().astype(str)
        if s.empty:
            continue
        n_ws = int((s != s.str.strip()).sum())
        if n_ws:
            score -= 2
            issues.append(
                issue(
                    f"Q-WS-{col}",
                    "inconsistency",
                    "low",
                    col,
                    f"{n_ws} values with leading/trailing whitespace",
                    n_ws,
                    suggested_fix="strip",
                    fix_default_safe=True,
                )
            )
        if s.str.lower().nunique() < s.nunique():
            score -= 3
            issues.append(
                issue(
                    f"Q-CASE-{col}",
                    "inconsistency",
                    "low",
                    col,
                    "case-variant duplicates detected",
                    int(s.nunique() - s.str.lower().nunique()),
                    suggested_fix="lowercase",
                    fix_default_safe=False,
                )
            )
    return {"consistency": max(score, 0)}


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    df = load_table(src)

    issues: list[dict] = []
    scorecard = {}
    scorecard.update(check_missing(df, issues))
    scorecard.update(check_duplicates(df, issues))
    scorecard.update(check_outliers(df, issues))
    scorecard.update(check_consistency(df, issues))
    scorecard["integrity"] = 100  # placeholder until business rules are wired
    scorecard["overall"] = int(np.mean(list(scorecard.values())))

    out = {
        "phase": 2,
        "agent": "profiler-quality-agent",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "scorecard": scorecard,
        "issues": issues,
    }
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, indent=2, default=str))
    print(f"Wrote quality report to {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
