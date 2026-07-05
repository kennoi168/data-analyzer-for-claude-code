"""Optional add-on — generate an editable EDA Jupyter notebook scaffold.

This does NOT run the pipeline's Phase 4 — EDA (`eda_run.py` does that and emits
JSON). It produces an *unexecuted* `.ipynb` the user can open in Jupyter and
run/edit themselves: load, shape, dtypes, missingness, univariate plots,
correlation heatmap, plus optional target/time sections.

Read-only with respect to the dataset — it only peeks at columns/dtypes to
decide which cells to emit. The notebook is built as nbformat-v4 JSON directly,
so there is no `nbformat`/`jupyter` dependency at generation time (matching
`eda_run.py`, which sticks to pandas/numpy).

Usage:
    python eda_notebook.py <input_path> <output_ipynb_path> \
        [--target <col>] [--date <col>] [--id <col>] [--max-plots N]
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from itertools import count
from pathlib import Path

import pandas as pd

from io_utils import load_table

MAX_PLOTS_DEFAULT = 12

_cell_id = count(1)


def _next_id() -> str:
    """Stable per-notebook cell id (nbformat 4.5+ requires one)."""
    return f"cell-{next(_cell_id):03d}"


def md(text: str) -> dict:
    """A markdown cell."""
    return {
        "cell_type": "markdown",
        "id": _next_id(),
        "metadata": {},
        "source": _lines(text),
    }


def code(text: str) -> dict:
    """A code cell (unexecuted)."""
    return {
        "cell_type": "code",
        "id": _next_id(),
        "metadata": {},
        "execution_count": None,
        "outputs": [],
        "source": _lines(text),
    }


def _lines(text: str) -> list[str]:
    """nbformat stores source as a list of lines, each keeping its newline."""
    body = text.strip("\n")
    parts = body.split("\n")
    return [p + "\n" for p in parts[:-1]] + [parts[-1]]


def build_cells(
    df: pd.DataFrame,
    src_posix: str,
    dataset: str,
    target: str | None,
    date: str | None,
    id_col: str | None,
    max_plots: int,
) -> list[dict]:
    is_parquet = src_posix.endswith(".parquet")
    numeric = [c for c in df.select_dtypes("number").columns if c != id_col]
    categorical = [
        c
        for c in df.select_dtypes(include=["object", "category", "bool"]).columns
        if c != id_col
    ]
    # Low-cardinality categoricals are the only ones worth bar-charting.
    plot_cats = [c for c in categorical if 1 < df[c].nunique(dropna=True) <= 20][
        :max_plots
    ]
    plot_nums = numeric[:max_plots]

    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    reader = "read_parquet" if is_parquet else "read_csv"

    cells: list[dict] = [
        md(
            f"""
# EDA — `{dataset}`

Auto-generated scaffold (`{generated}`). Read-only starting point — **edit freely**.

- **Source:** `{src_posix}`
- **Rows × cols:** {df.shape[0]:,} × {df.shape[1]}
- **Target:** {f'`{target}`' if target else '_not set_'} ·
  **Date:** {f'`{date}`' if date else '_not set_'} ·
  **ID:** {f'`{id_col}`' if id_col else '_not set_'}

This companion does not replace `/eda` (which writes `logs/phase4-eda.json`);
it is an interactive surface for exploration the agent passes can't anticipate.
"""
        ),
        code(
            """
import warnings

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

try:
    import seaborn as sns

    sns.set_theme(style="whitegrid")
    HAS_SNS = True
except ModuleNotFoundError:  # heatmap cell degrades gracefully without seaborn
    HAS_SNS = False

warnings.filterwarnings("ignore")
pd.set_option("display.max_columns", 100)
pd.set_option("display.width", 160)
"""
        ),
        code(
            f"""
SRC = r"{src_posix}"
df = pd.{reader}(SRC)
print(df.shape)
df.head()
"""
        ),
        md("## Structure — dtypes, memory, missingness"),
        code(
            """
info = pd.DataFrame({
    "dtype": df.dtypes.astype(str),
    "non_null": df.notna().sum(),
    "nulls": df.isna().sum(),
    "null_pct": (df.isna().mean() * 100).round(2),
    "n_unique": df.nunique(dropna=True),
})
info.sort_values("null_pct", ascending=False)
"""
        ),
        code(
            """
mem_mb = df.memory_usage(deep=True).sum() / 1024**2
print(f"in-memory: {mem_mb:.2f} MB")
df.describe(include="all").T
"""
        ),
    ]

    cells.append(md("## Missingness"))
    cells.append(
        code(
            """
miss = df.isna().mean().mul(100).sort_values(ascending=False)
miss = miss[miss > 0]
if miss.empty:
    print("No missing values.")
else:
    ax = miss.plot.barh(figsize=(8, max(2, 0.35 * len(miss))))
    ax.set_xlabel("% missing")
    ax.invert_yaxis()
    plt.tight_layout()
    plt.show()
"""
        )
    )

    if plot_nums:
        cells.append(
            md(
                f"## Univariate — numeric ({len(plot_nums)} of "
                f"{len(numeric)} shown)"
            )
        )
        cells.append(
            code(
                f"""
num_cols = {plot_nums!r}
n = len(num_cols)
ncol = 3
nrow = int(np.ceil(n / ncol))
fig, axes = plt.subplots(nrow, ncol, figsize=(5 * ncol, 3.2 * nrow))
for ax, col in zip(np.atleast_1d(axes).ravel(), num_cols):
    df[col].plot.hist(bins=40, ax=ax, title=col)
for ax in np.atleast_1d(axes).ravel()[n:]:
    ax.set_visible(False)
plt.tight_layout()
plt.show()

df[num_cols].agg(["mean", "median", "std", "skew", "kurt"]).T
"""
            )
        )

    if plot_cats:
        cells.append(
            md(
                f"## Univariate — categorical ({len(plot_cats)} low-cardinality "
                f"of {len(categorical)})"
            )
        )
        cells.append(
            code(
                f"""
cat_cols = {plot_cats!r}
for col in cat_cols:
    vc = df[col].value_counts().head(20)
    ax = vc.plot.bar(figsize=(8, 3), title=col)
    ax.set_ylabel("count")
    plt.tight_layout()
    plt.show()
"""
            )
        )

    if len(numeric) >= 2:
        cells.append(md("## Correlation — Spearman (rank, robust to skew)"))
        cells.append(
            code(
                f"""
num = df[{numeric!r}]
corr = num.corr(method="spearman")
fig, ax = plt.subplots(figsize=(min(1 + 0.6 * len(corr), 14),
                                min(1 + 0.6 * len(corr), 14)))
if HAS_SNS:
    sns.heatmap(corr, annot=len(corr) <= 12, fmt=".2f", cmap="coolwarm",
                center=0, square=True, ax=ax)
else:
    im = ax.imshow(corr, cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_xticks(range(len(corr)))
    ax.set_xticklabels(corr.columns, rotation=90)
    ax.set_yticks(range(len(corr)))
    ax.set_yticklabels(corr.columns)
    fig.colorbar(im)
plt.tight_layout()
plt.show()

# Strongest pairs
pairs = (corr.where(np.triu(np.ones(corr.shape), 1).astype(bool))
             .stack().abs().sort_values(ascending=False))
pairs.head(10)
"""
            )
        )

    if target and target in df.columns:
        cells.append(md(f"## Target — `{target}`"))
        if pd.api.types.is_numeric_dtype(df[target]):
            cells.append(
                code(
                    f"""
y = df[{target!r}]
print(y.describe())
y.plot.hist(bins=40, figsize=(8, 3), title={target!r})
plt.tight_layout()
plt.show()
"""
                )
            )
        else:
            cells.append(
                code(
                    f"""
y = df[{target!r}]
bal = y.value_counts(normalize=True).mul(100).round(2)
print(bal)
bal.plot.bar(figsize=(8, 3), title="class balance (%)")
plt.tight_layout()
plt.show()
"""
                )
            )

    if date and date in df.columns:
        cells.append(md(f"## Time — `{date}`"))
        target_line = (
            f"ts = df.assign(_d=pd.to_datetime(df[{date!r}], errors='coerce'))"
            f".dropna(subset=['_d']).set_index('_d')[{target!r}]"
            if target and target in df.columns and pd.api.types.is_numeric_dtype(df[target])
            else "ts = pd.to_datetime(df[%r], errors='coerce').dropna()"
            ".value_counts().sort_index()" % date
        )
        cells.append(
            code(
                f"""
{target_line}
ts.resample("M").mean().plot(figsize=(10, 3), title="monthly") if hasattr(
    ts, "resample") else ts.plot(figsize=(10, 3), title="over time")
plt.tight_layout()
plt.show()
"""
            )
        )

    cells.append(
        md(
            """
## Notes & next steps

_Scratchpad — record what you find, hypotheses to test, columns to engineer._

-
"""
        )
    )
    return cells


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--target")
    parser.add_argument("--date")
    parser.add_argument("--id", dest="id_col")
    parser.add_argument("--max-plots", type=int, default=MAX_PLOTS_DEFAULT)
    args = parser.parse_args()

    src = Path(args.input)
    if not src.exists():
        sys.stderr.write(f"input not found: {src}\n")
        return 1
    df = load_table(src)

    dataset = src.stem.lower().replace(" ", "_")
    cells = build_cells(
        df,
        src.as_posix(),
        dataset,
        args.target,
        args.date,
        args.id_col,
        args.max_plots,
    )

    notebook = {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {
                "display_name": "Python 3",
                "language": "python",
                "name": "python3",
            },
            "language_info": {"name": "python"},
            "generated_by": "eda_notebook.py",
            "dataset": dataset,
        },
        "cells": cells,
    }

    dst = Path(args.output)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(notebook, indent=1), encoding="utf-8")
    print(f"Wrote EDA notebook to {dst} ({len(cells)} cells)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
