---
description: Phase 3 (Data Cleaning) — apply data fixes from the quality issue list. Snapshots first; pauses for confirmation by default.
argument-hint: [--auto]
---

Invoke the `data-cleaning` skill with arguments: $ARGUMENTS

Required prerequisite: `logs/phase2-quality.json` must exist. If not, run `/quality` first.

Default: the skill proposes a remediation plan and pauses for user approval.
With `--auto`: the skill applies default policy without prompting (still snapshots).

The skill always snapshots to `data/snapshots/<dataset>/pre-phase3-<ts>.parquet` before any change (where `<dataset>` is the input file's stem). The cleaned output is written to `data/output/<dataset>/<dataset>-cleaned-<ts>.parquet`. (Per-dataset default; flat `data/snapshots/<dataset>-pre-phase3-<ts>.parquet` / `data/output/<dataset>-cleaned-<ts>.parquet` only when `output.per_dataset_folder: false`.)
