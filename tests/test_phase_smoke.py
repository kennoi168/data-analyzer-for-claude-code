"""Smoke tests: each read-only phase script runs end-to-end on a fixture and
emits its expected JSON shape. Catches import/IO regressions (e.g. the shared
loader) before a real pipeline run."""

from __future__ import annotations

import json

import pandas as pd


def test_profile_runs_and_is_reproducible(tmp_path, csv_path, run_script):
    o1, o2 = tmp_path / "p1.json", tmp_path / "p2.json"
    assert run_script("profile_dataset.py", csv_path, o1).returncode == 0
    assert run_script("profile_dataset.py", csv_path, o2).returncode == 0
    j1 = json.loads(o1.read_text())
    assert j1["phase"] == 1 and j1["dataset"]["shape"][0] == 13
    # random_state pin -> the sampled rows are stable run to run.
    assert json.loads(o2.read_text())["samples"]["random"] == j1["samples"]["random"]


def test_quality_runs_and_scorecards(tmp_path, csv_path, run_script):
    o = tmp_path / "q.json"
    assert run_script("quality_check.py", csv_path, o).returncode == 0
    j = json.loads(o.read_text())
    assert j["phase"] == 2
    assert 0 <= j["scorecard"]["overall"] <= 100
    # fixture has a missing value, an exact dup, whitespace + case variants.
    types = {i["type"] for i in j["issues"]}
    assert {"missing", "duplicate"} <= types


def test_quality_reads_parquet_too(tmp_path, parquet_path, run_script):
    o = tmp_path / "q.json"
    assert run_script("quality_check.py", parquet_path, o).returncode == 0
    assert json.loads(o.read_text())["phase"] == 2


def test_eda_runs_with_bivariate(tmp_path, csv_path, run_script):
    o = tmp_path / "e.json"
    assert run_script("eda_run.py", csv_path, o).returncode == 0
    j = json.loads(o.read_text())
    assert j["phase"] == 4
    assert j["univariate"]
    # age & score are both numeric -> one bivariate pair.
    assert any(set(p["pair"]) == {"age", "score"} for p in j["bivariate"])


def test_eda_max_pairs_caps_pairs_not_columns(tmp_path, run_script):
    # 4 numeric cols -> C(4,2)=6 candidate pairs; --max-pairs 3 must return
    # exactly the 3 strongest by |r| (regression for the old hardcoded [:30]
    # + column/pair conflation).
    rng = range(40)
    df = pd.DataFrame({
        "a": list(rng),
        "b": [x * 2 for x in rng],          # perfectly correlated with a
        "c": [(-x) for x in rng],           # perfectly anti-correlated with a
        "d": [(x % 7) for x in rng],        # weak
    })
    src = tmp_path / "n.csv"
    df.to_csv(src, index=False)
    out = tmp_path / "e.json"
    assert run_script("eda_run.py", src, out, "--max-pairs", "3").returncode == 0
    pairs = json.loads(out.read_text())["bivariate"]
    assert len(pairs) == 3
    rs = [abs(p["r"]) for p in pairs]
    assert rs == sorted(rs, reverse=True)

