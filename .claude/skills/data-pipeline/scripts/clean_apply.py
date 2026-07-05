"""Phase 3 (Data Cleaning) — apply approved cleaning actions.

Invoked by data-cleaning after the user approves the remediation plan.
Snapshot is taken by the agent before this script runs.

Usage:
    python clean_apply.py <input_path> <plan_json> <output_path>

Plan JSON shape:
    {
      "actions": [
        {"issue_id": "Q-MISS-age", "action": "impute_median", "column": "age"},
        {"issue_id": "Q-OUT-revenue", "action": "clip_99_5", "column": "revenue"},
        ...
      ]
    }
"""

# pyright: reportArgumentType=false

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from io_utils import load_table


def apply_action(df: pd.DataFrame, action: dict) -> tuple[pd.DataFrame, dict]:
    name = action["action"]
    col = action.get("column")
    record = {"issue_id": action.get("issue_id"), "action": name, "column": col}

    if col is not None and col not in df.columns:
        raise ValueError(f"column {col!r} not in dataset")

    if name == "drop_duplicates":
        before = len(df)
        df = df.drop_duplicates()
        record["before"] = {"rows": before}
        record["after"] = {"rows": len(df)}
    elif name == "impute_median" and col:
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise ValueError(
                f"impute_median requires a numeric column; "
                f"{col!r} is {df[col].dtype}"
            )
        median = df[col].median()
        record["before"] = {"missing": int(df[col].isna().sum()), "median": float(median)}
        df[col] = df[col].fillna(median)
        record["after"] = {"missing": int(df[col].isna().sum())}
    elif name == "impute_mode" and col:
        modes = df[col].mode(dropna=True)
        if modes.empty:
            raise ValueError(f"impute_mode: column {col!r} has no non-null values")
        mode = modes.iloc[0]
        record["before"] = {"missing": int(df[col].isna().sum()), "mode": str(mode)}
        df[col] = df[col].fillna(mode)
        record["after"] = {"missing": int(df[col].isna().sum())}
    elif name == "drop_column" and col:
        record["before"] = {"present": True}
        df = df.drop(columns=[col])
        record["after"] = {"present": False}
    elif name == "clip_99_5" and col:
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise ValueError(
                f"clip_99_5 requires a numeric column; "
                f"{col!r} is {df[col].dtype}"
            )
        lo, hi = df[col].quantile([0.005, 0.995])
        record["before"] = {"min": float(df[col].min()), "max": float(df[col].max())}
        df[col] = df[col].clip(lower=lo, upper=hi)
        record["after"] = {"min": float(df[col].min()), "max": float(df[col].max())}
    elif name == "strip" and col:
        df[col] = df[col].astype(str).str.strip()
    elif name == "lowercase" and col:
        df[f"{col}_original"] = df[col]
        df[col] = df[col].astype(str).str.lower()
    else:
        record["status"] = "skipped"
        record["reason"] = "unknown action"
        return df, record
    record.setdefault("status", "applied")
    return df, record


def main() -> int:
    if len(sys.argv) != 4:
        print(__doc__, file=sys.stderr)
        return 2
    src = Path(sys.argv[1])
    plan = json.loads(Path(sys.argv[2]).read_text())
    dst = Path(sys.argv[3])

    df = load_table(src)

    # Each action is isolated: one failing fix records its error and the run
    # continues with the last good frame, so a single bad action can never
    # abort the whole plan or lose the log.
    actions_log: list[dict] = []
    for action in plan.get("actions", []):
        try:
            df, record = apply_action(df, action)
        except Exception as e:  # noqa: BLE001 — isolate per-action failure
            record = {
                "issue_id": action.get("issue_id"),
                "action": action.get("action"),
                "column": action.get("column"),
                "status": "failed",
                "error": f"{type(e).__name__}: {e}",
            }
        actions_log.append(record)

    counts = {"applied": 0, "skipped": 0, "failed": 0}
    for r in actions_log:
        counts[r.get("status", "applied")] = counts.get(r.get("status", "applied"), 0) + 1

    # Best-effort write of the cleaned frame; failure here is itself logged
    # rather than thrown, so the action log is always persisted.
    dst.parent.mkdir(parents=True, exist_ok=True)
    output_status = "written"
    try:
        df.to_parquet(dst, index=False)
    except Exception as e:  # noqa: BLE001 — record, don't lose the log
        output_status = f"failed: {type(e).__name__}: {e}"

    log_path = dst.with_suffix(".log.json")
    log_path.write_text(
        json.dumps(
            {
                "phase": 3,
                "agent": "data-cleaning",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "input": str(src),
                "output": str(dst),
                "output_status": output_status,
                "summary": counts,
                "actions": actions_log,
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    if output_status == "written":
        print(f"Wrote cleaned dataset to {dst}")
    else:
        print(f"Cleaned dataset NOT written ({output_status})", file=sys.stderr)
    print(f"Wrote action log to {log_path}")
    print(
        f"Actions: {counts['applied']} applied, "
        f"{counts['skipped']} skipped, {counts['failed']} failed"
    )
    return 0 if counts["failed"] == 0 and output_status == "written" else 1


if __name__ == "__main__":
    sys.exit(main())
