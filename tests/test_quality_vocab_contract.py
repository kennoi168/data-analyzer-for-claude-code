"""A5 regression: the quality->clean vocabulary contract.

quality_check emits `suggested_fix` values (impute / drop / clip / strip /
lowercase / drop_column). clean_apply.apply_action speaks a different,
more specific vocabulary (impute_median / drop_duplicates / clip_99_5 / ...).
The cleaning agent is responsible for the translation; this test pins that
translation so a vocabulary change on either side fails loudly instead of
silently producing "skipped (unknown action)".
"""

from __future__ import annotations

import json

# The documented contract. If quality_check grows a new suggested_fix, it must
# be added here AND map to an action clean_apply understands.
SUGGESTED_FIX_TO_ACTION = {
    "impute": {"impute_median", "impute_mode"},   # agent picks by dtype
    "drop": {"drop_duplicates"},
    "drop_column": {"drop_column"},
    "clip": {"clip_99_5"},
    "strip": {"strip"},
    "lowercase": {"lowercase"},
}

# Actions clean_apply.apply_action recognizes (i.e. won't mark "skipped").
CLEAN_APPLY_ACTIONS = {
    "drop_duplicates", "impute_median", "impute_mode",
    "drop_column", "clip_99_5", "strip", "lowercase",
}


def test_every_mapped_action_is_understood_by_clean_apply():
    for fix, actions in SUGGESTED_FIX_TO_ACTION.items():
        assert actions, f"{fix} has no target action"
        unknown = actions - CLEAN_APPLY_ACTIONS
        assert not unknown, f"{fix} -> {unknown} not handled by clean_apply"


def test_clean_apply_action_set_matches_implementation():
    """Guard the CLEAN_APPLY_ACTIONS list above against the real source so it
    can't silently drift."""
    import inspect
    from pathlib import Path

    import clean_apply

    src = Path(inspect.getfile(clean_apply)).read_text(encoding="utf-8")
    for action in CLEAN_APPLY_ACTIONS:
        assert f'== "{action}"' in src, f"{action} no longer in clean_apply"


def test_quality_run_emits_only_contracted_fixes(tmp_path, csv_path, run_script):
    out = tmp_path / "q.json"
    proc = run_script("quality_check.py", csv_path, out)
    assert proc.returncode == 0, proc.stderr
    report = json.loads(out.read_text())
    seen = {i["suggested_fix"] for i in report["issues"] if "suggested_fix" in i}
    assert seen, "fixture should have triggered at least one issue"
    uncontracted = seen - set(SUGGESTED_FIX_TO_ACTION)
    assert not uncontracted, f"quality emitted uncontracted fixes: {uncontracted}"
