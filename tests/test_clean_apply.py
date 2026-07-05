"""clean_apply hardening — a single bad action must never abort the plan or
lose the log, and the cleaned frame must still be written.
"""

from __future__ import annotations

import json

import pandas as pd

import clean_apply


def test_apply_action_success_marks_applied(sample_df):
    df, rec = clean_apply.apply_action(sample_df.copy(), {
        "issue_id": "Q1", "action": "impute_median", "column": "age",
    })
    assert rec["status"] == "applied"
    assert df["age"].isna().sum() == 0


def test_apply_action_type_mismatch_raises(sample_df):
    # impute_median on a string column must raise (caught per-action by main).
    import pytest
    with pytest.raises(ValueError, match="numeric"):
        clean_apply.apply_action(sample_df.copy(), {
            "issue_id": "Q2", "action": "impute_median", "column": "city",
        })


def test_apply_action_missing_column_raises(sample_df):
    import pytest
    with pytest.raises(ValueError, match="not in dataset"):
        clean_apply.apply_action(sample_df.copy(), {
            "issue_id": "Q3", "action": "strip", "column": "nope",
        })


def test_apply_action_unknown_is_skipped_not_fatal(sample_df):
    _, rec = clean_apply.apply_action(sample_df.copy(), {
        "issue_id": "Q4", "action": "frobnicate", "column": "age",
    })
    assert rec["status"] == "skipped"


def test_cli_partial_failure_writes_log_and_output(tmp_path, csv_path, run_script):
    plan = {
        "actions": [
            {"issue_id": "Q1", "action": "impute_median", "column": "age"},   # ok
            {"issue_id": "Q2", "action": "drop_duplicates"},                   # ok
            {"issue_id": "Q3", "action": "impute_median", "column": "city"},   # fail
            {"issue_id": "Q4", "action": "strip", "column": "missing"},        # fail
            {"issue_id": "Q5", "action": "frobnicate", "column": "age"},       # skip
        ]
    }
    plan_path = tmp_path / "plan.json"
    plan_path.write_text(json.dumps(plan))
    out = tmp_path / "out.parquet"

    proc = run_script("clean_apply.py", csv_path, plan_path, out)

    # Non-zero exit signals the agent to surface a warning / re-validate.
    assert proc.returncode == 1, proc.stderr
    # Output still written despite mid-plan failures.
    assert out.exists()
    cleaned = pd.read_parquet(out)
    assert cleaned["age"].isna().sum() == 0

    # Log always persisted, with per-action status + summary.
    log = json.loads((out.with_suffix(".log.json")).read_text())
    assert log["summary"] == {"applied": 2, "skipped": 1, "failed": 2}
    assert log["output_status"] == "written"
    by_id = {a["issue_id"]: a for a in log["actions"]}
    assert by_id["Q1"]["status"] == "applied"
    assert by_id["Q3"]["status"] == "failed"
    assert "numeric" in by_id["Q3"]["error"]
    assert by_id["Q5"]["status"] == "skipped"
