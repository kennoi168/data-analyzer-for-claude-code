"""Phase 1 — Discovery & Profiling.

Invoked by profiler-quality-agent (Phase 1 step). Reads a dataset path and writes a profile JSON.

Usage:
    python profile_dataset.py <input_path> <output_json_path>
"""

# pyright: reportArgumentType=false

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from io_utils import SUPPORTED_EXTS, load_table


def column_profile(s: pd.Series) -> dict:
    out: dict = {
        "name": s.name,
        "dtype": str(s.dtype),
        "pct_missing": float(s.isna().mean()),
        "n_unique": int(s.nunique(dropna=True)),
        "sample_values": s.dropna().head(5).astype(str).tolist(),
    }
    if pd.api.types.is_numeric_dtype(s):
        out["stats"] = {
            "min": float(s.min()),
            "max": float(s.max()),
            "mean": float(s.mean()),
            "median": float(s.median()),
            "std": float(s.std()),
            "skew": float(s.skew()),
        }
    elif pd.api.types.is_datetime64_any_dtype(s):
        out["stats"] = {
            "min": str(s.min()),
            "max": str(s.max()),
        }
    else:
        vc = s.value_counts(dropna=True).head(5)
        out["stats"] = {"top_values": [{"value": str(k), "count": int(v)} for k, v in vc.items()]}
    return out


def read_lineage(path: Path) -> dict | None:
    """Return the lineage sidecar for `path`, or None if single-source.

    A derived multi-table dataset is shipped with `<stem>.lineage.json` next
    to it (written by scripts/_lineage.py). Embedding it here is what lets the
    report draw an ERD — phase 1 is the only place that still sees the
    dataset's origin before it is flattened. Read-only; a malformed sidecar is
    surfaced rather than silently dropped.
    """
    sidecar = path.with_name(path.stem + ".lineage.json")
    if not sidecar.exists():
        return None
    try:
        doc = json.loads(sidecar.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        return {"error": f"unreadable lineage sidecar {sidecar.name}: {e}"}
    doc["_sidecar"] = sidecar.name
    return doc


def classify(df: pd.DataFrame) -> str:
    has_datetime = any(pd.api.types.is_datetime64_any_dtype(df[c]) for c in df.columns)
    object_cols = [c for c in df.columns if df[c].dtype == "object"]
    long_text = any(
        df[c].dropna().astype(str).str.len().mean() > 100 for c in object_cols if not df[c].empty
    )
    if has_datetime:
        return "time-series"
    if long_text:
        return "text"
    return "tabular"


def profile(path: Path) -> dict:
    df = load_table(path)
    lineage = read_lineage(path)
    return {
        "phase": 1,
        "agent": "profiler-quality-agent",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "path": str(path.resolve()),
            "format": path.suffix.lower().lstrip("."),
            "shape": list(df.shape),
            "memory_mb": round(df.memory_usage(deep=True).sum() / 1024 / 1024, 2),
            "category": classify(df),
            "multi_table": bool(lineage and "error" not in lineage),
        },
        "lineage": lineage,
        "columns": [column_profile(df[c]) for c in df.columns],
        "samples": {
            "head": df.head(5).astype(str).to_dict(orient="records"),
            "tail": df.tail(5).astype(str).to_dict(orient="records"),
            "random": df.sample(min(5, len(df)), random_state=42).astype(str).to_dict(orient="records"),
        },
    }


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    if src.suffix.lower() not in SUPPORTED_EXTS:
        print(f"Unsupported file type: {src.suffix}", file=sys.stderr)
        return 1
    out = profile(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, indent=2, default=str))
    print(f"Wrote profile to {dst}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
