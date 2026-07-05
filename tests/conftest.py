"""Shared fixtures.

Tests exercise the pipeline phase scripts both as importable modules (unit)
and via their CLI (integration), so we expose the scripts directory on
sys.path and a subprocess helper. Everything writes under pytest's tmp_path —
never data/input or data/output — so the snapshot-guard hook is irrelevant
here.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = REPO_ROOT / ".claude" / "skills" / "data-pipeline" / "scripts"

# Make `io_utils`, `clean_apply`, etc. importable the same way they resolve at
# runtime (script dir on sys.path[0]).
sys.path.insert(0, str(SCRIPTS_DIR))


@pytest.fixture
def sample_df() -> pd.DataFrame:
    """12 rows with a missing value, an outlier, an exact duplicate,
    whitespace and case variants, and two numeric columns (for bivariate)."""
    df = pd.DataFrame(
        {
            "age": [21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 999, None],
            "score": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, 9.0, 10.0, 11.0, 12.0],
            "city": [
                "NYC", " NYC ", "nyc", "LA", "LA", "LA",
                "SF", "SF", "SF", "SF", "LA", "NYC",
            ],
        }
    )
    # Force an exact duplicate row.
    df.loc[len(df)] = df.iloc[0]
    return df


@pytest.fixture
def csv_path(tmp_path: Path, sample_df: pd.DataFrame) -> Path:
    p = tmp_path / "data.csv"
    sample_df.to_csv(p, index=False)
    return p


@pytest.fixture
def parquet_path(tmp_path: Path, sample_df: pd.DataFrame) -> Path:
    p = tmp_path / "data.parquet"
    sample_df.to_parquet(p, index=False)
    return p


@pytest.fixture
def run_script():
    """Invoke a phase script by filename via its CLI; return CompletedProcess."""

    def _run(script_name: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / script_name), *map(str, args)],
            capture_output=True,
            text=True,
        )

    return _run
