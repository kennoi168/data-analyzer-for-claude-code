"""Shared table I/O for the pipeline scripts.

Every phase script (profile, quality, clean, eda) must read the same set of
formats — otherwise a file that profiles cleanly gets silently misparsed by a
later phase (e.g. an .xlsx fed to read_csv). This is the single source of truth
for "what can the pipeline load".

Standalone scripts in this directory add their own directory to sys.path[0]
when run as `python .../scripts/<name>.py ...`, so a plain `from io_utils
import load_table` resolves without any package install.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

SUPPORTED_EXTS = {
    ".csv", ".tsv", ".xlsx", ".xls", ".json", ".jsonl", ".parquet", ".feather",
}


def load_table(path) -> pd.DataFrame:
    """Read a tabular file into a DataFrame, dispatching on extension.

    Raises ValueError on an unsupported extension so callers fail loudly
    instead of falling through to a wrong reader.
    """
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".csv":
        return pd.read_csv(path)
    if ext == ".tsv":
        return pd.read_csv(path, sep="\t")
    if ext in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    if ext == ".json":
        return pd.read_json(path)
    if ext == ".jsonl":
        return pd.read_json(path, lines=True)
    if ext == ".parquet":
        return pd.read_parquet(path)
    if ext == ".feather":
        return pd.read_feather(path)
    raise ValueError(
        f"Unsupported file type: {path.suffix!r}. "
        f"Supported: {', '.join(sorted(SUPPORTED_EXTS))}"
    )
