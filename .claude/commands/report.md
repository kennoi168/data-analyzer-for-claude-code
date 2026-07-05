---
description: Phase 7 (Report Generation) — assemble the final report from all prior phases.
argument-hint: [--format md|html|pdf|notebook]
---

Invoke the `report` skill with arguments: $ARGUMENTS

Default format: Markdown. Output goes to `reports/<dataset>-<ISO-timestamp>.<ext>` (where `<dataset>` is the input file's stem).

For `--format pdf`, the report first writes Markdown, then hands off to the `pdf-renderer`.
