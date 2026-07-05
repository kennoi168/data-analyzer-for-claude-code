---
description: Skip a phase in the next /run execution.
argument-hint: <phase number or name>
---

Append $ARGUMENTS to `skip_phases` in `configs/active-config.yaml`. Accepts phase numbers (1–8) or names (profile, quality, clean, eda, insights, viz, report, mlprep).

`/run` will pass through skipped phases without invoking the corresponding skill.
