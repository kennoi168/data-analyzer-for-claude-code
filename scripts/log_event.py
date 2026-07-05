#!/usr/bin/env python3
"""Append one structured line to logs/session.log.

Usage:
    python scripts/log_event.py <agent> <action> [detail ...]

Writes "<UTC ISO8601 Z> <agent> <action> <detail ...>", matching the
UTC / Z-suffixed convention the orchestrator settled on in recent runs.
Replaces the brittle per-dataset `echo "$(date ...) ..."` permission
entries that had to be re-allowlisted for every new dataset/phase.
"""
import sys
from datetime import datetime, timezone
from pathlib import Path

LOG = Path(__file__).resolve().parents[1] / "logs" / "session.log"


def main() -> int:
    args = sys.argv[1:]
    if len(args) < 2:
        sys.stderr.write("usage: log_event.py <agent> <action> [detail ...]\n")
        return 2
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    line = f"{ts} {' '.join(args)}\n"
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as fh:
        fh.write(line)
    sys.stdout.write(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
