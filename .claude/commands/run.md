---
description: Run the full data analysis pipeline end-to-end (phases 1–7: Discovery & Profiling → Report Generation; optionally Phase 8: ML-Ready Formatting)
argument-hint: [--phases 1,2,3] [--auto] [--with-ml-prep]
---

Invoke the `orchestrator` skill with arguments: $ARGUMENTS

Default behavior:
- Run phases 1 (Discovery & Profiling) → 7 (Report Generation) sequentially.
- Pause at Phase 3 (Data Cleaning) for user confirmation.
- Skip Phase 8 (ML-Ready Formatting) unless `--with-ml-prep` was passed.

Flag handling:
- `--phases 1,2,3` — run only the listed phases.
- `--auto` — apply default cleaning policy without prompting.
- `--with-ml-prep` — include Phase 8 (ML-Ready Formatting) output.

End by reporting the path to the generated report.
