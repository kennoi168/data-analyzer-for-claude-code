"""io_utils.load_table — the single loader every phase shares.

Regression guard for the old bug class: profile_dataset supported many
formats while quality/eda/clean did `read_parquet if .parquet else read_csv`,
so an .xlsx that profiled cleanly was silently misparsed downstream.
"""

from __future__ import annotations

import pandas as pd
import pytest

from io_utils import SUPPORTED_EXTS, load_table


@pytest.mark.parametrize("ext", sorted(SUPPORTED_EXTS))
def test_load_table_roundtrips_every_supported_format(tmp_path, sample_df, ext):
    p = tmp_path / f"d{ext}"
    if ext == ".csv":
        sample_df.to_csv(p, index=False)
    elif ext == ".tsv":
        sample_df.to_csv(p, sep="\t", index=False)
    elif ext in {".xlsx", ".xls"}:
        pytest.importorskip("openpyxl")
        sample_df.to_excel(p, index=False)
    elif ext == ".json":
        sample_df.to_json(p)
    elif ext == ".jsonl":
        sample_df.to_json(p, orient="records", lines=True)
    elif ext == ".parquet":
        sample_df.to_parquet(p, index=False)
    elif ext == ".feather":
        sample_df.to_feather(p)
    else:  # pragma: no cover - guards a newly-added ext without a writer
        pytest.skip(f"no writer wired for {ext}")

    out = load_table(p)
    assert isinstance(out, pd.DataFrame)
    assert out.shape[0] == sample_df.shape[0]
    assert set(out.columns) == set(sample_df.columns)


def test_load_table_rejects_unsupported_extension(tmp_path):
    p = tmp_path / "notes.txt"
    p.write_text("hello")
    with pytest.raises(ValueError, match="Unsupported file type"):
        load_table(p)
