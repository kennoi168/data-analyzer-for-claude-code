"""snapshot_guard PreToolUse hook.

Pins the heuristic so the historical false-positive (read-only `.py`
invocations naming a data path getting denied) cannot regress, while the real
protections (script/Write into the data/output sink without a snapshot, and
explicit mutation of data/input originals) still fire.

Run as a subprocess against the JSON-on-stdin contract — exactly how the
harness invokes it.
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from conftest import REPO_ROOT

GUARD = REPO_ROOT / ".claude" / "hooks" / "snapshot_guard.py"


def decide(tool_name: str, tool_input: dict) -> str:
    proc = subprocess.run(
        [sys.executable, str(GUARD)],
        input=json.dumps({"tool_name": tool_name, "tool_input": tool_input}),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    out = (proc.stdout or "").strip()
    if not out:
        return "allow"  # silent fall-through == default allow
    payload = json.loads(out)
    return payload.get("hookSpecificOutput", {}).get("permissionDecision", "allow")


# "nosnap" has no data/snapshots/nosnap/ dir; "brazil_olist" does (committed).
CASES = [
    # (name, tool, tool_input, expected)
    ("read input via script is NOT a write (the fixed false positive)",
     "Bash", {"command": "python .claude/skills/data-pipeline/scripts/profile_dataset.py data/input/nosnap/x.csv o.json"},
     "allow"),
    ("cat-reading an output file is not a write",
     "Bash", {"command": "cat data/output/brazil_olist/x.parquet"},
     "allow"),
    ("script writing the data/output sink with no snapshot is denied",
     "Bash", {"command": "python clean_apply.py s p data/output/nosnap/c.parquet"},
     "deny"),
    ("script writing data/output when a snapshot exists is allowed",
     "Bash", {"command": "python clean_apply.py s p data/output/brazil_olist/c.parquet"},
     "allow"),
    ("explicit redirect mutating a data/input original is denied",
     "Bash", {"command": "echo bad > data/input/nosnap/orig.csv"},
     "deny"),
    ("Write tool into data/output without snapshot is denied",
     "Write", {"file_path": "data/output/nosnap/c.parquet"},
     "deny"),
    ("Write tool into data/output with snapshot is allowed",
     "Write", {"file_path": "data/output/brazil_olist/c.parquet"},
     "allow"),
    ("aggregate bundle directly under data/output is not a dataset mutation",
     "Write", {"file_path": "data/output/nosnap-bundle-X.zip"},
     "allow"),
]


@pytest.fixture(autouse=True)
def setup_snapshot_dir():
    snapshot_dir = REPO_ROOT / "data" / "snapshots" / "brazil_olist"
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    dummy_file = snapshot_dir / "dummy_snapshot.parquet"
    dummy_file.write_text("dummy content")
    yield
    if dummy_file.exists():
        dummy_file.unlink()
    if snapshot_dir.exists():
        snapshot_dir.rmdir()


@pytest.mark.parametrize(
    "name,tool,tool_input,expected",
    CASES,
    ids=[c[0] for c in CASES],
)
def test_guard_decision(name, tool, tool_input, expected):
    assert decide(tool, tool_input) == expected, name



def test_guard_fails_open_on_garbage_stdin():
    proc = subprocess.run(
        [sys.executable, str(GUARD)],
        input="not json{{{",
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0  # never wedge the pipeline
    # No deny decision emitted -> allowed.
    assert '"permissionDecision"' not in (proc.stdout or "")
