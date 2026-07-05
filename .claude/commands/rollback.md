---
description: Restore a previous snapshot.
argument-hint: [--step N]
---

Restore from snapshots in `data/snapshots/`. Arguments: $ARGUMENTS

- No arguments: restore the most recent snapshot.
- `--step N`: restore the snapshot taken before phase N (matches `<dataset>-pre-phase<N>-*`).

Confirm with the user before overwriting the current state. After restoring, mark all phases at or after the restored point as invalidated in `logs/status.json`.
