#!/usr/bin/env python3
"""PreToolUse snapshot-guard.

Enforces CLAUDE.md Hard Rule #1: never mutate the dataset
(data/output/<dataset>/... or data/input/...) unless a snapshot exists for
that dataset in data/snapshots/<dataset>/.

Reads the hook payload as JSON on stdin. Emits a PreToolUse `deny` decision
when a mutating write is detected with no snapshot present; otherwise stays
silent (default allow).

Contract / limitations (read before relying on this):
  * **Fails OPEN.** Any internal error (bad JSON, unexpected payload, bug in
    here) allows the call through. A broken guard must never wedge the
    pipeline. It is therefore a *backstop*, not a security boundary — the
    real guarantee is the agents snapshotting before they mutate.
  * **Heuristic for Bash.** It cannot see inside a script, so it treats a
    `python`/`py` script invocation that names a `data/output/<dataset>/`
    path as a potential write. Reading `data/input/` through a script is the
    normal case and is NOT flagged unless an explicit write/move/remove
    token is present — otherwise every read-only phase would be denied.
"""
import json
import re
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SNAP_ROOT = PROJECT_ROOT / "data" / "snapshots"

# Commands that only read — never treat these as a mutation (unless they
# redirect output with > / >>, handled separately).
READ_ONLY_PREFIXES = (
    "ls", "dir", "cat", "type", "head", "tail", "less", "more", "find",
    "grep", "rg", "fc", "git", "wc", "stat", "file", "du", "tree",
    "get-childitem", "get-content", "select-string", "get-filehash",
    "test-path", "measure-object", "compare-object", "diff",
)
# Tokens that indicate a Bash command actually writes the referenced path.
# NOTE: bare ".py" is deliberately NOT here. It used to be, which made every
# read-only script invocation that merely named a data path look like a write
# (e.g. `python profile.py data/input/x.csv` got denied). Script writes to the
# protected data/output sink are now caught structurally (see candidate_paths).
WRITE_HINTS = (
    ">", ">>", "to_parquet", "to_csv", "to_feather", "to_excel",
    "to_pickle", "--output", "-o ", "out-file", "set-content",
    "add-content", "remove-item", "shutil.", "os.remove", "os.replace",
    " mv ", " move ", " cp ", " copy ", " rm ", " del ", ".write_",
)


def emit_deny(reason: str) -> None:
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        },
        "systemMessage": "snapshot-guard blocked a write: " + reason,
    }))


def candidate_paths(tool_name: str, tool_input: dict):
    """Yield (path_str, is_write) for paths this tool call may mutate."""
    if tool_name in ("Write", "Edit", "MultiEdit"):
        fp = tool_input.get("file_path")
        if fp:
            yield fp, True
    elif tool_name == "NotebookEdit":
        fp = tool_input.get("notebook_path") or tool_input.get("file_path")
        if fp:
            yield fp, True
    elif tool_name == "Bash":
        cmd = tool_input.get("command") or ""
        low = cmd.lower()
        tokens = low.strip().split()
        first = tokens[0] if tokens else ""
        if first in READ_ONLY_PREFIXES and ">" not in cmd:
            return
        explicit_write = any(h in low for h in WRITE_HINTS)
        # A python/py script can write through code we can't inspect. Treat a
        # script invocation as a potential write ONLY for the snapshot-
        # protected data/output sink; reading data/input via a script is the
        # normal read-only-phase case and must not be denied.
        is_script_run = first in ("python", "python3", "py") or any(
            t.endswith(".py") for t in tokens
        )
        for m in re.finditer(
            r"data[\\/](?:output|input)[\\/][^\s\"'`;|]+", cmd, re.I
        ):
            path = m.group(0)
            is_output = re.match(r"data[\\/]output", path, re.I) is not None
            is_write = explicit_write or (is_script_run and is_output)
            yield path, is_write


def dataset_for(path_str: str):
    """Return the dataset slug a write target belongs to, or None if the
    path is not a guarded dataset mutation (e.g. an export bundle directly
    under data/output/)."""
    norm = path_str.replace("\\", "/")
    low = norm.lower()
    for marker, is_output in (("data/output/", True), ("data/input/", False)):
        idx = low.find(marker)
        if idx == -1:
            continue
        rest = norm[idx + len(marker):].strip("/")
        if not rest:
            return None
        parts = rest.split("/")
        if is_output:
            # Guard dataset subdirs only: data/output/<dataset>/<file>.
            # A file directly under data/output/ (e.g. *-bundle-*.zip) is an
            # aggregate export, not a dataset mutation.
            return parts[0] if len(parts) >= 2 else None
        # data/input/<dataset>/<file>  or  data/input/<file.ext>
        return parts[0] if len(parts) >= 2 else Path(parts[0]).stem
    return None


def has_snapshot(dataset: str) -> bool:
    if not SNAP_ROOT.is_dir():
        return False
    for d in SNAP_ROOT.iterdir():
        if d.is_dir() and d.name.lower() == dataset.lower():
            return any(f.is_file() for f in d.rglob("*"))
    return False


def main() -> None:
    raw = sys.stdin.read()
    data = json.loads(raw) if raw.strip() else {}
    tool_name = data.get("tool_name", "")
    tool_input = data.get("tool_input", {}) or {}

    for path_str, is_write in candidate_paths(tool_name, tool_input):
        if not is_write:
            continue
        dataset = dataset_for(path_str)
        if not dataset:
            continue
        if not has_snapshot(dataset):
            emit_deny(
                f"'{path_str}' would mutate dataset '{dataset}' but no "
                f"snapshot exists at data/snapshots/{dataset}/. CLAUDE.md "
                f"Hard Rule #1 requires a snapshot first. Run /snapshot "
                f"(or write data/snapshots/{dataset}/) before retrying."
            )
            sys.exit(0)
    # Fall through = allow (silent, default decision).


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001 — fail OPEN, never wedge pipeline
        print(json.dumps({
            "systemMessage": f"snapshot-guard: internal error, allowing "
                             f"(fail-open): {e!r}"
        }))
        sys.exit(0)
