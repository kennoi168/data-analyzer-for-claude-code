"""
Generate a JSON schema contract from a parquet/CSV table by introspection.

Output shape matches `.claude/skills/data-pipeline/assets/schema-example.json`
and is consumed by `/validate-schema`.

Strictness levels:
    --strictness types       types + nullability only
    --strictness ranges      + min/max for numerics, enum for low-cardinality strings, date bounds
    --strictness full        + regex patterns for ID-like columns, unique flags, cross-column rule stubs

Usage:
    python scripts/generate_schema.py <input.parquet> <output.json>
        [--strictness {types,ranges,full}]
        [--title TITLE]
        [--enum-max N]         max distinct values to inline as enum (default 20)
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd
from pandas.api.types import (
    is_bool_dtype,
    is_datetime64_any_dtype,
    is_float_dtype,
    is_integer_dtype,
    is_numeric_dtype,
    is_string_dtype,
)


# Regexes that fingerprint common ID/email/code formats
ID_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("^[0-9a-f]{32}$",                 re.compile(r"^[0-9a-f]{32}$")),
    ("^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
        re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")),
    ("^[A-Z]{2}$",                     re.compile(r"^[A-Z]{2}$")),
    ("^[0-9]{5}$",                     re.compile(r"^[0-9]{5}$")),
    ("^[0-9]{4}-[0-9]{2}-[0-9]{2}$",   re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")),
    ("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$", re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")),
]


def pandas_type_to_schema_type(s: pd.Series) -> str:
    if is_bool_dtype(s):       return "boolean"
    if is_integer_dtype(s):    return "integer"
    if is_float_dtype(s):      return "number"
    if is_datetime64_any_dtype(s): return "datetime"
    return "string"


def infer_regex(values: pd.Series) -> str | None:
    sample = values.dropna().astype(str).head(200)
    if sample.empty:
        return None
    for pattern_str, pattern in ID_PATTERNS:
        if sample.map(pattern.match).notna().all() and sample.map(lambda v: bool(pattern.match(v))).all():
            return pattern_str
    return None


def column_schema(s: pd.Series, strictness: str, enum_max: int) -> dict:
    n_rows = len(s)
    n_null = int(s.isna().sum())
    n_unique = int(s.nunique(dropna=True))
    schema_type = pandas_type_to_schema_type(s)

    col: dict = {
        "type": schema_type,
        "nullable": n_null > 0,
    }

    if strictness == "types":
        return col

    if is_numeric_dtype(s) and not is_bool_dtype(s):
        non_null = s.dropna()
        if not non_null.empty:
            lo, hi = non_null.min(), non_null.max()
            col["min"] = int(lo) if is_integer_dtype(s) else float(lo)
            col["max"] = int(hi) if is_integer_dtype(s) else float(hi)

    elif is_datetime64_any_dtype(s):
        non_null = s.dropna()
        if not non_null.empty:
            col["min"] = non_null.min().strftime("%Y-%m-%d")
            col["max"] = non_null.max().strftime("%Y-%m-%d")

    elif is_string_dtype(s) or s.dtype == object:
        non_null = s.dropna().astype(str)
        if not non_null.empty and n_unique <= enum_max:
            col["enum"] = sorted(non_null.unique().tolist())

    if strictness == "full":
        if n_unique == (n_rows - n_null) and n_rows > 0:
            col["unique"] = True
        if (is_string_dtype(s) or s.dtype == object) and "enum" not in col:
            pattern = infer_regex(s)
            if pattern is not None:
                col["pattern"] = pattern

    return col


def cross_column_rule_stubs(df: pd.DataFrame) -> list[dict]:
    rules: list[dict] = []
    rule_id = 1

    datetime_cols = [c for c in df.columns if is_datetime64_any_dtype(df[c])]
    pairs = [
        ("purchase", "approved"), ("approved", "delivered"),
        ("created", "updated"), ("start", "end"),
        ("order", "delivery"), ("shipped", "delivered"),
    ]
    for early_kw, late_kw in pairs:
        early = next((c for c in datetime_cols if early_kw in c.lower()), None)
        late  = next((c for c in datetime_cols if late_kw  in c.lower() and c != early), None)
        if early and late:
            rules.append({
                "id": f"R-{rule_id:03d}",
                "description": f"{early} must be on or before {late}",
                "expression": f"{early} IS NULL OR {late} IS NULL OR {early} <= {late}",
            })
            rule_id += 1

    for c in df.columns:
        if c.lower().endswith(("_price", "_value", "_amount", "_freight")) and is_numeric_dtype(df[c]):
            rules.append({
                "id": f"R-{rule_id:03d}",
                "description": f"{c} must be non-negative",
                "expression": f"{c} IS NULL OR {c} >= 0",
            })
            rule_id += 1

    return rules


def load_table(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".parquet":
        return pd.read_parquet(path)
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path)
    raise ValueError(f"Unsupported input format: {path.suffix}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("input", type=Path)
    ap.add_argument("output", type=Path)
    ap.add_argument("--strictness", choices=["types", "ranges", "full"], default="full")
    ap.add_argument("--title", default=None)
    ap.add_argument("--enum-max", type=int, default=20)
    args = ap.parse_args()

    df = load_table(args.input)
    title = args.title or args.input.stem.replace("_", " ").title() + " Schema"

    schema: dict = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": title,
        "description": (
            f"Auto-generated from {args.input.name} "
            f"({len(df):,} rows, {len(df.columns)} columns, strictness={args.strictness}). "
            "Review and adjust before treating as a contract."
        ),
        "type": "object",
        "columns": {
            name: column_schema(df[name], args.strictness, args.enum_max)
            for name in df.columns
        },
    }

    if args.strictness == "full":
        rules = cross_column_rule_stubs(df)
        if rules:
            schema["rules"] = rules

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(schema, indent=2), encoding="utf-8")
    print(f"Wrote {args.output} ({len(df.columns)} columns, {len(schema.get('rules', []))} rules)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
